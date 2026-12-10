"""Server <-> devices. The server keeps the site's graph; every technician's device runs PortLens with a copy of it
and the technician's own file of words (core/layer.py).

One exchange, started by the device (now and then, and when asked): the device sends its copy of the technician's
file and the words its conversations were unsure about; the server merges the file with its own copy of it (word by
word, the later change winning), takes the unsure words into the managers' list, and answers with the merged file
and, when the site's graph has changed since the device's copy, the new graph. The copy never holds accounts,
conversations, the audit trail, photos or reports, nor words still waiting for a manager.
"""
import hashlib
import json
import logging
from pathlib import Path

from core import layer, wording
from core.storage import store

log = logging.getLogger("portlens")
PRIVATE = {"User", "Conversation", "AuditEvent", "Evidence", "Report"}  # never leave the server
KEPT_ON_DEVICE = ["User", "Conversation", "AuditEvent"]  # a device's own; a new copy of the site does not replace them


# who did, said or wrote what on an incident: blanked in the copy (the verified repairs themselves still go down)
PERSONAL = {"opened_by", "created_by", "actor", "verified_by", "uploaded_by", "said_by", "summary_by", "symptom_talk",
            "notes_before", "notes_after"}


def export_site(db):
    """The site's graph as a device copy -> {"version", "nodes", "rels"}."""
    nodes, rels = store.snapshot(db)
    keep = [{**n, "props": {k: ("" if k in PERSONAL else v) for k, v in n["props"].items()}} for n in nodes
            if n["label"] not in PRIVATE and not (n["label"] == "Wording" and n["props"].get("status") != "approved")]
    ids = {n["props"]["id"] for n in keep}
    rels = [r for r in rels if r["a"] in ids and r["b"] in ids]
    body = json.dumps([keep, rels], sort_keys=True, default=str)
    return {"version": hashlib.sha256(body.encode()).hexdigest()[:16], "nodes": keep, "rels": rels}


def apply_site(db, site):
    """Replace the device's copy of the site's graph; its own accounts, conversations, audit trail and the words its
    conversations were unsure about that the server has not taken yet stay."""
    db.write(lambda c: c.execute("MATCH (n) WHERE NOT any(l IN labels(n) WHERE l IN $keep) "
                                 "AND NOT (n:Wording AND n.status = 'pending' AND n.sent IS NULL) DETACH DELETE n",
                                 {"keep": KEPT_ON_DEVICE}))
    store.load(db, site["nodes"], site["rels"])


def receive(db, owner, words, unsure, version, actor=None):
    """On the server: one exchange with a device signed in as this technician."""
    merged = layer.merge(owner, words, site=db, actor=actor)
    for w in unsure:   # into the managers' list, as if said here
        wording.note(db, w["model"], w["word"], w.get("said") or "", owner, explanation=w.get("explained"))
    site = export_site(db)
    return {"words": merged, "site": None if site["version"] == version else site}


def run(call, owner, db, state_file):
    """On a device: one exchange. call(method, path, body) -> the server's JSON answer, signed in as the technician.
    -> what changed, in numbers."""
    state = Path(state_file)
    version = json.loads(state.read_text(encoding="utf-8")).get("version") if state.exists() else None
    unsure = [r["w"] for r in db.query("MATCH (w:Wording {status: 'pending'}) WHERE w.sent IS NULL "
                                       "RETURN properties(w) AS w")]
    got = call("POST", "/api/sync", {"words": layer.records(owner), "version": version, "unsure": [
        {"model": w["model_scope"], "word": w["text"], "said": w.get("said"), "explained": w.get("explained")}
        for w in unsure]})
    layer.merge(owner, got["words"])
    db.write(lambda c: c.execute("MATCH (w:Wording) WHERE w.id IN $ids SET w.sent = true",
                                 {"ids": [w["id"] for w in unsure]}))
    if got.get("site"):
        apply_site(db, got["site"])
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"version": got["site"]["version"]}), encoding="utf-8")
    return {"words": len(layer.items(owner)), "sent": len(unsure), "site_updated": bool(got.get("site"))}


def client(server, username, password):
    """A call(method, path, body) to the server, signed in once with the technician's account (cookies kept)."""
    import http.cookiejar
    import urllib.request
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(method, path, body=None):
        req = urllib.request.Request(server.rstrip("/") + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    call("POST", "/api/login", {"username": username, "password": password})
    return call

