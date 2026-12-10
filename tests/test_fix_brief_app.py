"""Regression tests for the app side of the review fixes: report tampering, who may see which incident and report,
what a device may send in a sync, made-up numbers in a report draft, and failed causes passed to a new diagnosis."""
from fastapi.testclient import TestClient

from core import auth, layer, sync, wording
from core.agent import triage_agent
from core.report import service as report
from test_api import call, clients  # noqa: F401  (fixture)
from test_experience_loop import Clock, fan_incident


def with_tech2(clients):  # noqa: F811
    app = clients["tech1"].app
    auth.create_user(app.state.db, "tech2", "tech2-password", "technician")
    c = TestClient(app)
    assert c.post("/api/login", json={"username": "tech2", "password": "tech2-password"}).status_code == 200
    return c


def issued(clients):  # noqa: F811
    iid = fan_incident(clients["tech1"].app.state.db, Clock())
    _, rp = call(clients["tech1"], "GET", f"/api/incidents/{iid}/report")
    return iid, rp["view"]["number"], rp["refs"]["url"]


def test_a_changed_report_file_is_refused_and_an_intact_one_is_served_locked_down(clients, tmp_path):  # noqa: F811
    _, number, url = issued(clients)
    page = clients["tech1"].get(url)
    assert page.status_code == 200 and page.headers["Content-Security-Policy"] == "default-src 'none'; style-src 'unsafe-inline'"
    r, _ = report.check(clients["tech1"].app.state.db, number, tmp_path)
    f = tmp_path / r["relative_path"]
    f.write_text(f.read_text(encoding="utf-8").replace("Replaced the cooling fan", "Cleaned the fan"), encoding="utf-8")
    page = clients["tech1"].get(url)
    assert page.status_code == 409 and "changed after it was issued" in page.json()["message"]


def test_a_technician_sees_only_their_own_incidents_and_reports(clients):  # noqa: F811
    tech2 = with_tech2(clients)
    iid, number, url = issued(clients)
    for method, path in (("GET", f"/api/incidents/{iid}"), ("GET", f"/api/incidents/{iid}/audit"),
                         ("POST", f"/api/incidents/{iid}/notes"), ("GET", url)):
        assert tech2.request(method, path, json={"text": "x"}).status_code == 403, path
    assert call(clients["rev1"], "GET", f"/api/incidents/{iid}")[0] == 200
    assert clients["rev1"].get(url).status_code == 200
    assert call(tech2, "GET", "/api/reports")[1]["view"]["items"] == []
    assert [x["number"] for x in call(clients["tech1"], "GET", "/api/reports")[1]["view"]["items"]] == [number]
    assert len(call(clients["rev1"], "GET", "/api/reports")[1]["view"]["items"]) == 1


def test_a_device_cannot_spoof_who_added_a_word_name_a_missing_part_or_date_it_in_the_future(clients):  # noqa: F811
    db, tech = clients["tech1"].app.state.db, clients["tech1"]
    model = db.query("MATCH (e:Equipment {asset_id: 'QC-01'}) RETURN e.model_id AS m")[0]["m"]
    part = wording.targets(db, model)["part"][0]
    row = lambda word, **kw: {"key": f"{model}:{word}", "word": word, "means": part, "kind": "part",  # noqa: E731
                              "model": model, "added_by": "tech1", "added_at": "2026-12-01T00:00:00.000000Z",
                              "removed_at": None, "uses": 0, **kw}
    # a manager adds a word for them; the device later tries to replace it
    assert call(clients["rev1"], "POST", "/api/words/people/tech1/add",
                json={"word": "boss", "asset_id": "QC-01", "kind": "part", "target": part})[0] == 200
    words = [row("lift", added_by="rev1"), row("ghost", means="No such part"), row("later", added_at="9999-01-01T00:00:00.000000Z"),
             row("boss", means=wording.targets(db, model)["part"][-1], added_at="9999-01-01T00:00:00.000000Z")]
    assert call(tech, "POST", "/api/sync", json={"words": words, "unsure": [], "version": None})[0] == 200
    got = {w["word"]: w for w in layer.records("tech1")}
    assert got["lift"]["added_by"] == "tech1"                                    # never as a manager
    assert "ghost" not in got                                                    # not a part of this equipment
    assert got["later"]["added_at"] < "9999"                                     # not after now
    assert got["boss"]["added_by"] == "rev1" and got["boss"]["means"] == part    # a manager's word stays
    assert db.query("MATCH (e:AuditEvent {event_type: 'own_words_synced'}) RETURN count(e) AS n")[0]["n"] == 1


