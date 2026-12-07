"""Fault and repair reports: issued once, numbered, tamper-evident, kept forever, plain English only."""
import re
from datetime import timedelta

import pytest

from core.audit import chain
from core.common import DomainError
from core.experience import service as exp
from core.incident import service as svc
from core.report import service as report
from core.storage import store
from test_api import FORBIDDEN
from test_experience_loop import REV, TECH, Clock, fan_incident


def visible_text(page):
    page = re.sub(r"<style.*?</style>", "", page, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", page).split())


def test_issued_once_numbered_and_stored(db, tmp_path):
    clock = Clock()
    a = fan_incident(db, clock)
    n1 = report.issue(db, TECH, a, tmp_path, now=clock())
    assert n1 == "PL-2026-00001" and report.issue(db, TECH, a, tmp_path, now=clock()) == n1
    b = fan_incident(db, clock, asset="CR-02")
    assert report.issue(db, TECH, b, tmp_path, now=clock()) == "PL-2026-00002"
    r, state = report.check(db, n1, tmp_path)
    assert state == "intact" and (tmp_path / r["relative_path"]).exists()
    assert chain.verify(db) is None


def test_not_before_result(db, tmp_path):
    iid = svc.create_incident(db, TECH, "CR-01", "T01")
    with pytest.raises(DomainError):
        report.issue(db, TECH, iid, tmp_path)


def test_edited_file_is_detected(db, tmp_path):
    n = report.issue(db, TECH, fan_incident(db, Clock()), tmp_path)
    r, _ = report.check(db, n, tmp_path)
    p = tmp_path / r["relative_path"]
    p.write_text(p.read_text(encoding="utf-8").replace("Replaced the cooling fan", "Cleaned the fan"), encoding="utf-8")
    assert report.check(db, n, tmp_path)[1] == "changed"
    p.unlink()
    assert report.check(db, n, tmp_path)[1] == "missing"


def test_content_is_complete_and_plain(db, tmp_path):
    n = report.issue(db, TECH, fan_incident(db, Clock()), tmp_path)
    r, _ = report.check(db, n, tmp_path)
    text = visible_text((tmp_path / r["relative_path"]).read_text(encoding="utf-8"))
    for expected in ("CR-01 (PL-CR01)", "T01", "Cooling fan stopped", "Cooling fan failure — most likely",
                     "Replaced the cooling fan", "Done by tech1", "Work permit issued", "Cooling fan running",
                     "Fixed — the fault is gone", "All records were intact"):
        assert expected in text, expected
    leaks = [p.pattern for p in FORBIDDEN if p.search(text)]
    assert not leaks, leaks


def test_reports_survive_archiving(db, tmp_path):
    clock = Clock()
    iid = svc.create_incident(db, TECH, "CR-02", "T01", now=clock())
    svc.record_action(db, TECH, iid, "Checked wiring", now=clock())
    svc.record_outcome(db, TECH, iid, "inconclusive", root_cause_confirmed=False,
                       after=[{"key": "heatsink_temp_c", "value": 70}], now=clock())
    n = report.issue(db, TECH, iid, tmp_path, now=clock())
    assert store.archive(db, tmp_path / "archive", tmp_path, clock.t + timedelta(days=200))["incidents"] == 1
    assert report.check(db, n, tmp_path)[1] == "intact"


def test_knowledge_points_to_reports(db, tmp_path):
    clock = Clock()
    a, b = fan_incident(db, clock), fan_incident(db, clock, asset="CR-02")
    numbers = {report.issue(db, TECH, i, tmp_path, now=clock()) for i in (a, b)}
    exp.promote(db, REV, a, now=clock())
    exp.promote(db, REV, b, now=clock())
    rows = db.query("MATCH (x:Experience)-[:DERIVED_FROM]->(:Incident)-[:HAS_REPORT]->(r:Report) "
                    "RETURN count(DISTINCT x) AS n, collect(r.number) AS nums")[0]
    assert rows["n"] == 1 and set(rows["nums"]) == numbers
