"""The manual's procedure, shown to the technician (spec §15).

Safety items and steps are approved text: they are shown word for word, in the manual's order, and never rewritten
by a model. A checker that compares a model's rewrite with the manual cannot prove a safety instruction kept its
meaning (a rewrite tagged with the right item numbers can still say the opposite), so there is no rewrite.
"""


def _lower(t):
    return t[:1].lower() + t[1:] if t[1:2].islower() or len(t) < 2 else t


def speak(problem, proc, ask=None):
    """-> {"text": str, "by": "manual"}. ask is kept for callers and not used: approved text is not rewritten."""
    safe = [_lower(t) for t in proc.get("preconditions") or []]
    steps = [_lower(t) for t in proc.get("steps") or []]
    out = f"This looks like {problem}. The manual says: {proc['title'].rstrip('.')}."
    if safe:
        out += " Before you start, check: " + ", ".join(safe) + "."
    if steps:
        out += " Then " + ", then ".join(steps) + "."
    return {"text": out + " When you are done, record what you did and whether the fault is gone.", "by": "manual"}
