"""The synthetic PL-STS40 manual: its text and the graph built from it must agree, and diagnosis must work on it."""
import hashlib
import json
import re
from pathlib import Path

from core.agent import triage_agent as agent
from core.diagnosis import triage
from core.graph import repository as repo
from core.perception import vlm
from test_agent import Scripted, number, obs, results

SEED = json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8"))
MAN = next(m for m in SEED["manuals"] if m["id"] == "SYN-STS40")
TEXT = Path(MAN["source"]).read_text(encoding="utf-8")
FAULTS = [f for f in SEED["faults"] if f["model"] == "PL-STS40" and f["causes"]]


def test_graph_seed_points_at_the_manual_text_it_was_built_from():
    assert hashlib.sha256(Path(MAN["source"]).read_bytes()).hexdigest() == MAN["sha256"]   # text not edited alone
    pages = {int(n): body for n, body in re.findall(r"<!-- page (\d+) -->\n(.*?)(?=<!-- page|\Z)", TEXT, re.S)}
    assert max(pages) == MAN["pages"] and "Synthetic" in TEXT[:400]
    for f in FAULTS:
        assert f"{f['code']} {f['description']}" in pages[f["page"]], f["code"]             # page reference is real
        for c in f["causes"]:
            assert f"### {c['title']}" in TEXT and c["signs"] in TEXT
            assert all(step in TEXT for step in c["procedure"]["steps"])
    assert len(FAULTS) == 13 and sum(len(f["causes"]) for f in FAULTS) == 46


def test_every_cause_can_be_confirmed_by_a_reading_someone_is_allowed_to_take(db):
    matrix = repo.model_matrix(db, "PL-STS40")
    assert len(matrix) == 46 and all(m["component"] and m["signs"] for m in matrix.values())
    keys = {c["key"] for m in matrix.values() for c in m["conditions"]}
    allowed = {k for e in repo.evidence_for_keys(db, keys).values() if e["allowed"] for k in e["provides"]}
    assert keys <= allowed
    man = db.query("MATCH (m:ManualVersion)-[:APPLIES_TO]->(:EquipmentModel {model: 'PL-STS40'}) "
                   "RETURN m.source AS s, m.pages AS p, m.sha256 AS h")[0]
    assert man["s"] == MAN["source"] and man["p"] == MAN["pages"] and man["h"] == MAN["sha256"]


def test_fixed_steps_diagnose_each_cause_from_its_own_reading(db):
    """Every cause, given its own abnormal reading, is found and guided with its own manual procedure."""
    matrix = repo.model_matrix(db, "PL-STS40")
    for cid, m in matrix.items():
        c = next(x for x in m["conditions"] if x["cell"] == "ABNORMAL")
        value = c["value"][0] if isinstance(c["value"], list) else \
            c["value"] + (10 if c["op"] == "gt" else -10) if isinstance(c["value"], (int, float)) else c["value"]
        t = triage.triage(db, "PL-STS40", {c["key"]: {"value": value, "status": "CONFIRMED"}})
        assert t["stage"] in ("ready", "narrowing"), (m["title"], t["stage"])
        assert m["title"] in [s["title"] for s in t["suggestions"]], m["title"]
        if t["stage"] == "ready":
            assert t["cause"]["title"] == m["title"] and t["guidance"]["text"]


def test_agent_works_on_the_larger_manual_within_the_model_input_size(db):
    listed = []

    def policy(messages):
        seen = results(messages)
        listed[:] = seen
        if not seen:
            return [("list_manual_causes", {})]
        return [("propose_cause", {"cause_number": number(messages, "Twistlock position sensor out of place"),
                                   "reason": "One lock light disagrees while all locks turn."})]
    t = agent.run(db, "PL-STS40", obs(twistlock_feedback="one_differs"), "one lock light is wrong",
                  llm=Scripted(policy=policy))
    assert t["stage"] == "ready" and t["cause"]["fault_code"] == "SP06"
    assert "lock and unlock ten times" in t["guidance"]["text"].lower()
    assert listed[0].count("\n") == 45 and len(listed[0]) < vlm.input_budget()   # the whole manual list fits one call
