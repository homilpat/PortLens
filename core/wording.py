"""Real-time graph mapping: a wording the graph does not know is confirmed by a person during a diagnosis and
added under the sign or part it stands for, so the graph widens while it is being used.

Two layers: the site's graph, which a manager keeps, and each technician's own file (core/layer.py). When a
technician explains a wording, the model proposes the part or sign it stands for; that is only a proposal. When the
technician confirms it in a conversation it goes into their own file; when a manager approves it, into the site's
graph for everyone. Before a diagnosis starts from any of them the technician is asked whether they mean it, and none
of them ever rules a cause out. Wordings are found by the word itself, or by a changed form of it close in meaning.
"""
import re
import threading

from core import layer
from core.audit import chain
from core.common import DomainError, new_id, now_iso, require_role
from core.graph import repository as repo
from core.perception import embed

KINDS = {"sign": ("Sign", "text"), "part": ("Component", "name")}
_changed, _version = threading.Condition(), [0]   # open manager screens wait on this and are told at once


def tell():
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
    tell()
    return out


REFINE = ("On a {eq}, a technician used the wording '{word}' and explained it like this: {said}\n"
          "Which ONE of these does the wording stand for?\n{rows}\n"
          "Answer with the number only, or 0 if none of them is what the technician means.")


def explained(db, model, question, answer, ask=None, nearest=(), guess_only=False):
    """The technician answered a question that named a waiting wording: keep their words for the manager, and let
    the model say which part or sign the wording stands for (`ask`: prompt -> reply; `nearest`: the manual signs
    closest in meaning to the explanation). That is a proposal: nothing is linked until a manager approves.
    guess_only: their words were already kept; only the model's proposal is written (run after the reply)."""
    for r in db.query("MATCH (w:Wording {model_scope: $m, status: 'pending'}) RETURN w.id AS id, w.text AS t", {"m": model}):
        if r["t"].lower() not in question.lower():
            continue
        guess = {}
        if ask:
            lists = targets(db, model)
            rows = [("part", p) for p in lists["part"]] + [("sign", g) for g in nearest if g in lists["sign"]]
            eq = db.query("MATCH (m:EquipmentModel {model: $m}) RETURN m.variant AS n", {"m": model})
            try:
                n = re.search(r"\d+", ask(REFINE.format(eq=(eq and eq[0]["n"]) or "port crane", word=r["t"], said=answer,
                                                         rows="\n".join(f"{i}. {t}" for i, (_, t) in enumerate(rows, 1)))))
                if n and 1 <= int(n.group()) <= len(rows):
                    guess = dict(zip(("guess_kind", "guess"), rows[int(n.group()) - 1]))
            except Exception:  # the proposal is a help for the manager, never a reason to fail the turn
                pass
        if guess_only and not guess:
            continue
        db.write(lambda conn, i=r["id"]: repo.update(conn, "Wording", i, **guess) if guess_only else
                 repo.update(conn, "Wording", i, explained=answer, **guess))
        tell()


def answered(db, username):
    """Wordings this technician used that a manager has explained since they last looked -> shown once."""
    rows = db.query("MATCH (w:Wording {said_by: $u, status: 'approved'})-[:MEANS]->(t) WHERE w.told IS NULL "
                    "RETURN w.id AS id, w.text AS word, coalesce(t.text, t.name) AS means", {"u": username})
    for r in rows:
        db.write(lambda conn, i=r["id"]: repo.update(conn, "Wording", i, told=True))
    return [{"word": r["word"], "means": r["means"]} for r in rows]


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
    if kind not in KINDS or not word:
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
        chain.append(conn, "wording_approved", actor["username"], now_iso(now),
                     {"word": word, "kind": kind, "target": target, "model": model}, [])
        return id_
    out = db.write(tx)
    tell()
    return out


def reject(db, actor, wid, now=None):
    require_role(actor, "manager")
    w = repo.get(db, "Wording", wid)
    if not w:
        raise DomainError("not_found", "This wording is not in the list any more.")
    ts = now_iso(now)

    def tx(conn):
        repo.update(conn, "Wording", wid, status="rejected", updated_at=ts)
        chain.append(conn, "wording_rejected", actor["username"], ts,
                     {"word": w.get("text"), "model": w.get("model_scope")}, [])
    db.write(tx)
    tell()


