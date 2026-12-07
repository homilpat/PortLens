"""Backup round trip, compaction, archive and capacity (spec §13)."""
import json
from datetime import timedelta
from pathlib import Path

import pytest

from core.audit import chain
from core.experience import service as exp
from core.graph import repository as repo
from core.incident import service as svc
from core.storage import store
from test_experience_loop import REV, TECH, Clock, fan_incident

SEED = json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8"))


def fresh(path):
    db = repo.GraphDB(path)
    repo.ensure_schema(db)
    repo.load_seed(db, SEED)
    return db


def test_backup_restores_identically(db, tmp_path):
    clock = Clock()
    exp.promote(db, REV, fan_incident(db, clock), now=clock())
    m = store.backup(db, tmp_path / "bk")
    nodes, rels, _ = store.read_jsonl(tmp_path / "bk")
    copy = repo.GraphDB(tmp_path / "copy.rl")
    try:
        store.load(copy, nodes, rels)
        assert store.write_jsonl(tmp_path / "bk2", *store.snapshot(copy))["sha256"] == m["sha256"]
        assert chain.verify(copy) is None
    finally:
        copy.close()


def test_tampered_export_is_refused(db, tmp_path):
    store.backup(db, tmp_path / "bk")
    p = tmp_path / "bk" / "nodes.jsonl"
    p.write_text(p.read_text(encoding="utf-8").replace("Cooling fan", "Coolant fan"), encoding="utf-8")
    with pytest.raises(ValueError):
        store.read_jsonl(tmp_path / "bk")


def test_compaction_keeps_everything_and_previous_file(tmp_path):
    path = tmp_path / "s" / "portlens.rl"
    path.parent.mkdir()
    db = fresh(path)
    clock = Clock()
    exp.promote(db, REV, fan_incident(db, clock), now=clock())
    for i in range(30):  # churn: create and delete to grow the file
        db.write(lambda c, i=i: c.execute("CREATE (:Scratch {id: $id, pad: $pad})", {"id": f"s{i}", "pad": "x" * 5000}))
    db.write(lambda c: c.execute("MATCH (n:Scratch) DETACH DELETE n"))
    before = store.snapshot(db)
    db.close()
    r = store.compact(path)
    assert (path.parent / "portlens.prev.rl").exists() and r["bytes_after"] <= r["bytes_before"]
    db = repo.GraphDB(path)
    try:
        assert store.snapshot(db) == before and chain.verify(db) is None
    finally:
        db.close()
    assert not store.needs_compaction(path)


def test_archive_moves_only_old_unused_incidents(db, tmp_path):
    clock = Clock()
    kept = fan_incident(db, clock)
    exp.promote(db, REV, kept, now=clock())  # knowledge provenance: stays hot
    old = svc.create_incident(db, TECH, "CR-02", "T01", now=clock())
    svc.add_observation(db, TECH, old, "cooling_fan_status", "running", now=clock())
    svc.add_evidence(db, TECH, old, b"\x89PNG fake", "image/png", tmp_path, now=clock())
    svc.record_action(db, TECH, old, "Checked wiring", now=clock())
    svc.record_outcome(db, TECH, old, "inconclusive", root_cause_confirmed=False,
                       after=[{"key": "heatsink_temp_c", "value": 70}], now=clock())
    recent = svc.create_incident(db, TECH, "ST-01", "T01", now=clock(60 * 24 * 200))
    svc.record_action(db, TECH, recent, "Reset", now=clock())
    svc.record_outcome(db, TECH, recent, "failure", root_cause_confirmed=False,
                       after=[{"key": "heatsink_temp_c", "value": 70}], now=clock())

    seen_before = {fk: f["occurrences"] for fk, f in exp.frequency(db).items()}
    r = store.archive(db, tmp_path / "archive", tmp_path, clock.t + timedelta(days=1))
    assert {fk: f["occurrences"] for fk, f in exp.frequency(db).items()} == seen_before
    assert r["incidents"] == 1 and r["evidence_files_moved"] == 1
    left = {x["id"] for x in db.query("MATCH (i:Incident) RETURN i.id AS id")}
    assert left == {kept, recent}
    assert chain.verify(db) is None
    nodes, _, manifest = store.read_jsonl(tmp_path / "archive" / r["archive_ref"])
    assert {n["props"]["id"] for n in nodes if n["label"] == "Incident"} == {old}
    assert list((tmp_path / "archive" / "evidence").rglob("*.png"))
    assert exp.applicable_for(db, "PL-CR01:T01", {})["cases"]  # knowledge still resolves


def test_capacity_levels(tmp_path, monkeypatch):
    p = tmp_path / "x.rl"
    p.write_bytes(b"0" * 100)
    monkeypatch.setattr(store, "BUDGET_BYTES", 130)
    assert store.capacity(p)["level"] == "warn"
    monkeypatch.setattr(store, "BUDGET_BYTES", 120)
    assert store.capacity(p)["level"] == "propose_archive"
