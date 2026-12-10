"""Closed loop: diagnose -> act -> verify -> promote -> reuse / refuse / recur / revoke (spec §6, §7, §9)."""
from datetime import datetime, timedelta, timezone

import pytest

from core.audit import chain
from core.common import DomainError
from core.experience import service as exp
from core.graph import repository as repo
from core.incident import observations as obsmod
from core.incident import service as svc

TECH = {"username": "tech1", "role": "technician"}
REV = {"username": "rev1", "role": "manager"}
REV2 = {"username": "rev2", "role": "manager"}
FAN = "cause:PL-CR01:fan_failure"
FAN_PROC = "proc:PL-CR01:fan_failure@v1"
PRECONDITIONS = ["Work permit issued", "Power isolated and locked out"]


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)

    def __call__(self, minutes=1):
        self.t += timedelta(minutes=minutes)
        return self.t


@pytest.fixture
def clock():
    return Clock()


def fan_incident(db, clock, asset="CR-01", fan="stopped", actor=TECH, verify=True, result="success", timing=None):
    """Runs the spec §11 path to a recommendation, then repair and outcome."""
    iid = svc.create_incident(db, actor, asset, "T01", now=clock())
    svc.add_observation(db, actor, iid, "ambient_temp_c", 32, evidence_type="ev:trend_screen", now=clock())
    svc.add_observation(db, actor, iid, "output_current_pct", 85, evidence_type="ev:trend_screen", now=clock())
    if timing:
        svc.add_observation(db, actor, iid, "fault_timing", timing, evidence_type="ev:fault_history_screen", now=clock())
    svc.run_diagnosis(db, actor, iid, now=clock())
    svc.add_observation(db, actor, iid, "cooling_fan_status", fan, evidence_type="ev:fan_check", now=clock())
    d = svc.run_diagnosis(db, actor, iid, now=clock())
    assert d["result"]["action"] == "RECOMMENDED" and d["result"]["cause"] == FAN
    svc.record_action(db, actor, iid, "Replaced the cooling fan", procedure_id=FAN_PROC, checked=PRECONDITIONS,
                      now=clock())
    if verify:
        svc.record_outcome(db, actor, iid, result, root_cause_confirmed=True, confirmed_cause_id=FAN,
                           after=[{"key": "cooling_fan_status", "value": "running"},
                                  {"key": "heatsink_temp_c", "value": 60}], now=clock())
    return iid


def observe(db, asset, clock, **obs):
    iid = svc.create_incident(db, TECH, asset, "T01", now=clock())
    for k, v in obs.items():
        svc.add_observation(db, TECH, iid, k, v, now=clock())
    current, _ = obsmod.current(db, iid)
    return iid, current


def test_full_loop_promotes_and_reuses(db, clock):
    iid = fan_incident(db, clock)
    p = exp.promote(db, REV, iid, now=clock())
    assert p["created"] and p["status"] == "VERIFIED_ACTIVE"
    _, current = observe(db, "CR-02", clock, ambient_temp_c=32, output_current_pct=85, cooling_fan_status="stopped")
    view = exp.applicable_for(db, "PL-CR01:T01", current)
    assert [c["verdict"] for c in view["cases"]] == ["APPLICABLE"]
    assert view["priors"] == {FAN: 0.5}


def test_refuses_other_model_and_mismatched_conditions(db, clock):
    exp.promote(db, REV, fan_incident(db, clock), now=clock())
    _, st = observe(db, "ST-01", clock, cooling_fan_status="stopped")
    assert exp.applicable_for(db, "PL-ST01:T01", st)["cases"][0]["reason"] == "other_model"
    _, running = observe(db, "CR-02", clock, ambient_temp_c=32, output_current_pct=85, cooling_fan_status="running")
    v = exp.applicable_for(db, "PL-CR01:T01", running)
    assert v["cases"][0]["verdict"] == "NOT_APPLICABLE" and v["priors"] == {}
    _, nothing = observe(db, "CR-02", clock)
    assert exp.applicable_for(db, "PL-CR01:T01", nothing)["cases"][0]["verdict"] == "REFERENCE_ONLY"


