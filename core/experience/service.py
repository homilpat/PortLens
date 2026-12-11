"""Experience knowledge: promotion gate, novelty check, conditional reuse, recurrence, revocation (spec §6).

Learns only what was verified. Uses it only where it fits. Unlearns what proves wrong.
"""
import json

from core.audit import chain
from core.common import DomainError, new_id, now_iso, parse_iso, require_role
from core.diagnosis import engine
from core.experience import novelty
from core.graph import repository as repo
from core.incident import observations as obsmod
from core.perception import embed

ACTIVE = "VERIFIED_ACTIVE"
SHOWN_STATUSES = [ACTIVE, "QUARANTINED", "REVOKED", "PENDING_REVIEW"]
PRIOR_PER_INCIDENT = 0.5
RECURRENCE_WINDOW_DAYS = 30
QUARANTINE_AFTER_RECURRENCES = 2


# --- applicability (§6.1, §6.2) ----------------------------------------------

def _confirmed_only(observations):
    return {k: v for k, v in observations.items() if v["status"] in engine.CONFIRMED}


def build_applicability(db, incident, cause_id):
    """Conditions = the signature-matrix predicates that supported the confirmed cause, plus fault timing."""
    before, _ = obsmod.current(db, incident["id"])
    confirmed = _confirmed_only(before)
    normal = repo.observation_keys(db)
    conditions = []
    matrix = repo.fault_matrix(db, incident["fault_key"])
    for cond in (matrix.get(cause_id) or {}).get("conditions", []):
        if engine.eval_condition(cond, confirmed.get(cond["key"]), normal) != "support":
            continue
        src = normal[cond["key"]] if cond["cell"] == "NORMAL" else cond
        conditions.append({"key": cond["key"], "op": src["op"], "value": src["value"], "margin": src.get("margin")})
    timing = confirmed.get("fault_timing")
    if timing and not any(c["key"] == "fault_timing" for c in conditions):
        conditions.append({"key": "fault_timing", "op": "eq", "value": timing["value"], "margin": None})
    model = repo.get(db, "EquipmentModel", f"model:{incident['model_id']}")
    return {"model_id": incident["model_id"], "fault_key": incident["fault_key"],
            "firmware_scope": model.get("firmware_scope") or [],
            "conditions": sorted(conditions, key=lambda c: c["key"])}


def verdict(exp, fault_key, observations):
    """-> (verdict, reason, key). Reasons are codes; the presenter turns them into sentences."""
    if exp["status"] != ACTIVE:
        return "EXCLUDED", exp["status"].lower(), None
    if exp["fault_key"] != fault_key:
        return "NOT_APPLICABLE", "other_model", None
    confirmed = _confirmed_only(observations)
    unknown_key = None
    for c in json.loads(exp["applicability"])["conditions"]:
        r = engine.eval_predicate(c["op"], c["value"], c.get("margin"), confirmed.get(c["key"]))
        if r is False:
            return "NOT_APPLICABLE", "condition_mismatch", c["key"]
        if r is None and unknown_key is None:
            unknown_key = c["key"]
    if unknown_key:
        return "REFERENCE_ONLY", "condition_unknown", unknown_key
    if exp.get("conflict"):
        return "REFERENCE_ONLY", "conflicting_outcomes", None
    return "APPLICABLE", None, None


def frequency(db):
    """How often each fault happened, and which repairs verifiably fixed it. Only verified successes count as fixes."""
    seen = {r["fk"]: r["n"] for r in db.query(
        "MATCH (f:FaultCode) WHERE f.archived_incidents > 0 RETURN f.key AS fk, f.archived_incidents AS n")}
    for r in db.query("MATCH (i:Incident) WHERE i.status <> 'CANCELLED' RETURN i.fault_key AS fk, count(i) AS n"):
        seen[r["fk"]] = seen.get(r["fk"], 0) + r["n"]
    fixes = db.query("MATCH (x:Experience {status: 'VERIFIED_ACTIVE', outcome_type: 'success'}) "
                     "RETURN x.fault_key AS fk, x.cause_id AS cause, x.action_label AS action, "
                     "sum(x.support_count) AS n ORDER BY n DESC, action")
    out = {fk: {"occurrences": n, "fixes": []} for fk, n in seen.items()}
    for f in fixes:
        out.setdefault(f["fk"], {"occurrences": 0, "fixes": []})["fixes"].append(
            {"cause": f["cause"], "action": f["action"], "count": f["n"]})
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["occurrences"]))


