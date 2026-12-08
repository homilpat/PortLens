"""Real-time graph mapping: a wording the graph does not know is confirmed by a person during a diagnosis and
added under the sign or part it stands for, so the graph widens while it is being used.

A technician's own explanation holds only inside their conversation (it is simply part of what they said). It
becomes a lasting link when a manager approves it; a wording a manager enters is approved at once. Approved
wordings are looked up by the word itself, like a dictionary: slang has no useful vector.
"""
import re
import threading

from core.common import DomainError, new_id, now_iso, require_role
from core.graph import repository as repo

KINDS = {"sign": ("Sign", "text"), "part": ("Component", "name")}
_changed, _version = threading.Condition(), [0]   # open manager screens wait on this and are told at once


def _tell():
    with _changed:
        _version[0] += 1
        _changed.notify_all()


def wait(seen, timeout=20):
    """Block until the waiting list has changed since `seen` (or the timeout passes) -> the current version."""
    with _changed:
        _changed.wait_for(lambda: _version[0] != seen, timeout)
        return _version[0]


def _key(model, word):
    return f"{model}:{' '.join(word.lower().split())}"


def note(db, model, word, said, by, explanation=None, now=None):
    """The model was not sure about this word: keep it for the manager. Asked again -> counted, not duplicated."""
    def tx(conn):
        w = conn.execute("MATCH (w:Wording {key: $k}) RETURN w.id AS id, w.status AS s", {"k": _key(model, word)}).fetchall()
        if w and w[0]["s"] != "pending":
            return w[0]["id"]
        if w:
            conn.execute("MATCH (w:Wording {id: $id}) SET w.asked = w.asked + 1, w.said = $said, w.updated_at = $ts, "
                         "w.explained = coalesce($e, w.explained)", {"id": w[0]["id"], "said": said, "ts": now_iso(now), "e": explanation})
            return w[0]["id"]
        return repo.create(conn, "Wording", f"wording:{new_id()}", key=_key(model, word), text=" ".join(word.split()),
                           model_scope=model, status="pending", said=said, said_by=by, explained=explanation, asked=1,
                           used=0, created_at=now_iso(now), updated_at=now_iso(now))
    out = db.write(tx)
    _tell()
    return out


def explained(db, model, question, answer):
    """The technician answered a question that named a waiting wording: keep their words for the manager."""
    for r in db.query("MATCH (w:Wording {model_scope: $m, status: 'pending'}) RETURN w.id AS id, w.text AS t", {"m": model}):
        if r["t"].lower() in question.lower():
            db.write(lambda conn, i=r["id"]: repo.update(conn, "Wording", i, explained=answer[:300]))
            _tell()


def pending(db, actor):
    require_role(actor, "manager")
    return [r["w"] for r in db.query("MATCH (w:Wording {status: 'pending'}) RETURN properties(w) AS w "
                                     "ORDER BY w.asked DESC, w.created_at")]


def targets(db, model):
    """What a wording can stand for on this equipment: its parts and the signs in its manual."""
    return {"part": [r["n"] for r in db.query("MATCH (c:Component {model_scope: $m}) RETURN c.name AS n ORDER BY n", {"m": model})],
            "sign": [r["t"] for r in db.query("MATCH (g:Sign {model_scope: $m}) RETURN g.text AS t ORDER BY t", {"m": model})]}


def approve(db, actor, model, word, kind, target, wid=None, now=None):
    """A manager says what the wording stands for: it is linked under that sign or part and used from now on."""
    require_role(actor, "manager")
    word = " ".join(str(word).split())
    if kind not in KINDS or not 1 < len(word) <= 60:
        raise DomainError("invalid", "Give the wording and choose the part or sign it stands for.")
    label, prop = KINDS[kind]
    found = db.query(f"MATCH (t:{label} {{model_scope: $m}}) WHERE t.{prop} = $t RETURN t.id AS id", {"m": model, "t": target})
    if not found:
        raise DomainError("not_found", "Choose the part or sign from the list.")

    def tx(conn):
        w = conn.execute("MATCH (w:Wording {key: $k}) RETURN w.id AS id", {"k": _key(model, word)}).fetchall()
        id_ = w[0]["id"] if w else repo.create(
            conn, "Wording", f"wording:{new_id()}", key=_key(model, word), text=word, model_scope=model, said="",
            said_by=actor["username"], explained=None, asked=0, used=0, created_at=now_iso(now))
        conn.execute("MATCH (w:Wording {id: $id}) OPTIONAL MATCH (w)-[old:MEANS]->() DELETE old "
                     "SET w.status = 'approved', w.updated_at = $ts", {"id": id_, "ts": now_iso(now)})
        conn.execute(f"MATCH (w:Wording {{id: $id}}), (t:{label} {{id: $t}}) "
                     "CREATE (w)-[:MEANS {approved_by: $by, approved_at: $ts}]->(t)",
                     {"id": id_, "t": found[0]["id"], "by": actor["username"], "ts": now_iso(now)})
        return id_
    out = db.write(tx)
    _tell()
    return out


def reject(db, actor, wid, now=None):
    require_role(actor, "manager")
    if not repo.get(db, "Wording", wid):
        raise DomainError("not_found", "This wording is not in the list any more.")
    db.write(lambda conn: repo.update(conn, "Wording", wid, status="rejected", updated_at=now_iso(now)))
    _tell()


def known(db, model, text):
    """Approved wordings that appear in what was said -> [{"word", "means", "kind"}]; each use is counted."""
    out = []
    for r in db.query("MATCH (w:Wording {model_scope: $m, status: 'approved'})-[:MEANS]->(t) "
                      "RETURN w.id AS id, w.text AS word, coalesce(t.text, t.name) AS means, labels(t)[0] AS label", {"m": model}):
        if re.search(rf"(?<!\w){re.escape(r['word'])}(?!\w)", text, re.IGNORECASE):
            out.append({"word": r["word"], "means": r["means"], "kind": "sign" if r["label"] == "Sign" else "part"})
            db.write(lambda conn, i=r["id"]: conn.execute("MATCH (w:Wording {id: $i}) SET w.used = w.used + 1", {"i": i}))
    return out
