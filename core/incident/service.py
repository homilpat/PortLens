"""Incident lifecycle (spec §2, §5.4, §7). Every state change is one transaction with one audit event."""
import hashlib
import os
from pathlib import Path

from core.audit import chain
from core.common import DomainError, new_id, now_iso, parse_iso, require_role
from core.diagnosis.diagnose import diagnose
from core.experience import service as exp
from core.graph import repository as repo
from core.incident import observations as obsmod

TRANSITIONS = {
    # field reality: people repair first and record afterwards, so a repair can be recorded without a diagnosis
    "OPEN": {"AWAITING_EVIDENCE", "RECOMMENDED", "ESCALATED", "ACTION_RECORDED", "CANCELLED"},
    "AWAITING_EVIDENCE": {"AWAITING_EVIDENCE", "RECOMMENDED", "ESCALATED", "ACTION_RECORDED", "CANCELLED"},
    "RECOMMENDED": {"AWAITING_EVIDENCE", "RECOMMENDED", "ESCALATED", "ACTION_RECORDED", "CANCELLED"},
    "ESCALATED": {"AWAITING_EVIDENCE", "RECOMMENDED", "ESCALATED", "ACTION_RECORDED", "CANCELLED"},
    "ACTION_RECORDED": {"OUTCOME_VERIFIED"},
    "OUTCOME_VERIFIED": {"CLOSED", "AWAITING_EVIDENCE"},  # back to diagnosis only after a repair that did not work
    "CLOSED": set(),
    "CANCELLED": set(),
}
DIAGNOSABLE = {"OPEN", "AWAITING_EVIDENCE", "RECOMMENDED", "ESCALATED"}
ACTOR_ROLES = ("technician", "manager")


def _transition(inc, new):
    if new not in TRANSITIONS[inc["status"]]:
        raise DomainError("conflict", "This step is not available at the incident's current stage.")
    return new


def _guard(conn, incident_id, inc):
    """Checks run before the transaction; re-read inside it so a concurrent change is refused, not overwritten."""
    cur = repo.get(conn, "Incident", incident_id)
    if (cur["status"], cur["diagnostic_version"]) != (inc["status"], inc["diagnostic_version"]):
        raise DomainError("conflict", "Someone else just updated this incident. Refresh and try again.")
    return cur


def _incident(db, incident_id):
    inc = repo.get(db, "Incident", incident_id)
    if not inc:
        raise DomainError("not_found", "This incident does not exist.")
    return inc


def create_incident(db, actor, asset_id, fault_code, *, idempotency_key=None, now=None, symptom="", talk=()):
    """symptom: what the technician first said; talk: [{"q", "a"}] the assistant's questions and the answers."""
    require_role(actor, *ACTOR_ROLES)
    if idempotency_key:
        dup = db.query("MATCH (i:Incident {idempotency_key: $k}) RETURN i.id AS id", {"k": idempotency_key})
        if dup:
            return dup[0]["id"]
    eq = db.query("MATCH (e:Equipment {asset_id: $a}) RETURN properties(e) AS e", {"a": asset_id})
    if not eq:
        raise DomainError("invalid", "This equipment is not registered.")
    model = eq[0]["e"]["model_id"]
    fault_key = f"{model}:{str(fault_code).strip().upper()}"
    fault = db.query("MATCH (f:FaultCode {key: $k}) RETURN f.id AS id", {"k": fault_key})
    if not fault:
        raise DomainError("invalid", "This fault code is not registered for this equipment model.")
    ts, iid = now_iso(now), new_id()

    def tx(conn):
        if idempotency_key:
            dup = conn.execute("MATCH (i:Incident {idempotency_key: $k}) RETURN i.id AS id",
                               {"k": idempotency_key}).fetchall()
            if dup:
                return dup[0]["id"]
        props = dict(asset_id=asset_id, model_id=model, fault_key=fault_key, status="OPEN", opened_at=ts,
                     diagnostic_version=0, requests_made=0, acquired=[], last_request="",
                     reconfirm_requested=False, identity_confirmed=True, opened_by=actor["username"],
                     # kept in the technician's own words: this is how unlisted symptoms become knowledge
                     symptom=" ".join(str(symptom).split()),
                     symptom_talk=[f"Asked: {' '.join(t['q'].split())} Answered: {' '.join(t['a'].split())}"
                                   for t in talk])
        if idempotency_key:
            props["idempotency_key"] = idempotency_key
        repo.create(conn, "Incident", iid, **props)
        repo.link(conn, "Incident", iid, "OCCURRED_IN", "Equipment", eq[0]["e"]["id"])
        repo.link(conn, "Incident", iid, "FOR_FAULT", "FaultCode", fault[0]["id"])
        prev = exp.find_recurrence(conn, asset_id, fault_key, parse_iso(ts))
        if prev:
            repo.link(conn, "Incident", iid, "RECURRENCE_OF", "Incident", prev)
            exp.on_recurrence(conn, prev, actor["username"], ts)
        chain.append(conn, "incident_opened", actor["username"], ts,
                     {"asset_id": asset_id, "fault_key": fault_key, "recurrence_of": prev}, [("incident", iid)])
        return iid
    return db.write(tx)