def applicable_for(db, fault_key, observations):
    """Experiences for this fault code on any model, each with a verdict, and the bounded priors (§6.3)."""
    code = fault_key.split(":")[1]
    rows = db.query("MATCH (x:Experience) WHERE x.fault_code = $code AND x.status IN $st RETURN properties(x) AS x "
                    "ORDER BY x.created_at", {"code": code, "st": SHOWN_STATUSES})
    priors, cases = {}, []
    for r in rows:
        x = r["x"]
        v, reason, key = verdict(x, fault_key, observations)
        cases.append({"experience": x, "verdict": v, "reason": reason, "key": key})
        if v == "APPLICABLE" and x["root_cause_confirmed"] and x["outcome_type"] == "success" and x.get("cause_id"):
            weight = 0.5 if x.get("recurrence_count", 0) >= 1 else 1.0
            priors[x["cause_id"]] = priors.get(x["cause_id"], 0.0) + PRIOR_PER_INCIDENT * x["support_count"] * weight
    return {"priors": priors, "cases": cases}


# --- recurrence (§6.5) --------------------------------------------------------

def find_recurrence(conn, asset_id, fault_key, now):
    rows = conn.execute("MATCH (i:Incident {asset_id: $a, fault_key: $fk}) WHERE i.outcome_verified_at IS NOT NULL "
                        "RETURN i.id AS id, i.outcome_verified_at AS t ORDER BY t DESC LIMIT 1",
                        {"a": asset_id, "fk": fault_key}).fetchall()
    if rows and (now - parse_iso(rows[0]["t"])).days <= RECURRENCE_WINDOW_DAYS:
        return rows[0]["id"]
    return None


def on_recurrence(conn, prev_incident_id, actor, ts):
    rows = conn.execute("MATCH (x:Experience)-[:DERIVED_FROM]->(:Incident {id: $id}) "
                        "RETURN x.id AS id, x.status AS status, x.recurrence_count AS n", {"id": prev_incident_id}).fetchall()
    for r in rows:
        n = (r["n"] or 0) + 1
        status = "QUARANTINED" if n >= QUARANTINE_AFTER_RECURRENCES and r["status"] == ACTIVE else r["status"]
        repo.update(conn, "Experience", r["id"], recurrence_count=n, status=status)
        chain.append(conn, "experience_recurrence", actor, ts, {"count": n, "status": status},
                     [("experience", r["id"])])


# --- promotion gate (§6.4) and novelty check (§6.6) ---------------------------

def _one(conn, q, p):
    rows = conn.execute(q, p).fetchall()
    return rows[0] if rows else None