def declined(db, model, word):
    """A technician said they did not mean what an approved wording stands for: counted, for the manager to see."""
    db.write(lambda conn: conn.execute("MATCH (w:Wording {key: $k, status: 'approved'}) "
                                       "SET w.declined = coalesce(w.declined, 0) + 1", {"k": _key(model, word)}))
    tell()


def known(db, model, text, counted=(), owner=None):
    """Wordings that appear in what was said, from the site's graph and from this technician's own layer ->
    [{"word", "means", "kind", "by": "manager" | "own"}]; the site's link wins. A use is counted once per
    conversation: pass the words already counted in it."""
    out = []
    rows = db.query("MATCH (w:Wording {model_scope: $m, status: 'approved'})-[:MEANS]->(t) "
                    "RETURN w.id AS id, w.text AS word, coalesce(t.text, t.name) AS means, labels(t)[0] AS label, "
                    "'manager' AS by", {"m": model})
    if owner:  # their own file, then what the model proposed from their own explanation (not confirmed yet)
        rows += [{"id": None, "word": w["word"], "means": w["means"], "label": "Sign" if w["kind"] == "sign" else "Component",
                  "by": "own"} for w in layer.items(owner, model)]
        rows += [{**r, "label": "Sign" if r["label"] == "sign" else "Component"} for r in db.query(
            "MATCH (w:Wording {model_scope: $m, status: 'pending', said_by: $o}) WHERE w.guess IS NOT NULL "
            "RETURN w.id AS id, w.text AS word, w.guess AS means, w.guess_kind AS label, 'proposed' AS by",
            {"m": model, "o": owner})]
    exact = [bool(re.search(rf"(?<!\w){re.escape(r['word'])}(?!\w)", text, re.IGNORECASE)) for r in rows]
    close = _forms(text, [r["word"] for r, hit in zip(rows, exact) if not hit])
    for r, hit in zip(rows, exact):
        if (hit or r["word"] in close) and r["word"] not in [x["word"] for x in out]:   # the site's link comes first
            out.append({"word": r["word"], "means": r["means"], "kind": "sign" if r["label"] == "Sign" else "part",
                        "by": r["by"]})
            if r["word"] in counted:
                continue
            if r["by"] == "own":   # counted in their own file, so managers see which words are used often
                layer.used(owner, model, r["word"])
            elif r["id"]:
                db.write(lambda conn, i=r["id"]: conn.execute("MATCH (w:Wording {id: $i}) SET w.used = w.used + 1", {"i": i}))
    return out


# A word they used is a changed form of a wording (lifting / lift, ran / run) when the two are at least this close in
# meaning. Set by scripts/calibrate_gate.py (2026-12-10) on 100 synthetic word pairs, chosen on 80% and checked on 20%
# five times: right on 83% (+/- 9%). A wrong match only costs a question: the technician is asked whether they mean it.
SAME = 0.62


def _forms(text, words):
    """Wordings not written as such in the text but whose changed form is (same number of words, close in meaning)."""
    if not words or not embed.enabled():
        return set()
    said = re.findall(r"[\w']+", text.lower())
    runs = {n: [" ".join(said[i:i + n]) for i in range(len(said) - n + 1)] for n in {len(w.split()) for w in words}}
    pieces = sorted({w.lower() for w in words} | {g for gs in runs.values() for g in gs})
    try:
        vec = dict(zip(pieces, embed.vectors(pieces)))
    except Exception:  # no model: only the words as written are found
        return set()
    unit = {k: [x / (sum(y * y for y in v) ** 0.5 or 1) for x in v] for k, v in vec.items()}
    near = lambda a, b: sum(x * y for x, y in zip(unit[a], unit[b]))                      # noqa: E731
    return {w for w in words if any(near(w.lower(), g) >= SAME for g in runs[len(w.split())])}