def add_observation(db, actor, incident_id, key, value, *, status="CONFIRMED", source="manual",
                    evidence_type=None, evidence_id=None, phase="before", now=None):
    require_role(actor, *ACTOR_ROLES)
    inc = _incident(db, incident_id)
    # readings from before the repair may be entered after the repair record, until the result is verified
    if phase == "before" and inc["status"] not in DIAGNOSABLE | {"ACTION_RECORDED"}:
        raise DomainError("conflict", "Diagnosis for this incident is already finished.")
    reg = obsmod.key_registry(db)
    if key not in reg:
        raise DomainError("invalid", "This observation type is not supported.")
    v = obsmod.normalize_value(reg[key], value)
    ts, oid = now_iso(now), new_id()

    def tx(conn):
        current, _ = obsmod.current(conn, incident_id, phase)
        prev = current.get(key)
        st = status
        if prev and prev["status"] in obsmod.USABLE and obsmod.differs(reg[key], prev["value"], v):
            repo.update(conn, "Observation", prev["id"], verification_status="CONFLICT")
            st = "CONFLICT"
        repo.create(conn, "Observation", oid, key=key, value=v, extracted_value=v if source == "vlm" else None,
                    unit=reg[key].get("unit"), verification_status=st, source=source, phase=phase,
                    evidence_type=evidence_type, created_at=ts, created_by=actor["username"])
        repo.link(conn, "Incident", incident_id, "HAS_OBSERVATION", "Observation", oid)
        if evidence_id:
            repo.link(conn, "Observation", oid, "EXTRACTED_FROM", "Evidence", evidence_id)
        acquired = repo.get(conn, "Incident", incident_id)["acquired"]
        if evidence_type and evidence_type not in acquired:
            repo.update(conn, "Incident", incident_id, acquired=acquired + [evidence_type])
        chain.append(conn, "observation_added", actor["username"], ts,
                     {"key": key, "value": v, "status": st, "phase": phase}, [("incident", incident_id)])
    db.write(tx)
    return oid


def confirm_observation(db, actor, incident_id, observation_id, value=None, now=None):
    """Human confirms (or corrects) one observation; other conflicting values for the key are rejected."""
    require_role(actor, *ACTOR_ROLES)
    _incident(db, incident_id)
    o = repo.get(db, "Observation", observation_id)
    if not o or not db.query("MATCH (:Incident {id: $i})-[:HAS_OBSERVATION]->(o:Observation {id: $o}) RETURN o.id AS id",
                             {"i": incident_id, "o": observation_id}):
        raise DomainError("not_found", "This observation does not exist.")  # also when it belongs to another incident
    reg = obsmod.key_registry(db)
    v = o["value"] if value is None else obsmod.normalize_value(reg[o["key"]], value)
    st = "CONFIRMED" if v == o["value"] else "CORRECTED"
    ts = now_iso(now)

    def tx(conn):
        conn.execute("MATCH (:Incident {id: $i})-[:HAS_OBSERVATION]->(x:Observation {key: $k, phase: $ph}) "
                     "WHERE x.id <> $o AND x.verification_status IN ['CONFLICT', 'EXTRACTED', 'CONFIRMED', 'CORRECTED'] "
                     "SET x.verification_status = 'REJECTED'",
                     {"i": incident_id, "k": o["key"], "ph": o["phase"], "o": observation_id})
        repo.update(conn, "Observation", observation_id, value=v, verification_status=st,
                    verified_by=actor["username"], verified_at=ts, created_at=ts)
        chain.append(conn, "observation_confirmed", actor["username"], ts, {"key": o["key"], "value": v, "status": st},
                     [("incident", incident_id)])
    db.write(tx)
    return st


