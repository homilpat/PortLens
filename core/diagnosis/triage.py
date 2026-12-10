"""Symptom-first triage (no fault code), spec §15. Narrow down first, then guide.

1. Candidates: every documented cause of the equipment's model, with part and typical signs.
2. Clear symptoms (readings) are scored by the deterministic engine; vague words go to the model, which picks
   causes from the manual list. Readings beat guesses: a pick that confirmed readings rule out is dropped.
3. Until one cause stands out with a reading a person has checked, ask ONE question (the check that best separates
   the remaining causes) and show no repair.
4. When one cause stands out, speak the manual's procedure for it in plain words. The person decides and records.
Advisory only: nothing is stored.
"""
import os

from core.diagnosis import engine
from core.graph import repository as repo
from core.perception import guide, reasoner

MAX_SHOWN = 3
# Safety net only (site setting, tune per manual). The real stop is a repeated question: the model has nothing
# new to ask, so PortLens moves on to checkable readings.
MAX_FOLLOW_UPS = int(os.environ.get("PORTLENS_MAX_FOLLOW_UPS", "5"))


def _question(db, evidence_id, evidence, matrix, active, observations):
    """The reading to ask for: one the chosen check provides that a remaining cause depends on."""
    wanted = {c["key"] for cid in active for c in matrix[cid]["conditions"]}
    reg = {r["k"]["key"]: r["k"] for r in db.query("MATCH (k:ObservationKey) RETURN properties(k) AS k")}
    for key in evidence[evidence_id]["provides"]:
        if key in wanted and observations.get(key, {}).get("status") not in engine.CONFIRMED:
            m = reg[key]
            return {"key": key, "label": m["label"], "unit": m.get("unit"), "values": m.get("values"),
                    "check": evidence[evidence_id]["name"]}
    return None


