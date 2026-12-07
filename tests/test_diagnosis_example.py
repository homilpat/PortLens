"""Spec §11 worked example, value by value, through the real Relate store."""
import pytest

from core.diagnosis import engine
from core.diagnosis.diagnose import diagnose

FK = "PL-CR01:T01"
FAN, FILTER, AMB, OVL = (f"cause:PL-CR01:{n}" for n in ("fan_failure", "filter_clogged", "high_ambient",
                                                          "sustained_overload"))


def conf(v):
    return {"value": v, "status": "CONFIRMED"}


def ev(result):
    return dict(result["ranked"])


def test_step1_requests_trend_screen(db):
    r = diagnose(db, FK, {})
    assert r["active"] == sorted([FAN, FILTER, AMB, OVL])
    scores = ev(r)
    assert scores["ev:trend_screen"] == pytest.approx(0.543, abs=1e-3)
    assert scores["ev:load_log"] == pytest.approx(0.41)
    assert scores["ev:fan_check"] == pytest.approx(0.17)
    assert scores["ev:filter_check"] == pytest.approx(0.0867, abs=1e-3)
    assert r["action"] == "REQUEST_EVIDENCE" and r["evidence"] == "ev:trend_screen"


def test_step2_and_3_narrow_to_fan_or_filter(db):
    obs = {"ambient_temp_c": conf(32), "output_current_pct": conf(85)}
    r = diagnose(db, FK, obs, acquired=["ev:trend_screen"], requests_made=1)
    s = {c: v["score"] for c, v in r["scored"].items()}
    assert s == {FAN: 2.5, FILTER: 2.5, AMB: -0.5, OVL: -0.5}
    assert r["active"] == sorted([FAN, FILTER])
    scores = ev(r)
    assert scores["ev:fan_check"] == pytest.approx(0.42)
    assert scores["ev:filter_check"] == pytest.approx(-0.08)
    assert scores["ev:load_log"] == pytest.approx(-0.04)
    assert r["action"] == "REQUEST_EVIDENCE" and r["evidence"] == "ev:fan_check"


def test_step4_recommends_fan_after_two_requests(db):
    obs = {"ambient_temp_c": conf(32), "output_current_pct": conf(85), "cooling_fan_status": conf("stopped")}
    r = diagnose(db, FK, obs, acquired=["ev:trend_screen", "ev:fan_check"], requests_made=2)
    assert r["scored"][FAN]["score"] == 4.5 and r["scored"][FILTER]["score"] == 1.5
    assert r["active"] == [FAN]
    assert r["action"] == "RECOMMENDED" and r["cause"] == FAN


def test_confirmed_running_fan_eliminates_fan_cause(db):
    r = diagnose(db, FK, {"cooling_fan_status": conf("running")})
    assert r["scored"][FAN]["state"] == "ELIMINATED"


def test_unconfirmed_observation_cannot_eliminate(db):
    r = diagnose(db, FK, {"cooling_fan_status": {"value": "running", "status": "EXTRACTED"}})
    assert r["scored"][FAN]["state"] != "ELIMINATED"


def test_value_inside_margin_is_unknown(db):
    r = diagnose(db, FK, {"ambient_temp_c": conf(41)})  # threshold 40, margin 2
    assert r["scored"][AMB]["score"] == 0.5


def test_experience_alone_cannot_conclude(db):
    r = diagnose(db, FK, {}, priors={FAN: 5.0})  # capped at 1.0
    assert r["scored"][FAN]["score"] == 1.5
    assert r["action"] == "REQUEST_EVIDENCE"
    assert sorted(r["active"]) == sorted([FAN, FILTER, AMB, OVL])


def test_request_limit_escalates(db):
    r = diagnose(db, FK, {}, requests_made=engine.MAX_REQUESTS)
    assert r["action"] == "ESCALATED"


def test_identity_first(db):
    assert diagnose(db, FK, {}, identity_confirmed=False)["action"] == "REQUEST_IDENTITY"


def test_disallowed_evidence_never_requested(db):
    r = diagnose(db, "PL-CR01:C01", {})
    assert "ev:insulation_test" not in ev(r)


def test_graph_data_drives_the_request(db):
    """Adding one condition node changes which evidence is requested (not hard-coded)."""
    obs = {"ambient_temp_c": conf(32), "output_current_pct": conf(85)}
    before = diagnose(db, FK, obs, acquired=["ev:trend_screen"], requests_made=1)
    assert ev(before)["ev:filter_check"] < 0
    db.write(lambda c: c.execute(
        "MATCH (c:Cause {id: $cause}), (k:ObservationKey {key: 'fan_filter_condition'}) "
        "CREATE (c)-[:DISTINGUISHED_BY]->(:DiagnosticCondition {id: 'cond:test', cell: 'NORMAL', "
        "strength: 'weak', exclusive: false})-[:ON_KEY]->(k)", {"cause": FAN}))
    after = diagnose(db, FK, obs, acquired=["ev:trend_screen"], requests_made=1)
    assert ev(after)["ev:filter_check"] > 0


def test_code_with_nothing_documented_hands_over_to_the_person(db):
    # unregistered codes are refused when the incident is opened; "Other" has no documented causes
    assert diagnose(db, "PL-CR01:OTHER", {})["action"] == "ESCALATED"
    assert diagnose(db, "PL-CR01:Z99", {})["action"] == "ESCALATED"