def procedures_for(db, cause_id):
    rows = db.query("MATCH (:Cause {id: $c})-[:HAS_PROCEDURE]->(p:Procedure) "
                    "WHERE p.approval_status = 'approved' AND p.valid_to IS NULL RETURN properties(p) AS p ORDER BY p.id",
                    {"c": cause_id})
    return [r["p"] for r in rows]


def run_diagnosis(db, actor, incident_id, now=None):
    require_role(actor, *ACTOR_ROLES)
    inc = _incident(db, incident_id)
    if inc["status"] not in DIAGNOSABLE:
        raise DomainError("conflict", "Diagnosis for this incident is already finished.")
    observations, conflict = obsmod.current(db, incident_id)
    experience_view = exp.applicable_for(db, inc["fault_key"], observations)
    r = diagnose(db, inc["fault_key"], observations, acquired=inc["acquired"], requests_made=inc["requests_made"],
                 identity_confirmed=inc["identity_confirmed"], priors=experience_view["priors"],
                 unresolved_conflict=conflict, conflict_already_requested=inc["reconfirm_requested"],
                 tried=inc.get("tried") or ())
    action = r["action"]
    procedures = procedures_for(db, r["cause"]) if action == "RECOMMENDED" else []
    ts, version = now_iso(now), inc["diagnostic_version"] + 1
    updates = {"diagnostic_version": version}
    if action.startswith("REQUEST"):
        updates["status"] = _transition(inc, "AWAITING_EVIDENCE")
        sig = f"{action}:{r.get('evidence') or r.get('cause') or ''}"
        if sig != inc["last_request"]:  # repeating the same request does not use up the request budget
            updates.update(requests_made=inc["requests_made"] + 1, last_request=sig)
        if action == "REQUEST_RECONFIRM":
            updates["reconfirm_requested"] = True
    else:
        updates["status"] = _transition(inc, action)

    def tx(conn):
        _guard(conn, incident_id, inc)
        repo.update(conn, "Incident", incident_id, **updates)
        for cause, s in r["scored"].items():
            hid = repo.create(conn, "Hypothesis", new_id(), cause_id=cause, score=s["score"], state=s["state"],
                              diagnostic_version=version, created_at=ts)
            repo.link(conn, "Incident", incident_id, "HAS_HYPOTHESIS", "Hypothesis", hid)
            repo.link(conn, "Hypothesis", hid, "INSTANCE_OF", "Cause", cause)
            conds = {c["cond"]: c["key"] for c in r["matrix"][cause]["conditions"]}
            for rel, ids in (("SUPPORTED_BY", s["support"]), ("CONTRADICTED_BY", s["contradict"])):
                for cid in ids:
                    repo.link(conn, "Hypothesis", hid, rel, "Observation", observations[conds[cid]]["id"],
                              condition_id=cid)
        for p in procedures:
            rid = repo.create(conn, "Recommendation", new_id(), cause_id=r["cause"], procedure_id=p["id"],
                              diagnostic_version=version, status="proposed", created_at=ts)
            repo.link(conn, "Incident", incident_id, "RECOMMENDED", "Recommendation", rid)
            repo.link(conn, "Recommendation", rid, "REFERS_TO", "Procedure", p["id"])
        chain.append(conn, "diagnosis", actor["username"], ts,
                     {"version": version, "action": action, "target": r.get("evidence") or r.get("cause"),
                      "scores": {c: s["score"] for c, s in r["scored"].items()}}, [("incident", incident_id)])
    db.write(tx)
    return {"result": r, "incident": {**inc, **updates}, "experience": experience_view, "procedures": procedures}


