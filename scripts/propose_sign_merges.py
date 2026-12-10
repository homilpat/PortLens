"""Propose which sign statements of a manual say the same thing, for a person to confirm.

For every statement the embedding picks the TOP nearest other statements (cosine, no cut-off value); the model
reads them and says which, if any, describe the same observation. Nothing is merged here: the confirmed groups
go into the seed ("sign_same": wording -> the wording that stands for the group) and the graph loader applies
them. The same two steps (nearest few, then the model judges) are how a technician's own words are matched.

    python scripts/propose_sign_merges.py > storage/sign-merge-proposals.json

Needs PORTLENS_VLM_URL.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.graph import repository as repo  # noqa: E402
from core.perception import embed, vlm  # noqa: E402

TOP = 5
ASK = ("A statement from a crane fault manual, describing something a technician can notice:\n  {s}\n"
       "Other statements from the same manual:\n{others}\n"
       "Which of the numbered statements describe exactly the same observation as the first one: the same thing "
       "noticed, on the same part, in the same situation, only worded differently? A statement about another "
       "part, another moment or another cause of the same kind is NOT the same.\n"
       "Answer with the numbers separated by commas, or the word none.")


def main():
    seed = json.loads((ROOT / "data/synthetic/seed.json").read_text(encoding="utf-8"))
    out = {}
    for model in sorted({f["model"] for f in seed["faults"]}):
        texts = sorted({t for f in seed["faults"] if f["model"] == model for c in f["causes"]
                        for t in repo.split_signs(c.get("signs", ""))})
        vs = embed.vectors(texts)

        def judge(i):
            near = sorted((j for j in range(len(texts)) if j != i),
                          key=lambda j: -sum(x * y for x, y in zip(vs[i], vs[j])))[:TOP]
            reply = vlm.ask_text(ASK.format(s=texts[i], others="\n".join(
                f"{n}. {texts[j]}" for n, j in enumerate(near, 1))), max_tokens=12)
            return [(i, near[int(n) - 1]) for n in re.findall(r"\d+", reply) if 1 <= int(n) <= len(near)]
        with ThreadPoolExecutor(4) as pool:
            said = {p for pairs in pool.map(judge, range(len(texts))) for p in pairs}
        # shortcut: a pair counts only when the model says it from both sides; fewer merges, fewer wrong ones
        out[model] = sorted([texts[i], texts[j]] for i, j in said if i < j and (j, i) in said)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