def triage(db, model_id, observations, text="", ask=None, guide_ask=None, history=()):
    """history: [{"q": question the model asked, "a": the technician's answer in their words}] (client keeps it)."""
    matrix = repo.model_matrix(db, model_id)
    if not matrix:
        return {"stage": "unknown", "suggestions": [], "model": "unavailable", "ruled_out": []}
    scored = engine.score_causes(matrix, observations, repo.observation_keys(db))
    keys = {c["key"] for m in matrix.values() for c in m["conditions"]}
    evidence = repo.evidence_for_keys(db, keys)
    done = {e for e, v in evidence.items()
            if all(observations.get(k, {}).get("status") in engine.CONFIRMED for k in v["provides"])}

    order = sorted(matrix)  # stable numbering for the model
    checks = [e for e in sorted(evidence) if evidence[e]["allowed"] and e not in done]
    words = " ".join([text or ""] + [f"{h['q']} {h['a']}" for h in history]).strip()
    inferred = reasoner.infer(text or "(see the answers below)", [matrix[c] for c in order],
                              [evidence[e]["name"] for e in checks], ask, history) \
        if words else {"status": "skipped", "causes": [], "checks": [], "ask": ""}

    def item(cid, source, why=None):
        m = matrix[cid]
        return {"cause_id": cid, "title": m["title"], "component": m["component"], "fault_code": m["fault_code"],
                "fault": m["fault"], "source": source, "why": why, "support": scored[cid]["support"],
                "conditions": m["conditions"]}

    # a cause counts as pointed to only by its own abnormal sign; normal readings merely fit (without a fault code
    # the manual's list is not exhaustive, so "everything else looks normal" must not crown a cause)
    signed = {cid for cid, m in matrix.items()
              if any(c["cell"] == "ABNORMAL" and c["cond"] in scored[cid]["support"] for c in m["conditions"])}
    shown = [item(c, "readings") for c in sorted(scored, key=lambda c: (-scored[c]["score"], c))
             if scored[c]["state"] == "ACTIVE" and c in signed]
    def refuted(cid):
        """A checked reading says this cause's own sign is absent (e.g. fan failure, but the fan is running)."""
        own = [c for c in matrix[cid]["conditions"] if c["cell"] == "ABNORMAL"]
        checked = [c for c in own if observations.get(c["key"], {}).get("status") in engine.CONFIRMED]
        against = [c for c in checked if c["cond"] in scored[cid]["contradict"]]
        return bool(checked) and (len(against) == len(checked) or any(c.get("strength") == "strong" for c in against))

    def checked_sign(cid):
        """A reading a person checked shows this cause's own sign (a photo reading alone is not enough to act on)."""
        return any(c["cell"] == "ABNORMAL" and c["cond"] in scored[cid]["support"]
                   and observations.get(c["key"], {}).get("status") in engine.CONFIRMED for c in matrix[cid]["conditions"])

    ruled_out = []
    for pick in inferred["causes"]:
        cid = order[pick["index"]]
        if scored[cid]["state"] == "ELIMINATED" or refuted(cid):
            ruled_out.append(matrix[cid]["title"])
        elif cid not in {s["cause_id"] for s in shown}:
            shown.append(item(cid, "description", pick["why"]))
        else:
            next(s for s in shown if s["cause_id"] == cid)["why"] = pick["why"]
    shown = shown[:MAX_SHOWN]
    base = {"suggestions": shown, "model": inferred["status"], "ruled_out": ruled_out}

    # the remaining field: what readings support, else what the model picked, else every live cause
    field = [s["cause_id"] for s in shown] or [c for c in scored if scored[c]["state"] != "ELIMINATED"]
    sub = {c: scored[c] for c in field}
    ranked = engine.score_evidence(evidence, repo.discriminating_pairs(db, field, ()), field, done)
    decision = engine.decide(identity_confirmed=True, scored=sub, ranked_evidence=ranked, requests_made=0)

    def guidance(top):
        procs = db.query("MATCH (:Cause {id: $c})-[:HAS_PROCEDURE]->(p:Procedure) WHERE p.approval_status = "
                         "'approved' AND p.valid_to IS NULL RETURN p {.title, .steps, .preconditions} AS p "
                         "ORDER BY p.id DESC LIMIT 1", {"c": top["cause_id"]})
        return guide.speak(top["title"].lower(), procs[0]["p"], guide_ask) if procs else None

    if decision["action"] == "RECOMMENDED" and shown and shown[0]["cause_id"] == decision["cause"] \
            and decision["cause"] in signed and checked_sign(decision["cause"]):
        return {**base, "stage": "ready", "cause": shown[0], "guidance": guidance(shown[0])}

    picks = [x["cause_id"] for x in shown if x["source"] == "description"]
    from_words = bool(shown) and all(x["source"] == "description" for x in shown)
    # after follow-up answers the model settled on one cause: first ask for the reading that would confirm it.
    # Only a cause with no reading left to check is guided from words alone, and marked as such.
    if from_words and history and len(picks) == 1:
        top = shown[0]
        for c in matrix[top["cause_id"]]["conditions"]:
            ev = next((e for e in checks if c["cell"] == "ABNORMAL" and c["key"] in evidence[e]["provides"]), None)
            q = _question(db, ev, evidence, matrix, [top["cause_id"]], observations) if ev else None
            if q:
                return {**base, "stage": "narrowing", "question": q}
        return {**base, "stage": "likely", "cause": top, "guidance": guidance(top)}
    # causes raised from words are narrowed by the model's own follow-up question about their typical signs
    asked = {" ".join(h["q"].lower().split()) for h in history}
    if from_words and inferred.get("ask") and len(history) < MAX_FOLLOW_UPS             and " ".join(inferred["ask"].lower().split()) not in asked:
        return {**base, "stage": "narrowing", "question": {"model": True, "text": inferred["ask"]}}

    # still narrowing: ask one question. Confirming an automatically read value counts as a question too.
    question = None
    if decision["action"] == "REQUEST_CONFIRMATION":
        cid = decision["cause"]
        key = next((c["key"] for c in matrix[cid]["conditions"] if c["cond"] in scored[cid]["support"]), None)
        ev = next((e for e, v in evidence.items() if key in v["provides"]), None) if key else None
        question = _question(db, ev, evidence, matrix, [decision["cause"]], observations) if ev else None
    if not question:
        preferred = [checks[i] for i in inferred["checks"]] + [e for e, s in ranked if s > 0]
        for ev in preferred:
            question = _question(db, ev, evidence, matrix, field, observations)
            if question:
                break
    if not question and shown:  # one candidate left but unconfirmed: ask for the reading that would confirm it
        for c in matrix[shown[0]["cause_id"]]["conditions"]:
            ev = next((e for e in checks if c["cell"] == "ABNORMAL" and c["key"] in evidence[e]["provides"]), None)
            question = _question(db, ev, evidence, matrix, [shown[0]["cause_id"]], observations) if ev else None
            if question:
                break
    # nothing left to ask and no cause shows its own sign: the symptom is not in the manual
    return {**base, "stage": "narrowing" if question else "unknown", "question": question}