def record_action(db, actor, incident_id, action_text, *, procedure_id=None, checked=(), now=None):
    """Records what was already done (usually after the fact). Safety checks are recorded, not enforced."""
    require_role(actor, *ACTOR_ROLES)
    inc = _incident(db, incident_id)
    status = _transition(inc, "ACTION_RECORDED")
    if not str(action_text).strip():
        raise DomainError("invalid", "Describe what was done.")
    recommended = {r["p"] for r in db.query(
        "MATCH (:Incident {id: $id})-[:RECOMMENDED]->(r:Recommendation {diagnostic_version: $v}) "
        "RETURN r.procedure_id AS p", {"id": incident_id, "v": inc["diagnostic_version"]})}
    if procedure_id:
        proc = repo.get(db, "Procedure", procedure_id)
        allowed = {r["p"] for r in db.query(
            "MATCH (:FaultCode {key: $fk})-[:POSSIBLE_CAUSE]->(:Cause)-[:HAS_PROCEDURE]->"
            "(p:Procedure {approval_status: 'approved'}) RETURN p.id AS p", {"fk": inc["fault_key"]})}
        if not proc or procedure_id not in allowed:
            raise DomainError("invalid", "This procedure is not available for this fault.")
        unknown = [c for c in checked if c not in proc["preconditions"]]
        if unknown:
            raise DomainError("invalid", "Only the procedure's own safety checks can be recorded.")
    ts, aid = now_iso(now), new_id()

    def tx(conn):
        _guard(conn, incident_id, inc)
        repo.create(conn, "ExecutedAction", aid, actor=actor["username"], action_text=str(action_text).strip(),
                    procedure_id=procedure_id, timestamp=ts, checked=list(checked),
                    ai_recommended=procedure_id in recommended if procedure_id else False)
        repo.link(conn, "Incident", incident_id, "HAS_ACTION", "ExecutedAction", aid)
        if procedure_id:
            repo.link(conn, "ExecutedAction", aid, "FOLLOWED", "Procedure", procedure_id)
        repo.update(conn, "Incident", incident_id, status=status)
        chain.append(conn, "action_recorded", actor["username"], ts,
                     {"procedure_id": procedure_id, "text": str(action_text).strip(), "checked": list(checked)},
                     [("incident", incident_id)])
    db.write(tx)
    return aid


def record_outcome(db, actor, incident_id, result, *, root_cause_confirmed, confirmed_cause_id=None,
                   reported_cause_text=None, after=(), now=None):
    """after: [{"key", "value"}] observed after the repair, entered and confirmed by the person verifying."""
    require_role(actor, *ACTOR_ROLES)
    inc = _incident(db, incident_id)
    status = _transition(inc, "OUTCOME_VERIFIED")
    if result not in ("success", "failure", "inconclusive"):
        raise DomainError("invalid", "Choose whether the repair worked, did not work, or is not yet clear.")
    if confirmed_cause_id and confirmed_cause_id not in repo.fault_matrix(db, inc["fault_key"]):
        raise DomainError("invalid", "This cause does not belong to this fault.")
    if root_cause_confirmed and not (confirmed_cause_id or (reported_cause_text or "").strip()):
        raise DomainError("invalid", "Name the confirmed cause, or mark the cause as not confirmed.")
    reg = obsmod.key_registry(db)
    after_vals = []
    for a in after:
        if a["key"] not in reg:
            raise DomainError("invalid", "This observation type is not supported.")
        after_vals.append((a["key"], obsmod.normalize_value(reg[a["key"]], a["value"])))
    act = db.query("MATCH (:Incident {id: $id})-[:HAS_ACTION]->(a:ExecutedAction) RETURN a.id AS id "
                   "ORDER BY a.timestamp DESC LIMIT 1", {"id": incident_id})[0]["id"]
    ts, oid = now_iso(now), new_id()

    def tx(conn):
        _guard(conn, incident_id, inc)
        repo.create(conn, "Outcome", oid, result=result, root_cause_confirmed=bool(root_cause_confirmed),
                    confirmed_cause_id=confirmed_cause_id, reported_cause_text=(reported_cause_text or "").strip() or None,
                    verified_by=actor["username"], timestamp=ts)
        repo.link(conn, "ExecutedAction", act, "HAS_OUTCOME", "Outcome", oid)
        before, _ = obsmod.current(conn, incident_id, "before")
        for o in before.values():
            repo.link(conn, "Outcome", oid, "BEFORE", "Observation", o["id"])
        for key, v in after_vals:
            xid = repo.create(conn, "Observation", new_id(), key=key, value=v, unit=reg[key].get("unit"),
                              verification_status="CONFIRMED", source="manual", phase="after", created_at=ts,
                              created_by=actor["username"], verified_by=actor["username"])
            repo.link(conn, "Incident", incident_id, "HAS_OBSERVATION", "Observation", xid)
            repo.link(conn, "Outcome", oid, "AFTER", "Observation", xid)
        repo.update(conn, "Incident", incident_id, status=status, outcome_verified_at=ts)
        chain.append(conn, "outcome_verified", actor["username"], ts,
                     {"result": result, "root_cause_confirmed": bool(root_cause_confirmed),
                      "cause": confirmed_cause_id or reported_cause_text, "after": after_vals},
                     [("incident", incident_id)])
    db.write(tx)
    return oid