def promote(db, actor, incident_id, *, same_as_cause=None, same_as_procedure=None, now=None):
    require_role(actor, "manager")
    ts = now_iso(now)
    inc = repo.get(db, "Incident", incident_id)
    if not inc:
        raise DomainError("not_found", "This incident does not exist.")

    def tx(conn):
        # checked inside the transaction: a double click must not count one incident twice
        existing = conn.execute("MATCH (x:Experience)-[:DERIVED_FROM]->(:Incident {id: $id}) RETURN x.id AS id",
                                {"id": incident_id}).fetchall()
        if existing:  # idempotent: promoting twice changes nothing
            return {"experience_id": existing[0]["id"], "created": False}
        if repo.get(conn, "Incident", incident_id)["status"] != "OUTCOME_VERIFIED":
            raise DomainError("conflict", "Only incidents with a verified repair result can be turned into knowledge.")
        act = _one(conn, "MATCH (:Incident {id: $id})-[:HAS_ACTION]->(a:ExecutedAction) RETURN properties(a) AS a "
                   "ORDER BY a.timestamp DESC LIMIT 1", {"id": incident_id})["a"]
        out = _one(conn, "MATCH (:ExecutedAction {id: $id})-[:HAS_OUTCOME]->(o:Outcome) RETURN properties(o) AS o",
                   {"id": act["id"]})["o"]
        # gate (f): two-person rule
        if act["actor"] == actor["username"]:
            raise DomainError("forbidden", "The person who carried out the repair cannot approve it as reusable "
                                           "knowledge. Ask another records manager.")
        # gate 3: an explicit, usable result
        if out["result"] == "inconclusive":
            raise DomainError("invalid", "Inconclusive results stay in the incident history but are not turned "
                                         "into reusable knowledge.")
        # gate 2: before and after evidence on the same incident, in time order
        before, conflict = obsmod.current(conn, incident_id, "before")
        if conflict or not any(o["status"] in engine.CONFIRMED for o in before.values()):
            raise DomainError("invalid", "A reading taken before the repair still needs checking. Confirm it, or settle "
                                         "the readings that disagree, before this becomes reusable knowledge.")
        after, _ = obsmod.current(conn, incident_id, "after")
        after_rows = conn.execute("MATCH (:Outcome {id: $id})-[:AFTER]->(o:Observation) RETURN o.created_at AS t",
                                  {"id": out["id"]}).fetchall()
        # strict "<": the clock ticks in ~ms steps, so an outcome saved right after the action can share its time
        if not before or not after or any(r["t"] < act["timestamp"] for r in after_rows):
            raise DomainError("invalid", "Record at least one observation before and one after the repair, "
                                         "taken after the repair was done.")

        flags = []
        fault = _one(conn, "MATCH (f:FaultCode {key: $fk}) RETURN properties(f) AS f", {"fk": inc["fault_key"]})["f"]
        q = lambda s, p: conn.execute(s, p).fetchall()  # noqa: E731
        # §6.6: free text is matched to an existing item only when the records manager confirmed it
        cause_id = out.get("confirmed_cause_id")
        if not cause_id and out.get("reported_cause_text"):
            if same_as_cause:
                if same_as_cause not in {c["id"] for c in novelty.candidates(q, inc["fault_key"], "cause")}:
                    raise DomainError("invalid", "That cause is not one of the choices for this fault.")
                cause_id = same_as_cause
            else:
                cause_id = repo.create(conn, "Cause", f"cause:field:{new_id()}", title=out["reported_cause_text"],
                                       origin="field", approval_status="pending", model_scope=inc["model_id"])
                repo.link(conn, "Cause", cause_id, "REPORTED_FOR", "FaultCode", fault["id"])
        if cause_id and repo.get(conn, "Cause", cause_id).get("origin") == "field":
            flags.append("K1")  # not in the documentation
        action_key = act.get("procedure_id")
        if not action_key:
            if same_as_procedure:
                if same_as_procedure not in {c["id"] for c in novelty.candidates(q, inc["fault_key"], "action")}:
                    raise DomainError("invalid", "That repair is not one of the choices for this fault.")
                action_key = same_as_procedure
            else:
                action_key = repo.create(conn, "Procedure", f"proc:field:{new_id()}", title=act["action_text"],
                                         origin="field", approval_status="pending", steps=[], preconditions=[])
                repo.link(conn, "Procedure", action_key, "REPORTED_FOR", "FaultCode", fault["id"])
        if repo.get(conn, "Procedure", action_key).get("origin") == "field":
            flags.append("K2")  # free-text repair: kept as history, never recommended as a procedure
        action_label = repo.get(conn, "Procedure", action_key)["title"]
        applicability = json.dumps(build_applicability(db_proxy(conn), inc, cause_id), sort_keys=True,
                                   separators=(",", ":"))
        outcome_type = out["result"]

        # novelty: same experience -> accumulate support only
        same = _one(conn, "MATCH (x:Experience {fault_key: $fk, action_key: $ak, outcome_type: $ot, "
                    "applicability: $ap}) WHERE x.status IN ['VERIFIED_ACTIVE', 'PENDING_REVIEW'] "
                    "AND coalesce(x.cause_id, '') = $c RETURN properties(x) AS x",
                    {"fk": inc["fault_key"], "ak": action_key, "ot": outcome_type, "ap": applicability,
                     "c": cause_id or ""})
        after_effect = conn.execute("MATCH (:Incident {id: $i})-[r:SHOWED]->(:Symptom) WHERE r.phase = 'after' "
                                    "RETURN count(r) AS n", {"i": incident_id}).fetchall()[0]["n"]
        # a note written after the repair counts even when its wording could not be refined into a symptom
        unrefined = bool(inc.get("notes_after")) and not after_effect
        after_effect = after_effect or unrefined
        if same:
            x = same["x"]
            repo.update(conn, "Experience", x["id"], support_count=x["support_count"] + 1)
            # K6 on a repeat: an after-repair symptom this record has not shown before sends knowledge already in
            # use back to review. One the manager has already seen and approved does not.
            ids = lambda q, p: {r["id"] for r in conn.execute(q, p).fetchall()}  # noqa: E731
            new = ids("MATCH (:Incident {id: $i})-[r:SHOWED]->(s:Symptom) WHERE r.phase = 'after' RETURN s.id AS id",
                      {"i": incident_id}) -                 ids("MATCH (:Experience {id: $x})-[:DERIVED_FROM]->(:Incident)-[r:SHOWED]->(s:Symptom) "
                    "WHERE r.phase = 'after' RETURN s.id AS id", {"x": x["id"]})
            if new or unrefined:
                repo.update(conn, "Experience", x["id"], status="PENDING_REVIEW",
                            flags=sorted(set(x.get("flags") or []) | {"K6"}))
            repo.link(conn, "Experience", x["id"], "DERIVED_FROM", "Incident", incident_id)
            repo.link(conn, "Experience", x["id"], "VERIFIED_BY", "Outcome", out["id"])
            repo.update(conn, "Incident", incident_id, status="CLOSED", closed_at=ts)
            chain.append(conn, "experience_support_added", actor["username"], ts,
                         {"support_count": x["support_count"] + 1}, [("incident", incident_id), ("experience", x["id"])])
            return {"experience_id": x["id"], "created": False}

        # K3: the record contradicts the documented exclusion rule of its own cause
        if cause_id and out["root_cause_confirmed"]:
            normal = repo.observation_keys(db_proxy(conn))
            for cond in (repo.fault_matrix(db_proxy(conn), inc["fault_key"]).get(cause_id) or {}).get("conditions", []):
                o = before.get(cond["key"])
                if cond.get("exclusive") and o and o["status"] in engine.CONFIRMED and \
                        engine.eval_condition(cond, o, normal) == "contradict":
                    flags.append("K3")
                    break
        # K5: same situation and action, opposite outcome
        opposite = conn.execute("MATCH (x:Experience {fault_key: $fk, action_key: $ak, applicability: $ap, "
                                "status: 'VERIFIED_ACTIVE'}) WHERE x.outcome_type <> $ot AND coalesce(x.cause_id, '') = $c "
                                "RETURN x.id AS id", {"fk": inc["fault_key"], "ak": action_key, "ap": applicability,
                                                      "ot": outcome_type, "c": cause_id or ""}).fetchall()
        if opposite:
            flags.append("K5")

        # K6: something new was noticed after the repair, so "it worked" needs a person's eye before reuse
        if after_effect:
            flags.append("K6")

        status = "QUARANTINED" if "K3" in flags else "PENDING_REVIEW" if {"K1", "K5", "K6"} & set(flags) else ACTIVE
        xid = repo.create(conn, "Experience", new_id(), status=status, fault_key=inc["fault_key"],
                          fault_code=fault["code"], model_id=inc["model_id"], cause_id=cause_id, action_key=action_key,
                          action_label=action_label, outcome_type=outcome_type,
                          root_cause_confirmed=bool(out["root_cause_confirmed"]), applicability=applicability,
                          support_count=1, recurrence_count=0, conflict=bool(opposite), flags=flags, version=1,
                          created_at=ts, approved_by=actor["username"])
        repo.link(conn, "Experience", xid, "DERIVED_FROM", "Incident", incident_id)
        repo.link(conn, "Experience", xid, "VERIFIED_BY", "Outcome", out["id"])
        repo.link(conn, "Experience", xid, "APPLIES_TO", "EquipmentModel", f"model:{inc['model_id']}")
        repo.link(conn, "Experience", xid, "FOR_FAULT", "FaultCode", fault["id"])
        repo.link(conn, "Experience", xid, "USED_PROCEDURE", "Procedure", action_key)
        if cause_id and out["root_cause_confirmed"]:
            repo.link(conn, "Experience", xid, "CONFIRMED_CAUSE", "Cause", cause_id)
        for r in opposite:
            repo.update(conn, "Experience", r["id"], conflict=True)
            repo.link(conn, "Experience", xid, "CONFLICTS_WITH", "Experience", r["id"])
        repo.update(conn, "Incident", incident_id, status="CLOSED", closed_at=ts)
        chain.append(conn, "experience_promoted", actor["username"], ts, {"status": status, "flags": flags},
                     [("incident", incident_id), ("experience", xid)])
        return {"experience_id": xid, "created": True, "status": status, "flags": flags}

    out = db.write(tx)
    embed.invalidate(db)   # a field cause may have been added
    return out


