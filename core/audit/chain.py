"""Global append-only hash chain (spec §9). Append runs inside the caller's write transaction."""
import hashlib
import json
import uuid

from core.graph import repository as repo

GENESIS = "0" * 64
SUBJECT_LABEL = {"incident": "Incident", "experience": "Experience", "cause": "Cause", "conversation": "Conversation"}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _hash(seq, prev, body):
    return hashlib.sha256(f"{seq}|{prev}|{body}".encode()).hexdigest()


def append(conn, event_type, actor, ts, data, subjects):
    """subjects: [(subject_type, subject_id), ...]; one event may belong to an incident and an experience."""
    last = conn.execute("MATCH (e:AuditEvent) RETURN e.seq AS seq, e.hash AS hash ORDER BY e.seq DESC LIMIT 1").fetchone()
    seq, prev = (last["seq"] + 1, last["hash"]) if last else (1, GENESIS)
    body = canonical({"event_type": event_type, "actor": actor, "timestamp": ts, "subjects": subjects, "data": data})
    eid = repo.create(conn, "AuditEvent", str(uuid.uuid4()), seq=seq, event_type=event_type, actor=actor,
                      timestamp=ts, body=body, payload_hash=hashlib.sha256(body.encode()).hexdigest(),
                      prev_hash=prev, hash=_hash(seq, prev, body))
    for stype, sid in subjects:
        repo.link(conn, SUBJECT_LABEL[stype], sid, "HAS_AUDIT_EVENT", "AuditEvent", eid)
    return seq


def verify(db):
    """Return the first seq whose hash does not match, or None if the whole chain is intact."""
    prev = GENESIS
    expected = 1
    for r in db.query("MATCH (e:AuditEvent) RETURN e.seq AS seq, e.body AS body, e.prev_hash AS prev, "
                      "e.hash AS hash ORDER BY e.seq"):
        if r["seq"] != expected or r["prev"] != prev or r["hash"] != _hash(r["seq"], prev, r["body"]):
            return r["seq"]
        prev, expected = r["hash"], expected + 1
    return None


def timeline(db, subject_type, subject_id):
    label = SUBJECT_LABEL[subject_type]
    return db.query(f"MATCH (:{label} {{id: $id}})-[:HAS_AUDIT_EVENT]->(e:AuditEvent) "
                    "RETURN e.seq AS seq, e.event_type AS event_type, e.actor AS actor, e.timestamp AS timestamp "
                    "ORDER BY e.seq", {"id": subject_id})
