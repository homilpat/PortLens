"""Regression guard: the reuse gate must never reuse a harmful repair on the frozen benchmark."""
import json
from pathlib import Path

from benchmarks import run_eval


def test_portlens_never_reuses_harmfully():
    scenarios = json.loads(Path("benchmarks/scenarios.json").read_text(encoding="utf-8"))
    s = run_eval.summary(run_eval.run(scenarios))
    assert s["portlens"]["harmful"] == 0
    assert s["portlens"]["correct"] >= s["naive"]["correct"]