def test_two_person_rule(db, clock):
    iid = fan_incident(db, clock, actor=REV)
    with pytest.raises(DomainError) as e:
        exp.promote(db, REV, iid, now=clock())
    assert e.value.kind == "forbidden"
    assert exp.promote(db, REV2, iid, now=clock())["created"]


def test_unverified_or_inconclusive_never_promoted(db, clock):
    with pytest.raises(DomainError):
        exp.promote(db, REV, fan_incident(db, clock, verify=False), now=clock())
    with pytest.raises(DomainError):
        exp.promote(db, REV, fan_incident(db, clock, asset="CR-02", result="inconclusive"), now=clock())


def test_promotion_is_idempotent_and_same_experience_accumulates(db, clock):
    first = fan_incident(db, clock)
    a = exp.promote(db, REV, first, now=clock())
    assert exp.promote(db, REV, first, now=clock()) == {"experience_id": a["experience_id"], "created": False}
    b = exp.promote(db, REV, fan_incident(db, clock, asset="CR-02"), now=clock())
    assert b == {"experience_id": a["experience_id"], "created": False}
    n = db.query("MATCH (x:Experience) RETURN count(x) AS c, max(x.support_count) AS s")[0]
    assert (n["c"], n["s"]) == (1, 2)


def test_failed_repair_warns_but_adds_no_prior(db, clock):
    exp.promote(db, REV, fan_incident(db, clock, result="failure"), now=clock())
    _, current = observe(db, "CR-02", clock, ambient_temp_c=32, output_current_pct=85, cooling_fan_status="stopped")
    v = exp.applicable_for(db, "PL-CR01:T01", current)
    assert v["cases"][0]["verdict"] == "APPLICABLE" and v["cases"][0]["experience"]["outcome_type"] == "failure"
    assert v["priors"] == {}


def test_recurrence_halves_then_quarantines(db, clock):
    xid = exp.promote(db, REV, fan_incident(db, clock), now=clock())["experience_id"]
    svc.create_incident(db, TECH, "CR-01", "T01", now=clock(60 * 24))
    _, current = observe(db, "CR-02", clock, ambient_temp_c=32, output_current_pct=85, cooling_fan_status="stopped")
    assert exp.applicable_for(db, "PL-CR01:T01", current)["priors"] == {FAN: 0.25}
    svc.create_incident(db, TECH, "CR-01", "T01", now=clock(60 * 24))
    x = db.query("MATCH (x:Experience {id: $id}) RETURN x.status AS s", {"id": xid})[0]
    assert x["s"] == "QUARANTINED"
    assert exp.applicable_for(db, "PL-CR01:T01", current)["priors"] == {}


def test_no_recurrence_after_window(db, clock):
    exp.promote(db, REV, fan_incident(db, clock), now=clock())
    svc.create_incident(db, TECH, "CR-01", "T01", now=clock(60 * 24 * 31))
    assert db.query("MATCH ()-[r:RECURRENCE_OF]->() RETURN count(r) AS c")[0]["c"] == 0


def test_revoked_is_kept_but_never_reused(db, clock):
    xid = exp.promote(db, REV, fan_incident(db, clock), now=clock())["experience_id"]
    exp.revoke(db, REV, xid, "Fan model was recalled", now=clock())
    _, current = observe(db, "CR-02", clock, ambient_temp_c=32, output_current_pct=85, cooling_fan_status="stopped")
    v = exp.applicable_for(db, "PL-CR01:T01", current)
    assert v["cases"][0]["verdict"] == "EXCLUDED" and v["priors"] == {}
    assert db.query("MATCH (x:Experience {id: $id}) RETURN count(x) AS c", {"id": xid})[0]["c"] == 1


