"""A technician's conversation with the assistant, kept in the graph so it survives a reload or a shift change.

One conversation is active per technician. Others wait on hold and can be resumed; nothing is lost. Where the
diagnosis stands is kept with it, so a resumed conversation does not start by looking everything up again. The
memory the last turn started from is kept too: a manager watching can change the graph and have that turn run again.
"""
import json
import threading

from core import wording
from core.common import DomainError, new_id, now_iso
from core.graph import repository as repo

STORED = ("request", "last", "memory", "before")
PAUSED = ("A manager is stepping in on this conversation right now. Your answer is kept: it will come as soon as they "
          "are done, without sending it again.")
_stops = {}  # conversation id -> set when a manager stops it, so a turn already running stops at its next step


def _read(c):
    return {**c, **{k: json.loads(c.get(k) or "null") for k in STORED}}


def mine(db, owner, status):
    rows = db.query("MATCH (c:Conversation {owner: $o, status: $s}) RETURN properties(c) AS c ORDER BY c.updated_at DESC",
                    {"o": owner, "s": status})
    return [_read(r["c"]) for r in rows]


def active(db):
    """Every conversation in progress, newest first: what a manager watching sees."""
    return [_read(r["c"]) for r in db.query("MATCH (c:Conversation {status: 'active'}) RETURN properties(c) AS c "
                                            "ORDER BY c.updated_at DESC")]


def get(db, cid):
    c = repo.get(db, "Conversation", cid)
    if not c or c["status"] != "active":
        raise DomainError("not_found", "This conversation is not in progress any more.")
    return _read(c)


def _own(db, owner, cid, status):
    c = repo.get(db, "Conversation", cid)
    if not c or c["owner"] != owner or c["status"] != status:
        raise DomainError("not_found", "This conversation is not available.")
    return c


def check_seq(c, seq):
    """A window that last saw an older turn of this conversation (another tab, or a manager ran it again) is told so
    instead of overwriting it. seq None: a caller that does not track turns (an older screen)."""
    if c and seq is not None and (c.get("seq") or 0) != seq:
        raise DomainError("conflict", "This conversation changed in another window. Open it again to see where it stands.")


def keep(db, owner, cid, request, last, memory, before=None, revised=False, now=None, seq=None):
    """Save one turn. Without an id a new conversation starts, which needs the technician to have none active.
    before: the memory this turn started from; revised: the turn was run again after a manager changed something;
    seq: the turn count the technician's window last saw (checked again here, right before the write)."""
    ts = now_iso(now)
    if cid:
        c = _own(db, owner, cid, "active")
        check_seq(c, seq)
        if c.get("paused_by") and not revised:  # a manager stopped it to change the graph; their run comes first
            raise DomainError("conflict", PAUSED)
    elif mine(db, owner, "active"):
        raise DomainError("conflict", "You already have a conversation in progress. Continue it, or put it on hold "
                                      "before you start another.")
    props = {"request": json.dumps(request), "last": json.dumps(last), "memory": json.dumps(memory),
             "before": json.dumps(before), "asset_id": request["asset_id"], "text": request.get("text") or "",
             "updated_at": ts, "paused_by": "", "revised": (c.get("revised") or 0) + 1 if cid and revised else (c.get("revised") or 0) if cid else 0,
             "seq": (c.get("seq") or 0) + 1 if cid else 1,
             "accepted": ""}   # a new turn: an earlier acceptance no longer holds

    def tx(conn):
        if cid:
            repo.update(conn, "Conversation", cid, **props)
            return cid
        return repo.create(conn, "Conversation", f"conv:{new_id()}", owner=owner, status="active", created_at=ts, **props)
    out = db.write(tx)
    wording.tell()  # managers watching see the new turn at once
    return out


def accept(db, owner, cid, seq, cause_id, procedure_id, now=None):
    """The technician accepts the cause this conversation's last turn found, with the repair version they will
    follow, as a record on the server (who, when, which turn, cause, procedure version, the readings it rested on).
    It holds for that turn only: the next turn clears it. -> the acceptance."""
    from core.audit import chain
    c = _read(_own(db, owner, cid, "active"))
    check_seq(c, seq)
    refs = (c.get("last") or {}).get("refs") or {}
    if refs.get("stage") not in ("ready", "likely") or refs.get("cause_id") != cause_id:
        raise DomainError("conflict", "This is not the cause the conversation found. Open it again to see where it stands.")
    ts = now_iso(now)
    done = {"by": owner, "at": ts, "seq": c.get("seq") or 0, "cause_id": cause_id, "procedure_id": procedure_id,
            "stage": refs["stage"], "readings": [[r["key"], r.get("value"), r.get("status"), bool(r.get("heard"))]
                                                 for r in refs.get("readings") or []]}

    def tx(conn):
        repo.update(conn, "Conversation", cid, accepted=json.dumps(done))
        chain.append(conn, "diagnosis_accepted", owner, ts, done, [("conversation", cid), ("cause", cause_id)])
    db.write(tx)
    return done


def start_turn(db, owner, cid, request, before):
    """A turn begins: what it is answering (with the technician's newest answer) is kept first, so a turn a manager
    stops is made again from it. -> a check the running turn calls between steps: has a manager stopped it?"""
    c = _own(db, owner, cid, "active")
    db.write(lambda conn: repo.update(conn, "Conversation", cid, request=json.dumps(request), before=json.dumps(before)))
    flag = _stops.setdefault(cid, threading.Event())
    if not c.get("paused_by"):
        flag.clear()
    return flag.is_set


def pause(db, cid, by):
    """A manager stops the assistant on this conversation before changing the graph: a turn already running stops at
    its next step, and nothing is answered until the manager lets it go on."""
    get(db, cid)
    db.write(lambda conn: repo.update(conn, "Conversation", cid, paused_by=by))
    _stops.setdefault(cid, threading.Event()).set()
    wording.tell()


def point(db, cid, pointed):
    """While stopped: what the manager asks the assistant to look at first, for when the turn runs again."""
    c = get(db, cid)
    if not c.get("paused_by"):
        raise DomainError("conflict", "Stop the assistant on this conversation first.")
    before = c["before"] or {}
    before["state"] = {**before.get("state", {}), "pointed": pointed}
    db.write(lambda conn: repo.update(conn, "Conversation", cid, before=json.dumps(before)))


def linked(db, cid, word, part=None):
    """While stopped: a manager linked this word in the graph while watching. They saw what the technician meant, so
    when the turn runs again the link is taken as confirmed instead of being asked about first."""
    c = get(db, cid)
    if not c.get("paused_by"):
        raise DomainError("conflict", "Stop the assistant on this conversation first.")
    before = c["before"] or {}
    state = before.get("state", {})
    before["state"] = {**state, "site_words": {**state.get("site_words", {}), word.lower(): "linked"},
                       # the word names a part: what they are talking about is settled by a person, as if they chose it
                       **({"part_picked": part, "meanings": [[part]]} if part else {})}
    db.write(lambda conn: repo.update(conn, "Conversation", cid, before=json.dumps(before)))


def move(db, owner, cid, to, now=None):
    """to: "on_hold" (from active), "active" (resume, needs none active) or "closed" (an incident was opened)."""
    _own(db, owner, cid, "on_hold" if to == "active" else "active")
    if to == "active" and mine(db, owner, "active"):
        raise DomainError("conflict", "Put the conversation in progress on hold first.")
    db.write(lambda conn: repo.update(conn, "Conversation", cid, status=to, updated_at=now_iso(now)))
    wording.tell()
