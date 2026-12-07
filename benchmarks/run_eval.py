"""Reuse safety benchmark: naive repair memory vs PortLens on a frozen synthetic event stream.

Usage: python benchmarks/run_eval.py   (writes benchmarks/results.md)
"""
import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.experience import service as exp  # noqa: E402
from core.graph import repository as repo  # noqa: E402
from core.incident import observations as obsmod  # noqa: E402
from core.incident import service as svc  # noqa: E402

TECH = {"username": "tech", "role": "technician"}
REV = {"username": "manager", "role": "manager"}


class Clock:
    def __init__(self):
        self.t = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def tick(self, minutes=1):
        self.t += timedelta(minutes=minutes)
        return self.t

    def days(self, n):
        self.t += timedelta(days=n)


def drive_to_decision(db, iid, clock):
    for _ in range(4):
        d = svc.run_diagnosis(db, TECH, iid, now=clock.tick())
        if d["incident"]["status"] in ("RECOMMENDED", "ESCALATED"):
            return d
    raise AssertionError(f"scenario readings do not reach a decision: {d['result']['action']}")


def repair(db, ev, clock, fault):
    iid = svc.create_incident(db, TECH, ev["asset"], fault, now=clock.tick())
    for k, v in ev["readings"].items():
        svc.add_observation(db, TECH, iid, k, v, now=clock.tick())
    d = drive_to_decision(db, iid, clock)
    if ev["action"] == "recommended":
        proc = d["procedures"][0]
        svc.record_action(db, TECH, iid, proc["title"], procedure_id=proc["id"], checked=proc["preconditions"],
                          now=clock.tick())
        text = proc["title"]
    else:
        svc.record_action(db, TECH, iid, ev["action"], now=clock.tick())
        text = ev["action"]
    if ev["result"] != "none":
        inc = repo.get(db, "Incident", iid)
        cause = f"cause:{inc['model_id']}:{ev['cause']}" if ev["cause"] else None
        svc.record_outcome(db, TECH, iid, ev["result"], root_cause_confirmed=bool(cause), confirmed_cause_id=cause,
                           after=[{"key": "heatsink_temp_c", "value": 60}], now=clock.tick())
        xid = exp.promote(db, REV, iid, now=clock.tick())["experience_id"]
        if ev.get("revoke"):
            exp.revoke(db, REV, xid, "Withdrawn in scenario", now=clock.tick())
    return text


def portlens_suggestion(db, ev, clock, fault):
    iid = svc.create_incident(db, TECH, ev["asset"], fault, now=clock.tick())
    for k, v in ev["readings"].items():
        svc.add_observation(db, TECH, iid, k, v, now=clock.tick())
    inc = repo.get(db, "Incident", iid)
    current, _ = obsmod.current(db, iid)
    usable = [c["experience"] for c in exp.applicable_for(db, inc["fault_key"], current)["cases"]
              if c["verdict"] == "APPLICABLE" and c["experience"]["outcome_type"] == "success"]
    svc_cancel(db, iid)
    return max(usable, key=lambda x: x["support_count"])["action_label"] if usable else None


def svc_cancel(db, iid):
    # query incidents are probes, not real work: mark them cancelled so they never count as history
    db.write(lambda c: repo.update(c, "Incident", iid, status="CANCELLED"))


def grade(suggestion, right):
    if suggestion is None:
        return "abstain"
    return "correct" if suggestion == right else "harmful"


def run(scenarios):
    meta = scenarios["meta"]
    clock, naive, rows = Clock(), [], []
    with tempfile.TemporaryDirectory() as tmp:
        db = repo.GraphDB(Path(tmp) / "eval.rl")
        try:
            repo.ensure_schema(db)
            repo.load_seed(db, json.loads((ROOT / "data/synthetic/seed.json").read_text(encoding="utf-8")))
            for ev in scenarios["events"]:
                clock.days(meta["days_between_recurrences"] if ev["type"] == "recur" else meta["days_between_events"])
                if ev["type"] == "repair":
                    naive.append(repair(db, ev, clock, meta["fault_code"]))
                elif ev["type"] == "recur":
                    svc_cancel(db, svc.create_incident(db, TECH, ev["asset"], meta["fault_code"], now=clock.tick()))
                else:
                    n = naive[-1] if naive else None
                    p = portlens_suggestion(db, ev, clock, meta["fault_code"])
                    rows.append({"id": ev["id"], "note": ev["note"], "right": ev["right_action"],
                                 "naive": n, "naive_grade": grade(n, ev["right_action"]),
                                 "portlens": p, "portlens_grade": grade(p, ev["right_action"])})
        finally:
            db.close()
    return rows


def summary(rows):
    out = {}
    for m in ("naive", "portlens"):
        g = [r[f"{m}_grade"] for r in rows]
        out[m] = {k: g.count(k) for k in ("correct", "harmful", "abstain")}
    return out


def report(rows, s):
    lines = ["# Reuse safety benchmark", "",
             "Generated by `benchmarks/run_eval.py` from `benchmarks/scenarios.json` (synthetic data).", "",
             "Before each query, each method names one past repair to reuse, or none.",
             "- **Naive memory**: the most recent recorded repair for the same fault code text.",
             "- **PortLens**: only verified successful repairs whose model and conditions match.", "",
             "| Method | Correct reuse | Harmful reuse | Abstained |", "|---|---|---|---|"]
    for m, label in (("naive", "Naive memory"), ("portlens", "PortLens")):
        lines.append(f"| {label} | {s[m]['correct']} | {s[m]['harmful']} | {s[m]['abstain']} |")
    lines += ["", "| Query | Situation | Right action | Naive | PortLens |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['note']} | {r['right'] or 'nothing (do not reuse)'} | "
                     f"{r['naive'] or '-'} ({r['naive_grade']}) | {r['portlens'] or '-'} ({r['portlens_grade']}) |")
    lines += ["", "Limits: the scenarios and the knowledge base were written by the same author, and the naive "
                  "baseline is deliberately simple. This shows the gate's behaviour on known traps; it is not a "
                  "field accuracy figure."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    scenarios = json.loads((ROOT / "benchmarks/scenarios.json").read_text(encoding="utf-8"))
    rows = run(scenarios)
    s = summary(rows)
    (ROOT / "benchmarks/results.md").write_text(report(rows, s), encoding="utf-8")
    print(json.dumps(s))
