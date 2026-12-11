"""Each technician's own Relate: their layer of words on top of the site's graph.

The site's graph (one file on the server, kept by managers) holds the manual and the wordings a manager approved, for
everyone; each device gets a copy of it (core/sync.py). Each technician has a file of their own, on their device,
with the words they use: a word goes in when they confirm, in a conversation, what it stands for, or when a manager
adds it for them. Both the technician and the managers can see and change it (a technician removes only what they
added); a manager can move a word up into the site's graph. The server keeps a copy of every technician's file:
the two are merged word by word, the later change winning, and a removal is kept as a mark so it reaches the other
side. A diagnosis reads the site's graph and the technician's file; nothing from the file ever rules a cause out.
Every change made on the server is in the site's audit trail.
"""
import re
import threading
from pathlib import Path

from core.audit import chain
from core.common import DomainError, now_iso, require_role
from core.graph import repository as repo

ROOT = None  # the folder of the technicians' files, set by the app (next to the site's store)
_open, _lock = {}, threading.Lock()
FIELDS = ("key", "word", "means", "kind", "model", "added_by", "added_at", "removed_at", "uses")


def _key(model, word):
    return f"{model}:{' '.join(word.lower().split())}"


def _db(owner):
    if not ROOT:
        raise DomainError("invalid", "Personal word lists are not set up here.")
    path = Path(ROOT) / (re.sub(r"[^A-Za-z0-9_.-]", "_", owner) + ".rl")
    with _lock:
        if path not in _open:
            path.parent.mkdir(parents=True, exist_ok=True)
            _open[path] = repo.GraphDB(path)
        return _open[path]


def all_files():
    """(owner, GraphDB) for every technician's file on disk, for a backup."""
    if not ROOT or not Path(ROOT).exists():
        return []
    return [(p.stem, _db(p.stem)) for p in sorted(Path(ROOT).glob("*.rl"))]


def close_all():
    with _lock:
        for g in _open.values():
            g.close()
        _open.clear()


def records(owner):
    """Every word in the file, removed ones included (their mark): what is merged with the other side."""
    if not ROOT:
        return []
    return [{k: r["w"].get(k) for k in FIELDS} for r in _db(owner).query("MATCH (w:OwnWord) RETURN properties(w) AS w")]


def items(owner, model=None):
    """-> [{"word", "means", "kind", "model", "added_by", "added_at", "uses"}] in use in this technician's file."""
    return sorted((r for r in records(owner) if not r["removed_at"] and (model is None or r["model"] == model)),
                  key=lambda r: r["word"])


def _put(owner, rows):
    _db(owner).write(lambda conn: [conn.execute("MERGE (w:OwnWord {key: $key}) SET w += $p", {"key": r["key"], "p": r})
                                   for r in rows])


def _may(actor, owner):
    if actor["username"] != owner:
        require_role(actor, "manager")


def _audit(site, event, actor, data):
    if site is not None:
        site.write(lambda conn: chain.append(conn, event, actor["username"], now_iso(), data, []))


def add(site, actor, owner, model, word, kind, means):
    """Into the technician's own file: by themselves (they confirmed it in a conversation) or by a manager."""
    _may(actor, owner)
    word = " ".join(str(word).split())
    label, prop = {"sign": ("Sign", "text"), "part": ("Component", "name")}.get(kind, (None, None))
    if not word or not label:
        raise DomainError("invalid", "Give the word and choose the part or sign it stands for.")
    if not site.query(f"MATCH (t:{label} {{model_scope: $m}}) WHERE t.{prop} = $t RETURN t.id AS id",
                      {"m": model, "t": means}):
        raise DomainError("not_found", "Choose the part or sign from the list.")
    old = next((r for r in records(owner) if r["key"] == _key(model, word)), None)
    _put(owner, [{"key": _key(model, word), "word": word, "means": means, "kind": kind, "model": model,
                  "added_by": actor["username"], "added_at": now_iso(), "removed_at": None,
                  "uses": (old or {}).get("uses") or 0}])
    _audit(site, "own_word_added", actor, {"owner": owner, "word": word, "means": means, "kind": kind, "model": model})


def remove(site, actor, owner, model, word):
    """A technician removes what they added; a manager removes anything in anyone's file. Kept as a mark."""
    _may(actor, owner)
    found = next((r for r in items(owner, model) if r["key"] == _key(model, word)), None)
    if not found:
        raise DomainError("not_found", "That word is not in the list any more.")
    if actor["username"] == owner and actor["role"] != "manager" and found["added_by"] != owner:
        raise DomainError("forbidden", "A manager added this word for you. Ask a manager to change it.")
    _put(owner, [{**found, "removed_at": now_iso()}])
    _audit(site, "own_word_removed", actor, {"owner": owner, "word": word, "model": model})


def used(owner, model, word):
    """A conversation used this word of theirs: counted, so managers see what is used often."""
    rows = [r for r in records(owner) if r["key"] == _key(model, word) and not r["removed_at"]]
    if rows:
        _put(owner, [{**rows[0], "uses": (rows[0]["uses"] or 0) + 1}])


def _when(r):
    return max(r.get("added_at") or "", r.get("removed_at") or "")


def _means_ok(site, r):
    label, prop = {"sign": ("Sign", "text"), "part": ("Component", "name")}.get(r["kind"], (None, None))
    return bool(label) and bool(site.query(f"MATCH (t:{label} {{model_scope: $m}}) WHERE t.{prop} = $t RETURN t.id AS id",
                                           {"m": r["model"], "t": r["means"]}))


def merge(owner, incoming, site=None, actor=None):
    """Merge the other side's copy of this technician's file into this one, word by word: the later change wins
    (a removal is a change); uses are counted where conversations ran, so the larger count is kept. -> the result.
    site (on the server, from a technician's device): a row must name a real part or sign; it is the technician's
    own (added_by), never dated after now, and never replaces a word a manager added; changes go in the audit trail."""
    mine = {r["key"]: r for r in records(owner)}
    out, now = [], now_iso()
    for r in incoming:
        r = {k: r.get(k) for k in FIELDS}
        if not r["key"] or not r["word"]:
            continue
        here = mine.get(r["key"])
        if site is not None:
            if r["key"] != _key(r["model"] or "", r["word"]) or not _means_ok(site, r) or \
                    (here and here["added_by"] != owner):
                continue
            r["added_by"] = owner
            r["added_at"] = min(str(r["added_at"] or now), now)
            r["removed_at"] = r["removed_at"] and min(str(r["removed_at"]), now)
        win = r if not here or _when(r) > _when(here) else here
        row = {**win, "uses": max((here or {}).get("uses") or 0, r.get("uses") or 0)}
        if row != here:
            out.append(row)
    if out:
        _put(owner, out)
        if site is not None:
            _audit(site, "own_words_synced", actor or {"username": owner},
                   {"owner": owner, "words": sorted(r["word"] for r in out)})
    return records(owner)
