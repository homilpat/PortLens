"""Deterministic diagnosis arithmetic (spec §3–§5). Pure functions: no DB, no model.

observations: {key: {"value": ..., "status": "EXTRACTED" | "CONFIRMED" | "CORRECTED" | "REJECTED" | "UNREADABLE" | "CONFLICT"}}
"""
WEIGHT = {"strong": 2, "weak": 1}
DELTA_KEEP = 2.0
DELTA_STOP = 2.0
PRIOR_CAP = 1.0
LAMBDA = 0.2
MAX_REQUESTS = 3
USABLE = {"EXTRACTED", "CONFIRMED", "CORRECTED"}
CONFIRMED = {"CONFIRMED", "CORRECTED"}

# §4.2 invariants: past experience alone can neither drop a candidate nor end a diagnosis
assert PRIOR_CAP < DELTA_KEEP and PRIOR_CAP < DELTA_STOP


def _near(v, threshold, margin):
    return margin is not None and abs(v - threshold) <= margin


def eval_predicate(op, expected, margin, obs):
    """-> True | False | None (unknown)."""
    if obs is None or obs.get("status") not in USABLE or obs.get("value") is None:
        return None
    v = obs["value"]
    if op in ("eq", "ne", "in"):
        hit = v in expected if op == "in" else v == expected
        return hit if op != "ne" else not hit
    if not isinstance(v, (int, float)):
        return None
    if op == "between":
        lo, hi = expected
        if _near(v, lo, margin) or _near(v, hi, margin):
            return None
        return lo <= v <= hi
    if _near(v, expected, margin):
        return None
    return {"gt": v > expected, "gte": v >= expected, "lt": v < expected, "lte": v <= expected}[op]


def eval_condition(cond, obs, normal):
    """support / contradict / unknown for one signature-matrix cell."""
    if cond["cell"] == "NORMAL":
        n = normal.get(cond["key"]) or {}
        if not n.get("op"):
            return "unknown"
        result = eval_predicate(n["op"], n["value"], n.get("margin"), obs)
    else:
        result = eval_predicate(cond["op"], cond["value"], cond.get("margin"), obs)
    return "unknown" if result is None else ("support" if result else "contradict")


def score_causes(matrix, observations, normal, priors=None):
    """Spec §4. Returns {cause: {"score", "state", "support", "contradict", "confirmed_support"}}."""
    priors = priors or {}
    out = {}
    for cause, c in matrix.items():
        score = c["base"] + max(-PRIOR_CAP, min(PRIOR_CAP, priors.get(cause, 0.0)))
        support, contradict, eliminated, confirmed_support = [], [], False, False
        for cond in c["conditions"]:
            obs = observations.get(cond["key"])
            m = eval_condition(cond, obs, normal)
            w = 1 if cond["cell"] == "NORMAL" else WEIGHT[cond["strength"]]
            if m == "support":
                score += w
                support.append(cond["cond"])
                confirmed_support |= obs["status"] in CONFIRMED
            elif m == "contradict":
                score -= w
                contradict.append(cond["cond"])
                if cond.get("exclusive") and obs["status"] in CONFIRMED:
                    eliminated = True
        out[cause] = {"score": round(score, 6), "support": support, "contradict": contradict,
                      "confirmed_support": confirmed_support, "state": "ELIMINATED" if eliminated else None}
    alive = [v["score"] for v in out.values() if v["state"] is None]
    top = max(alive) if alive else 0.0
    for v in out.values():
        if v["state"] is None:
            v["state"] = "ACTIVE" if v["score"] >= top - DELTA_KEEP else "DEPRIORITIZED"
    return out


def active_set(scored):
    return sorted(c for c, v in scored.items() if v["state"] == "ACTIVE")


def score_evidence(evidence, pairs, candidates, acquired):
    """Spec §5.1: D(e)·R(e) − λ·C(e) over allowed, unacquired evidence. Ties: lower cost, then id."""
    h = len(candidates)
    total = max(1, h * (h - 1) // 2)
    scores = {}
    for eid, e in evidence.items():
        if not e["allowed"] or eid in acquired:
            continue
        d = len(pairs.get(eid, ())) / total
        scores[eid] = round(d * e["r"] - LAMBDA * e["cost"], 6)
    return sorted(scores.items(), key=lambda kv: (-kv[1], evidence[kv[0]]["cost"], kv[0]))


def decide(*, identity_confirmed, scored, ranked_evidence, requests_made, unresolved_conflict=False,
           conflict_already_requested=False):
    """Spec §5.3 stop rule, checked top to bottom."""
    if not identity_confirmed:
        return {"action": "REQUEST_IDENTITY"}
    if unresolved_conflict:
        return {"action": "ESCALATED"} if conflict_already_requested else {"action": "REQUEST_RECONFIRM"}
    alive = sorted(((v["score"], c) for c, v in scored.items() if v["state"] == "ACTIVE"), reverse=True)
    if alive:
        top_score, top = alive[0]
        gap_ok = len(alive) == 1 or top_score - alive[1][0] >= DELTA_STOP
        if gap_ok:
            if scored[top]["confirmed_support"]:
                return {"action": "RECOMMENDED", "cause": top}
            if requests_made < MAX_REQUESTS:
                return {"action": "REQUEST_CONFIRMATION", "cause": top}
    useful = [(e, s) for e, s in ranked_evidence if s > 0]
    if not useful or requests_made >= MAX_REQUESTS:
        return {"action": "ESCALATED"}
    return {"action": "REQUEST_EVIDENCE", "evidence": useful[0][0], "score": useful[0][1]}
