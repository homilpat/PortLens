"""Speak the manual's procedure in plain words (spec §15). The model rephrases; it cannot add or drop anything.

Harness: every safety item (S1..) and step (P1..) is numbered; the model returns sentences tagged with the items
they cover; the answer is accepted only if every item is covered, nothing else is cited, and all safety items come
before the first step. Otherwise one retry, then a fixed sentence built from the manual text.
"""
import json
import re

from core.perception import vlm

MAX_SENTENCE = 220

PROMPT = """Explain to a port crane technician, in plain friendly words, how to carry out this procedure from the
equipment manual. Speak directly to them ("First, ..."). Keep the order: all safety items first, then the steps.
Do not add tools, parts, values, steps or warnings that are not listed. Do not leave anything out.

Likely problem: {problem}
Procedure: {title}
{items}

Return only JSON: {{"sentences": [{{"covers": ["S1"], "text": "..."}}]}}"""


def items(proc):
    return [(f"S{i}", t) for i, t in enumerate(proc.get("preconditions") or [], 1)] + \
           [(f"P{i}", t) for i, t in enumerate(proc.get("steps") or [], 1)]


def _lower(t):
    return t[:1].lower() + t[1:] if t[1:2].islower() or len(t) < 2 else t


def fallback(problem, proc):
    """Plain sentence made only from the manual text (used when no model or the model's answer is rejected)."""
    safe = [_lower(t) for t in proc.get("preconditions") or []]
    steps = [_lower(t) for t in proc.get("steps") or []]
    out = f"This looks like {problem}. The manual says: {proc['title'].rstrip('.')}."
    if safe:
        out += " Before you start, check: " + ", ".join(safe) + "."
    if steps:
        out += " Then " + ", then ".join(steps) + "."
    return out + " When you are done, record what you did and whether the fault is gone."


def parse(answer, ids):
    answer = answer.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        raw = json.loads(answer)
    except json.JSONDecodeError:
        return None
    rows = raw.get("sentences") if isinstance(raw, dict) else None
    if not isinstance(rows, list) or not rows:
        return None
    covered, texts, step_seen = [], [], False
    for r in rows:
        if not isinstance(r, dict) or not isinstance(r.get("covers"), list) or not isinstance(r.get("text"), str):
            return None
        if any(c not in ids for c in r["covers"]):
            return None
        if any(c.startswith("S") for c in r["covers"]) and step_seen and any(c.startswith("S") and c not in covered
                                                                              for c in r["covers"]):
            return None  # a safety item first mentioned after a step
        step_seen |= any(c.startswith("P") for c in r["covers"])
        covered += r["covers"]
        text = re.sub(r"[{}\[\]<>`]", "", " ".join(r["text"].split()))
        if not text or len(text) > MAX_SENTENCE:
            return None
        texts.append(text)
    if set(covered) != set(ids):
        return None
    return " ".join(texts)


def speak(problem, proc, ask=None):
    """-> {"text": str, "by": "model" | "manual"}."""
    numbered = items(proc)
    ask = ask or (vlm.enabled() and (lambda p: vlm.ask_text(p, max_tokens=500)))
    if ask and numbered:
        p = PROMPT.format(problem=problem, title=proc["title"], items="\n".join(f"{i} {t}" for i, t in numbered))
        for _ in range(2):
            try:
                text = parse(ask(p), {i for i, _ in numbered})
            except Exception:
                text = None
            if text:
                return {"text": text + " When you are done, record what you did and whether the fault is gone.",
                        "by": "model"}
    return {"text": fallback(problem, proc), "by": "manual"}
