"""Set the first-turn limits from data, not by hand, and report them on data they were not set on.

Two limits, each chosen on 80% and checked on the other 20%, five times over (5-fold cross-validation):
  - the search gate: the technician's first words point clearly to causes (go on) or not (they choose the part):
    the closest cause under MIN, or causes on different parts within SPREAD of the closest -> ask. Should go on: the
    true cause is among the 6 the search puts first. Should ask: it is not, the report is unrelated or not in the
    manual, or a part was called by a nickname and the closest cause is on another part.
    (A gap to the 6th cause was tried before and did not help; it is left out.)
  - the same-word limit: a word they used is a changed form of a site wording (lifting / lift) when the two are at
    least SAME close in meaning.
Chosen by balanced accuracy (the mean of the share right on each side), with no cost given to either kind of error.
The limits for use are then set on all the data; the cross-validated figures are what to expect on new data.

Run: PORTLENS_EMBED=1 python scripts/calibrate_gate.py
"""
import json
import random
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.graph import repository as repo  # noqa: E402
from core.perception import embed  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data/synthetic/eval"


def balanced(pred, truth):
    pos, neg = [p for p, t in zip(pred, truth) if t], [p for p, t in zip(pred, truth) if not t]
    return (np.mean(pos) + np.mean([not p for p in neg])) / 2


def folds(n, k=5, seed=7):
    idx = list(range(n))
    random.Random(seed).shuffle(idx)
    return [idx[i::k] for i in range(k)]


def spread(scores, part, width):
    """How many different parts the causes within width of the closest one are on."""
    top = max(scores.values())
    return len({part.get(c) for c, v in scores.items() if v >= top - width})


def search_rows(db):
    """-> [(closest score, {cause: score}, {cause: part}, should ask)] for every report."""
    seed = json.loads((ROOT / "data/synthetic/seed.json").read_text(encoding="utf-8"))
    titles = {(f["model"], c["name"]): c["title"] for f in seed["faults"] for c in f["causes"]}
    cal = json.loads((EVAL / "gate-calibration.json").read_text(encoding="utf-8"))
    rows = []
    for half, model in enumerate(("PL-STS40", "PL-RTG16")):
        m = repo.model_matrix(db, model)
        script = json.loads((EVAL / f"technician-{model}.json").read_text(encoding="utf-8"))["causes"]
        said = [(v["said"], titles.get((model, k))) for k, v in script.items() if (model, k) in titles]
        said += [(t, None) for t in cal["unrelated"][half::2] + cal["not_in_manual"][model]]  # each sentence once
        part = {c: m[c]["component"] for c in m}
        for text, true in said:
            r = embed.search(db, text, model)
            found = true is not None and any(m[c]["title"] == true for c in r["causes"][:6])
            rows.append((max(r["scores"].values()), r["scores"], part, not found))
        for text, meant in cal["slang"][model]:   # a nickname: wrong when the closest cause is on another part
            r = embed.search(db, text, model)
            top = max(r["scores"], key=r["scores"].get)
            rows.append((r["scores"][top], r["scores"], part, part.get(top) != meant))
    return rows


def gate(rows, mn, width):
    return [top < mn or spread(sc, part, width) > 1 for top, sc, part, _ in rows]


def fit_gate(rows):
    grid = [(mn, w) for mn in np.arange(0.30, 0.96, 0.01) for w in np.arange(0.0, 0.061, 0.002)]
    return max(grid, key=lambda p: (balanced(gate(rows, *p), [a for *_, a in rows]), -p[0], -p[1]))


def word_rows():
    pairs = json.loads((EVAL / "gate-calibration.json").read_text(encoding="utf-8"))["word_pairs"]
    flat = [(a, b, True) for a, b in pairs["same"]] + [(a, b, False) for a, b in pairs["different"]]
    words = sorted({w for a, b, _ in flat for w in (a, b)})
    vec = {w: np.asarray(v) / np.linalg.norm(v) for w, v in zip(words, embed.vectors(words))}
    return [(float(vec[a] @ vec[b]), same) for a, b, same in flat]


def fit_word(rows):
    return max(np.arange(0.50, 0.99, 0.01), key=lambda t: (balanced([s >= t for s, _ in rows], [x for _, x in rows]), t))


def cross(rows, fit, judge, truth):
    out = []
    for held in folds(len(rows)):
        train = [r for i, r in enumerate(rows) if i not in held]
        test = [rows[i] for i in held]
        p = fit(train)
        out.append(balanced(judge(test, p), truth(test)))
    return float(np.mean(out)), float(np.std(out))


def main():
    tmp = tempfile.TemporaryDirectory()
    db = repo.GraphDB(Path(tmp.name) / "calibrate.rl")
    repo.ensure_schema(db)
    repo.load_seed(db, json.loads((ROOT / "data/synthetic/seed.json").read_text(encoding="utf-8")))
    embed.ensure(db)
    rows = search_rows(db)
    truth = lambda rs: [a for *_, a in rs]                                          # noqa: E731
    mean, sd = cross(rows, fit_gate, lambda rs, p: gate(rs, *p), truth)
    mn, gap = fit_gate(rows)
    asked = gate(rows, mn, gap)
    good = [a for a, (*_, should) in zip(asked, rows) if not should]
    bad = [a for a, (*_, should) in zip(asked, rows) if should]
    print(f"search gate: {len(rows)} reports ({len(bad)} should be asked about); MIN {mn:.2f}, SPREAD {gap:.3f} "
          f"(on all); held-out balanced accuracy {mean:.0%} +/- {sd:.0%}; on all: asks about {np.mean(bad):.0%} of the "
          f"ones it should, and about {np.mean(good):.0%} of the ones it need not")
    words = word_rows()
    mean, sd = cross(words, fit_word, lambda rs, t: [s >= t for s, _ in rs], lambda rs: [x for _, x in rs])
    print(f"same word: {len(words)} pairs; SAME {fit_word(words):.2f} (on all); held-out balanced accuracy "
          f"{mean:.0%} +/- {sd:.0%}")
    db.close()


if __name__ == "__main__":
    main()