def review(db, actor, experience_id, decision, now=None):
    """Reviewer resolves PENDING_REVIEW or QUARANTINED: 'activate' or 'reject'."""
    require_role(actor, "manager")
    x = repo.get(db, "Experience", experience_id)
    if not x:
        raise DomainError("not_found", "This knowledge record does not exist.")
    if x["status"] not in ("PENDING_REVIEW", "QUARANTINED"):
        raise DomainError("conflict", "Only records waiting for review can be approved or rejected.")
    status = ACTIVE if decision == "activate" else "REJECTED"
    ts = now_iso(now)

    def tx(conn):
        if repo.get(conn, "Experience", experience_id)["status"] not in ("PENDING_REVIEW", "QUARANTINED"):
            raise DomainError("conflict", "Someone else already handled this record.")
        repo.update(conn, "Experience", experience_id, status=status, conflict=False if status == ACTIVE else x["conflict"])
        chain.append(conn, "experience_reviewed", actor["username"], ts, {"status": status}, [("experience", experience_id)])
    db.write(tx)
    return status


def revoke(db, actor, experience_id, reason, now=None):
    """Never deletes: the record stays for replay, marked REVOKED and excluded from reuse."""
    require_role(actor, "manager")
    x = repo.get(db, "Experience", experience_id)
    if not x:
        raise DomainError("not_found", "This knowledge record does not exist.")
    if x["status"] == "REVOKED":
        return "REVOKED"
    ts = now_iso(now)

    def tx(conn):
        if repo.get(conn, "Experience", experience_id)["status"] == "REVOKED":
            return
        repo.update(conn, "Experience", experience_id, status="REVOKED", revoked_at=ts, revoke_reason=reason)
        chain.append(conn, "experience_revoked", actor["username"], ts, {"reason": reason}, [("experience", experience_id)])
    db.write(tx)
    return "REVOKED"


