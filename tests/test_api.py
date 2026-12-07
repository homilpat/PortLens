"""Full demo flow over HTTP, plus the rule that people never see internal values (global rule, spec §10)."""
import json
import os
import re

import pytest

os.environ["PORTLENS_AUTOSTART"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402
from core import auth  # noqa: E402

FORBIDDEN = [
    re.compile(r"\b(cause|cond|ev|proc|model|fault|key|sec|man|asset):[\w@.-]+"),  # graph ids
    re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"),  # uuids
    re.compile(r"\b(RECOMMENDED|ESCALATED|REQUEST_\w+|VERIFIED_ACTIVE|PENDING_REVIEW|QUARANTINED|REVOKED|"
               r"EXTRACTED|CONFIRMED|CONFLICT|OUTCOME_VERIFIED|ACTION_RECORDED|AWAITING_EVIDENCE|ELIMINATED|"
               r"DEPRIORITIZED|APPLICABLE|NOT_APPLICABLE|REFERENCE_ONLY)\b"),
    re.compile(r"[{}\[\]]"),
    re.compile(r"Traceback|Error:|\bK[1-5]\b"),
]
shown = []


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def call(client, method, url, **kw):
    r = client.request(method, url, **kw)
    body = r.json()
    shown.extend(strings(body.get("view", {})))
    shown.extend(strings(body.get("notes", [])))
    if "message" in body:
        shown.append(body["message"])
    return r.status_code, body


@pytest.fixture
def clients(tmp_path):
    app = create_app(tmp_path / "api.rl")
    db = app.state.db
    for name, role in (("tech1", "technician"), ("rev1", "manager"), ("rev2", "manager")):
        auth.create_user(db, name, f"{name}-password", role)
    out = {}
    for name in ("tech1", "rev1", "rev2"):
        c = TestClient(app)
        assert c.post("/api/login", json={"username": name, "password": f"{name}-password"}).status_code == 200
        out[name] = c
    yield out
    db.close()


def run_fan_case(c, asset):
    tech, rev = c["tech1"], c["rev1"]
    _, b = call(tech, "POST", "/api/incidents", json={"asset_id": asset, "fault_code": "t01"})
    iid = b["refs"]["incident_id"]
    for k, v in (("ambient_temp_c", 32), ("output_current_pct", 85)):
        call(tech, "POST", f"/api/incidents/{iid}/observations", json={"key": k, "value": v,
                                                                       "evidence_type": "ev:trend_screen"})
    _, d = call(tech, "POST", f"/api/incidents/{iid}/diagnose")
    call(tech, "POST", f"/api/incidents/{iid}/observations",
         json={"key": "cooling_fan_status", "value": "stopped", "evidence_type": d["refs"]["evidence_type"]})
    _, d = call(tech, "POST", f"/api/incidents/{iid}/diagnose")
    return iid, d


def test_demo_flow_over_http(clients):
    tech, rev, rev2 = clients["tech1"], clients["rev1"], clients["rev2"]
    iid, d = run_fan_case(clients, "CR-01")
    assert d["view"]["headline"] == "Most likely cause: Cooling fan failure."
    proc = d["refs"]["procedures"][0]
    assert call(tech, "POST", f"/api/incidents/{iid}/actions",
                json={"action_text": "Replaced the fan", "procedure_id": proc["id"],
                      "checked": proc["safety_checks"]})[0] == 200
    fan = next(c["id"] for c in d["refs"]["causes"] if c["label"] == "Cooling fan failure")
    assert call(tech, "POST", f"/api/incidents/{iid}/outcome",
                json={"result": "success", "root_cause_confirmed": True, "confirmed_cause_id": fan,
                      "after": [{"key": "cooling_fan_status", "value": "running"}]})[0] == 200
    assert call(tech, "POST", f"/api/incidents/{iid}/promote", json={})[0] == 403  # workers cannot curate
    _, rp = call(tech, "GET", f"/api/incidents/{iid}/report")
    assert rp["view"]["number"] == "PL-2026-00001" or rp["view"]["number"].startswith("PL-")
    page = tech.get(rp["refs"]["url"])
    assert page.status_code == 200 and "Fault and repair report" in page.text
    assert page.headers["X-Report-Integrity"] == "intact"
    code, p = call(rev2, "POST", f"/api/incidents/{iid}/promote", json={})
    assert code == 200 and "reusable knowledge" in p["view"]["message"], p

    # second incident on another crane reuses it, and the track record is shown on the cause
    _, d2 = run_fan_case(clients, "CR-02")
    assert any("Verified before under the same conditions" in s for s in d2["view"]["past_cases"])
    fan_view = next(c for c in d2["view"]["candidates"] if c["label"] == "Cooling fan failure")
    assert fan_view["track_record"] == "Confirmed and fixed once under matching conditions."
    _, st = call(rev, "GET", "/api/stats")
    top = st["view"]["faults"][0]
    assert top["fault"] == "PL-CR01 T01" and top["times_seen"] == 2
    assert top["proven_fixes"] == ["Replace the cooling fan — fixed 1 time (Cooling fan failure)"]
    # same fault code on a different model refuses it, and says why
    _, b = call(tech, "POST", "/api/incidents", json={"asset_id": "ST-01", "fault_code": "T01"})
    sid = b["refs"]["incident_id"]
    call(tech, "POST", f"/api/incidents/{sid}/observations", json={"key": "cooling_fan_status", "value": "stopped"})
    _, d3 = call(tech, "POST", f"/api/incidents/{sid}/diagnose")
    assert any("different equipment model" in s for s in d3["view"]["past_cases"])

    # withdraw it; it is no longer offered
    _, x = call(rev, "GET", "/api/experiences")
    assert x["view"]["items"][0]["done_by"] == "tech1" and x["view"]["items"][0]["confirmed_cases"] == 1
    assert x["view"]["items"][0]["reports"] == rp["view"]["number"]
    call(rev, "POST", f"/api/experiences/{x['refs']['ids'][0]}/revoke", json={"reason": "Fan batch recalled"})
    _, d4 = run_fan_case(clients, "CR-02")
    assert any("withdrawn" in s for s in d4["view"]["past_cases"])
    _, au = call(rev, "GET", f"/api/incidents/{iid}/audit")
    assert au["view"]["records"] == "All records are intact."


def test_errors_are_plain_sentences(clients):
    code, b = call(clients["tech1"], "POST", "/api/incidents", json={"asset_id": "CR-01", "fault_code": "Z99"})
    assert code == 422 and b["message"].endswith(".")
    code, b = call(TestClient(clients["tech1"].app), "GET", "/api/options")
    assert code == 403


def test_bad_login_rejected(clients):
    c = TestClient(clients["tech1"].app)
    assert c.post("/api/login", json={"username": "tech1", "password": "wrong-password"}).status_code == 403


def test_nothing_internal_is_shown(clients):
    test_demo_flow_over_http(clients)
    leaks = [(s, p.pattern) for s in shown for p in FORBIDDEN if p.search(s)]
    assert not leaks, json.dumps(leaks[:5])
