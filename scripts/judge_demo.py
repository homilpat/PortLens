"""One-command judge walkthrough with ZERO API key required.

Builds a fresh single-file Relate store from data/synthetic/seed.json and demonstrates:
  1. Real-time Relate graph mapping: technician uses site slang ("lift won't leave the bottom"),
     manager pauses the live conversation, adds (Wording {text: 'lift'})-[:MEANS]->(Component {name: 'Elevator'})
     to Relate, and re-runs the exact same turn on the updated graph.
  2. Per-technician Relate layer (OwnWord in <user>.rl) and manager promotion into the site graph.
  3. Two-person verified experience promotion, conditional reuse, and SHA-256 audit chain integrity.

Run: python scripts/judge_demo.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PORTLENS_AUTOSTART"] = "0"
os.environ.pop("PORTLENS_VLM_URL", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402
from core import auth, layer  # noqa: E402
from core.audit import chain  # noqa: E402
from core.graph import repository as repo  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp(prefix="portlens-judge-"))
    store = tmp / "portlens-demo.rl"
    app = create_app(store)
    db = app.state.db
    auth.create_user(db, "tech1", "tech1-password", "technician")
    auth.create_user(db, "mgr1", "mgr1-password", "manager")

    tech, mgr = TestClient(app), TestClient(app)
    assert tech.post("/api/login", json={"username": "tech1", "password": "tech1-password"}).status_code == 200
    assert mgr.post("/api/login", json={"username": "mgr1", "password": "mgr1-password"}).status_code == 200

    nodes, rels = repo.counts(db)
    print(f"[Relate Store] {store} ({nodes} nodes, {rels} relationships)")

    # --- 1. Real-time Relate graph mapping while a diagnosis is live ---
    print("\n=== 1. Real-Time Relate Graph Mapping (Live Manager Intervention) ===")
    r1 = tech.post("/api/triage", json={"asset_id": "QC-01", "text": "lift won't leave the bottom", "keep": True}).json()
    cid = r1["refs"]["conversation_id"]
    print(f"Technician said:  \"lift won't leave the bottom\" (QC-01)")
    print(f"Initial question: {r1['view']['question']['text']}")

    assert mgr.post(f"/api/live/{cid}/stop").status_code == 200
    link_res = mgr.post(f"/api/live/{cid}/word", json={
        "word": "lift", "kind": "part", "target": "Elevator", "scope": "everyone"}).json()
    print(f"Manager action:   Stopped assistant -> {link_res['view']['message']}")
    assert mgr.post(f"/api/live/{cid}/go").status_code == 200

    conv = tech.get("/api/conversations").json()["refs"]["active"]
    new_q = conv["last"]["view"]["question"]["text"]
    edges = db.query("MATCH (w:Wording {text: 'lift'})-[r:MEANS]->(c:Component) "
                     "RETURN w.text AS word, c.name AS part, r.approved_by AS by")
    path_nodes = [n["label"] for n in (conv["last"]["view"].get("path") or {}).get("nodes", [])]
    print(f"Relate edge now:  (Wording '{edges[0]['word']}')-[:MEANS {{approved_by: '{edges[0]['by']}'}}]->(Component '{edges[0]['part']}')")
    print(f"Updated question: {new_q} (revision #{conv['revised']})")
    print(f"Graph path nodes: {path_nodes[:4]}")

    # --- 2. Per-technician Relate layer (.rl) + promotion ---
    print("\n=== 2. Per-Technician Relate Layer (.rl) & Promotion ===")
    assert mgr.post("/api/words/people/tech1/add", json={
        "asset_id": "QC-01", "word": "doghouse", "kind": "part", "target": "Hoist motor"}).status_code == 200
    mine = tech.get("/api/words/mine").json()
    print(f"tech1.rl words:   {mine['view']['items']} (file: {layer.ROOT / 'tech1.rl'})")
    common = mgr.get("/api/words/common").json()["view"]["items"]
    print(f"Manager common:   {common}")

    # --- 3. Verified repair -> Two-person knowledge promotion + Audit Chain ---
    print("\n=== 3. Verified Experience Promotion & Audit Chain ===")
    inc = tech.post("/api/incidents", json={"asset_id": "CR-01", "fault_code": "T01", "symptom": "cabinet is hot"}).json()["refs"]["incident_id"]
    tech.post(f"/api/incidents/{inc}/observations", json={"key": "cooling_fan_status", "value": "stopped"})
    diag = tech.post(f"/api/incidents/{inc}/diagnose").json()
    proc = diag["refs"]["procedures"][0]
    tech.post(f"/api/incidents/{inc}/actions", json={
        "action_text": proc["title"], "procedure_id": proc["id"], "checked": proc["safety_checks"]})
    tech.post(f"/api/incidents/{inc}/outcome", json={
        "result": "success", "root_cause_confirmed": True,
        "confirmed_cause_id": next(c["id"] for c in diag["refs"]["causes"] if c["label"] == "Cooling fan failure"),
        "after": [{"key": "cooling_fan_status", "value": "running"}]})
    rep = tech.get(f"/api/incidents/{inc}/report").json()
    promo = mgr.post(f"/api/incidents/{inc}/promote", json={}).json()
    print(f"Report issued:    {rep['view']['number']} ({rep['view']['integrity']})")
    print(f"Manager promote:  {promo['view']['message']}")
    print(f"Audit hash chain: {'INTACT' if chain.verify(db) is None else 'BROKEN'}")

    layer.close_all()
    db.close()


if __name__ == "__main__":
    main()