class db_proxy:
    """Lets read helpers that expect a GraphDB run on the connection of an open transaction."""

    def __init__(self, conn):
        self.conn = conn

    def query(self, q, params=None):
        return self.conn.execute(q, params).fetchall()

    def execute(self, q, params=None):
        return self.conn.execute(q, params)


def _other_causes(q, cause):
    """Causes of the same equipment model that a reported cause could be the same as (manual or field, still live)."""
    return q("MATCH (c:Cause {model_scope: $m}) WHERE c.id <> $id AND "
             "coalesce(c.approval_status, 'approved') IN ['approved', 'pending'] "
             "RETURN c.id AS id, c.title AS label ORDER BY id", {"m": cause["model_scope"], "id": cause["id"]})


def pending_manual(db, actor, ask=None):
    """Field-reported causes waiting for the records manager, each with what technicians said and did (spec §17)."""
    require_role(actor, "manager")
    out = []
    for c in db.query("MATCH (c:Cause {approval_status: 'pending'})-[:REPORTED_FOR]->(f:FaultCode) "
                      "RETURN c.id AS id, c.title AS title, f.code AS fault ORDER BY id"):
        seen = db.query("MATCH (x:Experience {cause_id: $c})-[:DERIVED_FROM]->(i:Incident) "
                        "RETURN i.symptom AS said, x.action_label AS repair", {"c": c["id"]})
        # the model may only point at an existing cause that looks the same; the manager decides (as in §6.6)
        others = _other_causes(db.query, repo.get(db, "Cause", c["id"]))
        hint = novelty.suggest(c["title"], others, "cause", ask)
        out.append({**c, "cases": len(seen), "symptoms": sorted({r["said"] for r in seen if r["said"]}),
                    "repairs": sorted({r["repair"] for r in seen}), "others": others, "similar": hint["index"]})
    return out