def reopen(db, actor, incident_id, now=None):
    """The repair did not work: the incident goes back to diagnosis. The cause that was repaired without effect is
    ruled out for this incident, and the request budget starts again. The failed repair stays recorded (action,
    outcome, report, audit). Instead of reopening, a records manager can still save it as "did not help"."""
    require_role(actor, *ACTOR_ROLES)
    inc = _incident(db, incident_id)
    status = _transition(inc, "AWAITING_EVIDENCE")
    last = db.query("MATCH (:Incident {id: $id})-[:HAS_ACTION]->(a:ExecutedAction)-[:HAS_OUTCOME]->(o:Outcome) "
                    "RETURN o.result AS r, o.confirmed_cause_id AS c, a.procedure_id AS p ORDER BY o.timestamp DESC "
                    "LIMIT 1", {"id": incident_id})
    if not last or last[0]["r"] != "failure":
        raise DomainError("conflict", "Only a repair that did not fix the fault can be diagnosed again.")
    # the cause that was tried: named in the outcome, else the one whose procedure was followed, else the one
    # the last diagnosis recommended
    tried = last[0]["c"]
    if not tried and last[0]["p"]:
        tried = next((r["c"] for r in db.query("MATCH (c:Cause)-[:HAS_PROCEDURE]->(:Procedure {id: $p}) "
                                               "RETURN c.id AS c", {"p": last[0]["p"]})), None)
    if not tried:
        tried = next((r["c"] for r in db.query(
            "MATCH (:Incident {id: $id})-[:RECOMMENDED]->(r:Recommendation {diagnostic_version: $v}) "
            "RETURN r.cause_id AS c", {"id": incident_id, "v": inc["diagnostic_version"]})), None)
    done = list(inc.get("tried") or []) + ([tried] if tried and tried not in (inc.get("tried") or []) else [])
    ts = now_iso(now)

    def tx(conn):
        _guard(conn, incident_id, inc)
        repo.update(conn, "Incident", incident_id, status=status, tried=done, requests_made=0, last_request=None,
                    reconfirm_requested=False)
        chain.append(conn, "reopened", actor["username"], ts, {"repaired_without_effect": tried},
                     [("incident", incident_id)])
    db.write(tx)
    return done