def test_record_contradicting_exclusion_rule_is_quarantined(db, clock):
    iid = svc.create_incident(db, TECH, "CR-01", "T01", now=clock())
    for k, v in (("ambient_temp_c", 32), ("output_current_pct", 85), ("cooling_fan_status", "running")):
        svc.add_observation(db, TECH, iid, k, v, now=clock())
    assert svc.run_diagnosis(db, TECH, iid, now=clock())["result"]["action"] == "RECOMMENDED"
    svc.record_action(db, TECH, iid, "Replaced the fan anyway", now=clock())
    svc.record_outcome(db, TECH, iid, "success", root_cause_confirmed=True, confirmed_cause_id=FAN,
                       after=[{"key": "heatsink_temp_c", "value": 60}], now=clock())
    p = exp.promote(db, REV, iid, now=clock())
    assert p["status"] == "QUARANTINED" and set(p["flags"]) == {"K2", "K3"}


def test_new_cause_waits_for_review_and_is_never_recommended(db, clock):
    iid = svc.create_incident(db, TECH, "CR-01", "T01", now=clock())
    for k, v in (("ambient_temp_c", 32), ("output_current_pct", 85), ("cooling_fan_status", "running")):
        svc.add_observation(db, TECH, iid, k, v, now=clock())
    svc.run_diagnosis(db, TECH, iid, now=clock())
    svc.record_action(db, TECH, iid, "Cleaned the heatsink fins", now=clock())
    svc.record_outcome(db, TECH, iid, "success", root_cause_confirmed=True, reported_cause_text="Dust on heatsink fins",
                       after=[{"key": "heatsink_temp_c", "value": 55}], now=clock())
    p = exp.promote(db, REV, iid, now=clock())
    assert p["status"] == "PENDING_REVIEW" and "K1" in p["flags"]
    assert not svc.procedures_for(db, db.query("MATCH (c:Cause {origin: 'field'}) RETURN c.id AS id")[0]["id"])


def test_repair_recorded_after_the_fact_and_only_managers_curate(db, clock):
    """Field order: fix first, then record the repair, then the readings from before it, then the result."""
    iid = svc.create_incident(db, TECH, "CR-02", "T01", now=clock())
    svc.record_action(db, TECH, iid, "Replaced the fan", procedure_id=FAN_PROC, checked=["Work permit issued"],
                      now=clock())
    for k, v in (("ambient_temp_c", 32), ("output_current_pct", 85), ("cooling_fan_status", "stopped")):
        svc.add_observation(db, TECH, iid, k, v, now=clock())
    act = db.query("MATCH (a:ExecutedAction) RETURN a.ai_recommended AS ai, a.checked AS checked")[0]
    assert act == {"ai": False, "checked": ["Work permit issued"]}
    with pytest.raises(DomainError):
        svc.record_action(db, TECH, iid, "again", now=clock())
    svc.record_outcome(db, TECH, iid, "success", root_cause_confirmed=True, confirmed_cause_id=FAN,
                       after=[{"key": "heatsink_temp_c", "value": 60}], now=clock())
    with pytest.raises(DomainError) as e:
        exp.promote(db, TECH, iid, now=clock())
    assert e.value.kind == "forbidden"
    assert exp.promote(db, REV, iid, now=clock())["created"]


def test_conflicting_values_are_flagged_and_resolved(db, clock):
    iid = svc.create_incident(db, TECH, "CR-01", "T01", now=clock())
    svc.add_observation(db, TECH, iid, "ambient_temp_c", 32, status="EXTRACTED", now=clock())
    second = svc.add_observation(db, TECH, iid, "ambient_temp_c", 45, status="EXTRACTED", now=clock())
    assert svc.run_diagnosis(db, TECH, iid, now=clock())["result"]["action"] == "REQUEST_RECONFIRM"
    svc.confirm_observation(db, TECH, iid, second, now=clock())
    current, conflict = obsmod.current(db, iid)
    assert not conflict and current["ambient_temp_c"]["value"] == 45