def test_the_device_copy_carries_no_names_of_who_did_what(clients):  # noqa: F811
    db = clients["tech1"].app.state.db
    fan_incident(db, Clock())
    nodes = sync.export_site(db)["nodes"]
    assert not [n for n in nodes if "tech1" in str(n["props"])]


def test_a_draft_with_numbers_not_in_the_facts_is_asked_again_then_falls_back(db):
    iid = fan_incident(db, Clock())
    drafts = iter(["tech1 saw the heatsink at 97 degrees.", "tech1 replaced the cooling fan; it runs again."])
    asked = []
    assert report.draft(db, iid, ask=lambda p: asked.append(p) or next(drafts)) == "tech1 replaced the cooling fan; it runs again."
    assert "numbers that are not in the facts (97)" in asked[1]
    facts = report.draft(db, iid)
    assert report.draft(db, iid, ask=lambda p: "Current rose to 9731 amps.") == facts
    assert report.draft(db, iid, ask=lambda p: "tech1 checked 2 readings at 32 and 85.") == \
        "tech1 checked 2 readings at 32 and 85."                                # the facts' own numbers pass


def test_a_draft_with_a_made_up_measurement_is_refused_but_a_plain_count_passes(db):
    iid = fan_incident(db, Clock())
    facts = report.draft(db, iid)
    for made_up in ("tech1 found the air gap at 2 mm.", "tech1 saw the pressure at 1.5 bar.",
                    "tech1 measured 3 A on the fan.", "The fan ran at 5% speed.", "It cooled by 4 degrees."):
        assert report.draft(db, iid, ask=lambda p, t=made_up: t) == facts, made_up
    assert report.draft(db, iid, ask=lambda p: "tech1 checked 2 readings.") == "tech1 checked 2 readings."


def test_photo_readings_stay_in_the_conversation_unchecked(clients, monkeypatch):  # noqa: F811
    from core import conversation
    from core.perception import vlm
    tech = clients["tech1"]
    monkeypatch.setattr(vlm, "enabled", lambda: True)          # photo reading on; the agent itself has no model
    monkeypatch.setattr(vlm, "chat_model", lambda: None)
    monkeypatch.setattr(vlm, "extract", lambda data, kind: {})
    monkeypatch.setattr(vlm, "normalize", lambda raw, reg, codes: {
        "observations": [{"key": "cooling_fan_status", "value": "stopped"}], "fault_code_candidates": [],
        "unreadable": []})
    _, b = call(tech, "POST", "/api/triage", json={"asset_id": "CR-01", "text": "drive is hot", "keep": True})
    cid = b["refs"]["conversation_id"]
    r = tech.post(f"/api/triage/photo?asset_id=CR-01&conversation_id={cid}&keep=true",
                  files={"file": ("p.jpg", b"x", "image/jpeg")})
    assert r.status_code == 200
    got = next(o for o in r.json()["refs"]["readings"] if o["key"] == "cooling_fan_status")
    assert got["status"] == "EXTRACTED"
    db = tech.app.state.db
    kept = next(c for c in conversation.mine(db, "tech1", "active") if c["id"] == cid)["request"]["readings"]
    assert kept == [{"key": "cooling_fan_status", "value": "stopped", "needs_check": True}]
    # the next turn sends what was kept: still unchecked, so it rules nothing out
    _, b = call(tech, "POST", "/api/triage", json={"asset_id": "CR-01", "text": "drive is hot", "keep": True,
                                                   "conversation_id": cid, "readings": kept})
    assert [o["status"] for o in b["refs"]["readings"] if o["key"] == "cooling_fan_status"] == ["EXTRACTED"]


def test_causes_whose_repair_failed_are_passed_to_a_new_diagnosis(clients, monkeypatch):  # noqa: F811
    seen, real = [], triage_agent.run
    monkeypatch.setattr(triage_agent, "run", lambda *a, excluded=None, **kw: seen.append(excluded) or real(*a, excluded=excluded, **kw))
    body = {"asset_id": "CR-01", "text": "fan not spinning", "excluded_causes": ["cause:PL-CR01:fan_failure"]}
    assert call(clients["tech1"], "POST", "/api/triage", json=body)[0] == 200
    assert seen == [["cause:PL-CR01:fan_failure"]]