def add_evidence(db, actor, incident_id, data, media_type, store_dir, now=None):
    """Content-addressed file (same photo stored once), then the graph record. File first: no graph row without bytes."""
    require_role(actor, *ACTOR_ROLES)
    _incident(db, incident_id)
    ext = {"image/jpeg": "jpg", "image/png": "png"}.get(media_type)
    if not ext:
        raise DomainError("invalid", "Please upload a JPEG or PNG photo.")
    if len(data) > 10 * 1024 * 1024:
        raise DomainError("invalid", "The photo is larger than 10 MB.")
    sha = hashlib.sha256(data).hexdigest()
    rel = Path("evidence") / sha[:2] / f"{sha}.{ext}"
    target = Path(store_dir) / rel
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(data)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != sha:
            tmp.unlink()
            raise DomainError("invalid", "The photo was damaged while saving. Please try again.")
        os.replace(tmp, target)
    existing = db.query("MATCH (:Incident {id: $i})-[:HAS_EVIDENCE]->(e:Evidence {sha256: $s}) RETURN e.id AS id",
                        {"i": incident_id, "s": sha})
    if existing:
        return existing[0]["id"]
    ts, eid = now_iso(now), new_id()

    def tx(conn):
        repo.create(conn, "Evidence", eid, sha256=sha, relative_path=rel.as_posix(), media_type=media_type,
                    captured_at=ts, origin="upload", uploaded_by=actor["username"])
        repo.link(conn, "Incident", incident_id, "HAS_EVIDENCE", "Evidence", eid)
        chain.append(conn, "evidence_added", actor["username"], ts, {"sha256": sha}, [("incident", incident_id)])
    db.write(tx)
    return eid


def add_note(db, actor, incident_id, text, seen_after_repair=None, now=None):
    """Something the technician noticed while working on the incident, in their words (spec §17.10).
    What is noticed after the repair is kept apart from what was noticed before it."""
    require_role(actor, *ACTOR_ROLES)
    inc = _incident(db, incident_id)
    text = " ".join(str(text).split())
    if not text:
        raise DomainError("invalid", "Write what you noticed.")
    if inc.get("outcome_verified_at"):
        raise DomainError("conflict", "This incident is already finished. Open a new one for a new problem.")
    ts = now_iso(now)

    def tx(conn):
        after = conn.execute("MATCH (:Incident {id: $i})-[:HAS_ACTION]->(a:ExecutedAction) RETURN a.id AS id LIMIT 1",
                             {"i": incident_id}).fetchall()
        # the technician says when they saw it; a late note about something seen earlier stays "before"
        after = bool(after) and seen_after_repair is not False
        field = "notes_after" if after else "notes_before"
        repo.update(conn, "Incident", incident_id,
                    **{field: (repo.get(conn, "Incident", incident_id).get(field) or []) + [text]})
        chain.append(conn, "note_added", actor["username"], ts, {"after_repair": bool(after)},
                     [("incident", incident_id)])
        return bool(after)
    return db.write(tx)


def record_symptoms(db, incident_id, ask=None, now=None):
    """Once per incident, when the result is recorded: everything the technician said becomes symptom nodes
    linked to the incident (spec §17.7). A symptom already seen on this equipment model is reused, so incidents
    connect. What was noticed after the repair is refined separately and linked as such."""
    from core.perception import embed, refine
    inc = repo.get(db, "Incident", incident_id)
    if db.query("MATCH (:Incident {id: $i})-[:SHOWED]->(s:Symptom) RETURN s.id AS id LIMIT 1", {"i": incident_id}):
        return
    ts = now_iso(now)
    words = {"before": [inc.get("symptom") or ""] + (inc.get("symptom_talk") or []) + (inc.get("notes_before") or []),
             "after": inc.get("notes_after") or []}
    for phase in ("before", "after"):
        said = "\n".join(w for w in words[phase] if w).strip()
        if not said:
            continue
        known = db.query("MATCH (s:Symptom {model_id: $m}) RETURN s.id AS id, s.text AS t ORDER BY s.created_at, id",
                         {"m": inc["model_id"]})
        out = refine.refine(said, [k["t"] for k in known], ask)

        def tx(conn):
            for i in out["same"]:
                repo.link(conn, "Incident", incident_id, "SHOWED", "Symptom", known[i]["id"], phase=phase)
            for text in out["new"]:
                sid = repo.create(conn, "Symptom", f"sym:{new_id()}", text=text, model_id=inc["model_id"],
                                  created_at=ts)
                repo.link(conn, "Incident", incident_id, "SHOWED", "Symptom", sid, phase=phase)
        if out["same"] or out["new"]:
            db.write(tx)
            embed.invalidate(db)