def test_invalid_input_is_rejected_with_plain_message(db, clock):
    iid = svc.create_incident(db, TECH, "CR-01", "T01", now=clock())
    with pytest.raises(DomainError) as e:
        svc.add_observation(db, TECH, iid, "ambient_temp_c", 500, now=clock())
    assert "outside the possible range" in e.value.message
    with pytest.raises(DomainError):
        svc.add_observation(db, TECH, iid, "cooling_fan_status", "spinning", now=clock())
    with pytest.raises(DomainError):
        svc.create_incident(db, TECH, "CR-01", "Z99", now=clock())


def test_audit_chain_intact_and_detects_tampering(db, clock):
    exp.promote(db, REV, fan_incident(db, clock), now=clock())
    assert chain.verify(db) is None
    db.write(lambda c: c.execute("MATCH (e:AuditEvent {seq: 3}) SET e.body = 'edited'"))
    assert chain.verify(db) == 3


def test_failed_write_leaves_no_audit_event(db, clock):
    before = db.query("MATCH (e:AuditEvent) RETURN count(e) AS c")[0]["c"]
    with pytest.raises(DomainError):
        svc.create_incident(db, TECH, "CR-99", "T01", now=clock())
    assert db.query("MATCH (e:AuditEvent) RETURN count(e) AS c")[0]["c"] == before


def test_frequency_counts_only_verified_fixes(db, clock):
    exp.promote(db, REV, fan_incident(db, clock), now=clock())
    exp.promote(db, REV, fan_incident(db, clock, asset="CR-02"), now=clock())
    exp.promote(db, REV, fan_incident(db, clock, asset="CR-01", result="failure"), now=clock(60 * 24 * 31))
    fan_incident(db, clock, asset="CR-02", verify=False)
    f = exp.frequency(db)["PL-CR01:T01"]
    assert f["occurrences"] == 4
    assert f["fixes"] == [{"cause": FAN, "action": "Replace the cooling fan", "count": 2}]


def test_outcome_in_the_same_clock_tick_as_the_action_is_accepted(db):
    from datetime import datetime, timezone
    t = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)
    iid = svc.create_incident(db, TECH, "CR-01", "T01", now=t)
    svc.add_observation(db, TECH, iid, "cooling_fan_status", "stopped", now=t)
    svc.record_action(db, TECH, iid, "Replaced the cooling fan", now=t)
    svc.record_outcome(db, TECH, iid, "success", root_cause_confirmed=False,
                       after=[{"key": "cooling_fan_status", "value": "running"}], now=t)
    assert exp.promote(db, REV, iid, now=t)["created"] is True


def test_a_repair_that_did_not_work_reopens_diagnosis_without_the_cause_tried(db):
    clock = Clock()
    ok = fan_incident(db, clock, asset="CR-01")
    with pytest.raises(DomainError):          # only a repair that did not fix the fault can be diagnosed again
        svc.reopen(db, TECH, ok, now=clock())
    iid = fan_incident(db, clock, asset="CR-01", result="failure")
    assert svc.reopen(db, TECH, iid, now=clock()) == [FAN]
    inc = repo.get(db, "Incident", iid)
    assert inc["status"] == "AWAITING_EVIDENCE" and inc["requests_made"] == 0
    d = svc.run_diagnosis(db, TECH, iid, now=clock())
    assert d["result"]["scored"][FAN]["state"] == "ELIMINATED" and d["result"].get("cause") != FAN
    # the failed repair stays on record
    assert db.query("MATCH (:Incident {id: $i})-[:HAS_ACTION]->(:ExecutedAction)-[:HAS_OUTCOME]->(o:Outcome) "
                    "RETURN o.result AS r", {"i": iid})[0]["r"] == "failure"
