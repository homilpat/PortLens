"""One diagnosis step: graph queries (Relate) feed the deterministic engine."""
from core.diagnosis import engine
from core.graph import repository as repo


def diagnose(db, fault_key, observations, *, acquired=(), requests_made=0, identity_confirmed=True, priors=None,
             unresolved_conflict=False, conflict_already_requested=False, tried=()):
    """tried: causes repaired without effect on this incident; they are ruled out."""
    matrix = repo.fault_matrix(db, fault_key)
    if not matrix:
        # nothing documented for this code ("Other"): hand over to the person; they record what they find
        return {"action": "ESCALATED", "scored": {}, "ranked": [], "active": [], "matrix": {}}
    normal = repo.observation_keys(db)
    scored = engine.score_causes(matrix, observations, normal, priors)
    for c in tried:
        if c in scored:
            scored[c]["state"] = "ELIMINATED"
    h = engine.active_set(scored)
    keys = {c["key"] for m in matrix.values() for c in m["conditions"]}
    evidence = repo.evidence_for_keys(db, keys)
    pairs = repo.discriminating_pairs(db, h, acquired)
    ranked = engine.score_evidence(evidence, pairs, h, set(acquired))
    decision = engine.decide(identity_confirmed=identity_confirmed, scored=scored, ranked_evidence=ranked,
                             requests_made=requests_made, unresolved_conflict=unresolved_conflict,
                             conflict_already_requested=conflict_already_requested)
    return {**decision, "scored": scored, "ranked": ranked, "active": h, "matrix": matrix}
