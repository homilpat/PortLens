"""Observation validation and the per-key view the engine consumes (spec §1, §2)."""
from core.common import DomainError
from core.graph import repository as repo

USABLE = {"EXTRACTED", "CONFIRMED", "CORRECTED"}


def key_registry(db):
    rows = db.query("MATCH (k:ObservationKey) RETURN properties(k) AS k")
    return {r["k"]["key"]: r["k"] for r in rows}


def normalize_value(meta, value):
    """Return the canonical value or raise. Trust boundary for every observation, typed or extracted."""
    if meta["type"] == "number":
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise DomainError("invalid", f"{meta['label']} must be a number.")
        lo, hi = meta.get("range") or (float("-inf"), float("inf"))
        if not lo <= v <= hi:
            raise DomainError("invalid", f"{meta['label']} of {v:g} is outside the possible range ({lo:g} to {hi:g}).")
        return v
    v = str(value).strip().lower().replace(" ", "_")
    if meta.get("values") and v not in meta["values"]:
        options = ", ".join(x.replace("_", " ") for x in meta["values"])
        raise DomainError("invalid", f"{meta['label']} must be one of: {options}.")
    return v


def differs(meta, a, b):
    if meta["type"] == "number":
        return abs(a - b) > (meta.get("margin") or 0)
    return a != b


def current(db_or_conn, incident_id, phase="before"):
    """{key: {"value", "status", "id"}} with one entry per key, plus whether any conflict is unresolved."""
    q = ("MATCH (:Incident {id: $id})-[:HAS_OBSERVATION]->(o:Observation {phase: $phase}) "
         "RETURN properties(o) AS o ORDER BY o.created_at")
    p = {"id": incident_id, "phase": phase}
    rows = db_or_conn.query(q, p) if isinstance(db_or_conn, repo.GraphDB) else db_or_conn.execute(q, p).fetchall()
    out, conflict = {}, False
    for r in rows:
        o = r["o"]
        st = o["verification_status"]
        if st == "CONFLICT":
            out[o["key"]] = {"value": None, "status": "CONFLICT", "id": o["id"]}
            conflict = True
        elif st in USABLE and out.get(o["key"], {}).get("status") != "CONFLICT":
            prev = out.get(o["key"])
            # a confirmed value is not replaced by a later unconfirmed extraction
            if not (prev and prev["status"] in {"CONFIRMED", "CORRECTED"} and st == "EXTRACTED"):
                out[o["key"]] = {"value": o["value"], "status": st, "id": o["id"]}
    return out, conflict