def decide_manual(db, actor, cause_id, decision, part="", signs="", steps=(), preconditions=(), same_as=None,
                  now=None):
    """The records manager decides whether a field-reported cause joins the manual. Only then can the assistant
    propose it. 'add' needs the part and the typical signs; steps (optional) become its approved procedure.
    'same' merges it into an existing cause (same_as): its verified cases move there and it is kept as a trace."""
    require_role(actor, "manager")
    c = repo.get(db, "Cause", cause_id)
    if not c or c.get("origin") != "field":
        raise DomainError("not_found", "This reported cause does not exist.")
    if decision not in ("add", "reject", "same"):
        raise DomainError("invalid", "Choose whether to add this to the manual or not.")
    if decision == "same" and same_as not in {o["id"] for o in _other_causes(db.query, c)}:
        raise DomainError("invalid", "Choose the existing cause this is the same as.")
    part, signs = " ".join(part.split()), " ".join(signs.split())
    steps, preconditions = [x.strip() for x in steps if x.strip()], [x.strip() for x in preconditions if x.strip()]
    if decision == "add" and not (part and signs):
        raise DomainError("invalid", "Enter the part and the typical signs before adding this to the manual.")
    ts = now_iso(now)

    def tx(conn):
        if repo.get(conn, "Cause", cause_id)["approval_status"] != "pending":
            raise DomainError("conflict", "Someone else already decided on this.")
        if decision == "reject":
            repo.update(conn, "Cause", cause_id, approval_status="rejected")
        elif decision == "same":
            moved = conn.execute("MATCH (x:Experience {cause_id: $c}) RETURN x.id AS id", {"c": cause_id}).fetchall()
            conn.execute("MATCH (:Experience)-[r:CONFIRMED_CAUSE]->(:Cause {id: $c}) DELETE r", {"c": cause_id})
            for x in moved:
                repo.update(conn, "Experience", x["id"], cause_id=same_as)
                repo.link(conn, "Experience", x["id"], "CONFIRMED_CAUSE", "Cause", same_as)
            repo.update(conn, "Cause", cause_id, approval_status="merged")
            repo.link(conn, "Cause", cause_id, "SAME_AS", "Cause", same_as)
        else:
            model = c["model_scope"]
            repo.update(conn, "Cause", cause_id, approval_status="approved", signs=signs, approved_by=actor["username"])
            repo.link_signs(conn, cause_id, model, signs)
            for f in conn.execute("MATCH (:Cause {id: $c})-[:REPORTED_FOR]->(f:FaultCode) RETURN f.id AS id",
                                  {"c": cause_id}).fetchall():
                repo.link(conn, "FaultCode", f["id"], "POSSIBLE_CAUSE", "Cause", cause_id, frequency="rare")
            comp = f"comp:{model}:{part.lower().replace(' ', '_')}"
            if not repo.get(conn, "Component", comp):
                repo.create(conn, "Component", comp, name=part, model_scope=model)
            repo.link(conn, "Cause", cause_id, "AFFECTS", "Component", comp)
            if steps:
                pid = repo.create(conn, "Procedure", f"proc:field:{new_id()}", title=c["title"], steps=steps,
                                  preconditions=preconditions, approval_status="approved", origin="field",
                                  approved_at=ts)
                repo.link(conn, "Cause", cause_id, "HAS_PROCEDURE", "Procedure", pid)
        chain.append(conn, "manual_decision", actor["username"], ts,
                     {"decision": decision, "part": part, "same_as": same_as if decision == "same" else None},
                     [("cause", cause_id)])
    db.write(tx)
    embed.invalidate(db)   # its signs, part and status changed
    return decision
