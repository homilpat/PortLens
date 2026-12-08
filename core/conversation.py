"""A technician's conversation with the assistant, kept in the graph so it survives a reload or a shift change.

One conversation is active per technician. Others wait on hold and can be resumed; nothing is lost. The agent's
own earlier steps are kept with it, so a resumed conversation does not start by looking everything up again.
"""
import json

from core.common import DomainError, new_id, now_iso
from core.graph import repository as repo


def mine(db, owner, status):
    rows = db.query("MATCH (c:Conversation {owner: $o, status: $s}) RETURN properties(c) AS c ORDER BY c.updated_at DESC",
                    {"o": owner, "s": status})
    return [{**r["c"], **{k: json.loads(r["c"][k]) for k in ("request", "last", "memory")}} for r in rows]


def _own(db, owner, cid, status):
    c = repo.get(db, "Conversation", cid)
    if not c or c["owner"] != owner or c["status"] != status:
        raise DomainError("not_found", "This conversation is not available.")
    return c


def keep(db, owner, cid, request, last, memory, now=None):
    """Save one turn. Without an id a new conversation starts, which needs the technician to have none active."""
    ts = now_iso(now)
    if cid:
        _own(db, owner, cid, "active")
    elif mine(db, owner, "active"):
        raise DomainError("conflict", "You already have a conversation in progress. Continue it, or put it on hold "
                                      "before you start another.")
    props = {"request": json.dumps(request), "last": json.dumps(last), "memory": json.dumps(memory),
             "asset_id": request["asset_id"], "text": request.get("text") or "", "updated_at": ts}

    def tx(conn):
        if cid:
            repo.update(conn, "Conversation", cid, **props)
            return cid
        return repo.create(conn, "Conversation", f"conv:{new_id()}", owner=owner, status="active", created_at=ts, **props)
    return db.write(tx)


def move(db, owner, cid, to, now=None):
    """to: "on_hold" (from active), "active" (resume, needs none active) or "closed" (an incident was opened)."""
    _own(db, owner, cid, "on_hold" if to == "active" else "active")
    if to == "active" and mine(db, owner, "active"):
        raise DomainError("conflict", "Put the conversation in progress on hold first.")
    db.write(lambda conn: repo.update(conn, "Conversation", cid, status=to, updated_at=now_iso(now)))
