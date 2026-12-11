"""Metric math of scripts/eval_agent.py, on hand-made cases (no model needed)."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("eval_agent", Path(__file__).resolve().parents[1] / "scripts/eval_agent.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


def case(cause, code, verdict, stage, questions=(), turn_seconds=(1.0,), fixed=0):
    return {"cause": cause, "fault_code": code, "verdict": verdict, "stage": stage, "questions": list(questions),
            "turns": len(turn_seconds), "turn_seconds": list(turn_seconds), "seconds": sum(turn_seconds),
            "fixed_step_turns": fixed}


CASES = [
    case("a1", "F1", "correct", "ready", ["q1", "q2"], (1.0, 2.0, 3.0)),
    case("a2", "F1", "wrong cause", "ready", ["q1", "q1"], (1.0, 1.0, 1.0), fixed=1),
    case("b1", "F2", "wrong cause", "likely", ["q1"], (2.0, 2.0)),
    case("b2", "F2", "unresolved", "narrowing", ["q1", "q2", "q3"], (1.0, 1.0, 1.0, 10.0)),
    case("c1", "F3", "correct", "ready", [], (4.0,)),
]


def test_percentile_interpolates():
    assert ev.percentile([1, 2, 3, 4, 5], 50) == 3
    assert ev.percentile(list(range(1, 101)), 95) == pytest.approx(95.05)
    assert ev.percentile([7], 95) == 7
    assert ev.percentile([], 95) is None


def test_wilson_interval():
    lo, hi = ev.wilson(1, 5)
    assert lo == pytest.approx(0.0362, abs=1e-3) and hi == pytest.approx(0.6245, abs=1e-3)
    assert ev.wilson(0, 0) == (0.0, 0.0)
    assert ev.wilson(0, 10)[0] == 0.0


def test_accuracy_and_unresolved():
    s = ev.summarize(CASES)
    assert s["accuracy"] == pytest.approx(0.4)
    assert s["accuracy_by_fault_code"] == {"F1": 0.5, "F2": 0.0, "F3": 1.0}
    assert s["accuracy_by_cause"]["a1"] == 1.0 and s["accuracy_by_cause"]["a2"] == 0.0
    assert s["macro_accuracy"] == pytest.approx(0.5)
    assert s["worst_fault_codes"][0] == ("F2", 0.0)
    assert s["unresolved"] == ["b2"]


def test_wrong_confident_counted_apart_from_likely():
    s = ev.summarize(CASES)
    assert s["wrong_confident"] == 1 and s["wrong_likely"] == 1
    assert s["wrong_confident_rate"] == pytest.approx(0.2)
    assert s["wrong_confident_ci95"] == pytest.approx(ev.wilson(1, 5))


def test_questions_latency_fallback():
    s = ev.summarize(CASES)
    assert s["questions_median"] == 2
    assert s["questions_p95"] == pytest.approx(2.8)
    assert s["repeated_questions"] == 1
    assert s["turn_seconds_p95"] == pytest.approx(ev.percentile([1, 2, 3, 1, 1, 1, 2, 2, 1, 1, 1, 10, 4], 95))
    assert s["case_seconds_p50"] == 4
    assert s["fallback_rate"] == pytest.approx(1 / 13)


def test_gate_exit_status(capsys):
    s = ev.summarize(CASES)
    assert ev.gate(s, {}) == 0
    assert ev.gate(s, {"min_accuracy": 0.3, "max_fallback_rate": 0.5}) == 0
    assert ev.gate(s, {"min_accuracy": 0.8, "max_wrong_confident": 0.5}) == 1
    out = capsys.readouterr().out
    assert "--min-accuracy 0.8" in out and "wrong-confident" not in out
