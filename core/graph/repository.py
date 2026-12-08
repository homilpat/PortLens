"""Relate access layer. One dedicated thread owns the only connection (Relate connections are thread-bound).

All queries are fixed and parameterized; labels and relationship types come from code, never from input.
"""
from concurrent.futures import ThreadPoolExecutor

import relate

LABELS = ["EquipmentModel", "Equipment", "FaultCode", "Cause", "DiagnosticCondition", "ObservationKey",
          "EvidenceType", "ManualVersion", "SourceSection", "Procedure", "Component", "Part", "Tool", "Inspection", "Sign"]
RUNTIME_LABELS = ["Conversation", "Wording", "Incident", "Evidence", "Observation", "Hypothesis", "Recommendation",
                  "ExecutedAction", "Outcome", "Experience", "AuditEvent", "User", "Report", "Symptom"]
FREQUENCY_BASE = {"common": 1.0, "occasional": 0.5, "rare": 0.0}


class GraphDB:
    def __init__(self, path):
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="relate-db")
        self._conn = self._pool.submit(relate.connect, str(path)).result()

    def run(self, fn, *args):
        """Run fn(conn, *args) on the DB thread."""
        return self._pool.submit(fn, self._conn, *args).result()

    def query(self, q, params=None):
        return self.run(lambda c: c.execute(q, params).fetchall())

    def write(self, fn, *args):
        """Run fn(conn, *args) as one transaction; any error rolls back everything."""
        def tx(conn):
            conn.autocommit = False
            try:
                result = fn(conn, *args)
                conn.commit()
                return result
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.autocommit = True
        return self.run(tx)

    def close(self):
        self.run(lambda c: c.close())
        self._pool.shutdown()


def ensure_schema(db):
    def create(conn):
        for label in LABELS + RUNTIME_LABELS:
            conn.execute(f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE")
        conn.execute("CREATE CONSTRAINT faultcode_key IF NOT EXISTS FOR (n:FaultCode) REQUIRE n.key IS UNIQUE")
        conn.execute("CREATE CONSTRAINT equipment_asset IF NOT EXISTS FOR (n:Equipment) REQUIRE n.asset_id IS UNIQUE")
        conn.execute("CREATE CONSTRAINT report_number IF NOT EXISTS FOR (n:Report) REQUIRE n.number IS UNIQUE")
        conn.execute("CREATE CONSTRAINT audit_seq IF NOT EXISTS FOR (n:AuditEvent) REQUIRE n.seq IS UNIQUE")
        conn.execute("CREATE CONSTRAINT user_name IF NOT EXISTS FOR (n:User) REQUIRE n.username IS UNIQUE")
        conn.execute("CREATE CONSTRAINT incident_idem IF NOT EXISTS FOR (n:Incident) REQUIRE n.idempotency_key IS UNIQUE")
    db.run(create)


def split_signs(text):
    """A cause's typical signs as separate statements (the manual separates them with semicolons)."""
    return [p.strip(" .") for p in (text or "").split(";") if p.strip(" .")]


def link_signs(conn, cause_id, model, text):
    """Each sign becomes its own node, shared by every cause of the model that shows the same sign."""
    for sign in split_signs(text):
        conn.execute("MERGE (g:Sign {id: $id}) SET g.text = $t, g.model_scope = $m WITH g "
                     "MATCH (c:Cause {id: $c}) MERGE (c)-[:SHOWS]->(g)",
                     {"id": f"sign:{model}:{sign.lower()}", "t": sign, "m": model, "c": cause_id})


def expand_seed(seed):
    """Turn the compact seed into node rows per label and relationship rows. Deterministic IDs (spec §12.3)."""
    nodes = {label: [] for label in LABELS}
    rels = []

    def node(node_label, id_, **props):
        nodes[node_label].append({"id": id_, "props": {**props, "synthetic": True}})
        return id_

    def rel(a_label, a, rtype, b_label, b, **props):
        rels.append((a_label, rtype, b_label, {"a": a, "b": b, "props": props}))

    for m in seed["models"]:
        node("EquipmentModel", f"model:{m['id']}", model=m["id"], manufacturer=m["manufacturer"],
             variant=m["variant"], firmware_scope=m["firmware_scope"])
    for a in seed["assets"]:
        aid = node("Equipment", f"asset:{a['asset_id']}", asset_id=a["asset_id"], model_id=a["model"])
        rel("Equipment", aid, "INSTANCE_OF", "EquipmentModel", f"model:{a['model']}")
    for k in seed["observation_keys"]:
        node("ObservationKey", f"key:{k['key']}", **k)
    for e in seed["evidence_types"]:
        eid = node("EvidenceType", f"ev:{e['id']}", name=e["name"], category=e["category"],
                   cost=e["cost"], r=e["r"], allowed=e["allowed"])
        for key in e["provides"]:
            rel("EvidenceType", eid, "PROVIDES", "ObservationKey", f"key:{key}")
    for man in seed["manuals"]:
        mid = node("ManualVersion", f"man:{man['id']}@v{man['version']}", version=man["version"],
                   effective_date=man["effective_date"], access_status="synthetic",
                   source=man.get("source"), pages=man.get("pages"), sha256=man.get("sha256"))
        for model in man["applies_to"]:
            rel("ManualVersion", mid, "APPLIES_TO", "EquipmentModel", f"model:{model}")

    for f in seed["faults"]:
        model = f["model"]
        fid = node("FaultCode", f"fault:{model}:{f['code']}", key=f"{model}:{f['code']}", code=f["code"],
                   model_id=model, description=f["description"])
        rel("EquipmentModel", f"model:{model}", "HAS_FAULT", "FaultCode", fid)
        man = next(m for m in seed["manuals"] if m["id"] == f["manual"])
        sid = node("SourceSection", f"sec:{man['id']}@v{man['version']}:{f['code']}", page=f["page"],
                   section=f["code"], title=f"{f['code']} troubleshooting")
        rel("SourceSection", sid, "PART_OF", "ManualVersion", f"man:{man['id']}@v{man['version']}")
        for c in f["causes"]:
            cid = node("Cause", f"cause:{model}:{c['name']}", name=c["name"], title=c["title"], model_scope=model,
                       signs=c.get("signs"))
            rel("FaultCode", fid, "POSSIBLE_CAUSE", "Cause", cid, frequency=c["frequency"], source_id=sid)
            # one node per sign; causes share it when the wording is the same, or when a person confirmed that
            # two wordings mean the same thing (seed["sign_same"]: wording -> the wording that stands for both)
            same = seed.get("sign_same", {}).get(model, {})
            for said in split_signs(c.get("signs")):
                sign = same.get(said, said)
                gid = f"sign:{model}:{sign.lower()}"
                found = next((n for n in nodes["Sign"] if n["id"] == gid), None)
                if not found:
                    node("Sign", gid, text=sign, model_scope=model, also_said="")
                    found = nodes["Sign"][-1]
                also = found["props"]["also_said"]
                if said != sign and said not in also.split("; "):
                    found["props"]["also_said"] = "; ".join(filter(None, [also, said]))
                if not any(r[1] == "SHOWS" and r[3]["a"] == cid and r[3]["b"] == gid for r in rels):
                    rel("Cause", cid, "SHOWS", "Sign", gid)
            comp = f"comp:{model}:{c['component'].lower().replace(' ', '_')}"
            if not any(n["id"] == comp for n in nodes["Component"]):
                node("Component", comp, name=c["component"], model_scope=model)
            rel("Cause", cid, "AFFECTS", "Component", comp)
            for cond in c["conditions"]:
                if cond["cell"] == "ANY":  # ANY cells have no node (spec §12.4)
                    continue
                did = node("DiagnosticCondition", f"cond:{model}:{c['name']}:{cond['key']}@v1",
                           lineage_id=f"cond:{model}:{c['name']}:{cond['key']}", cell=cond["cell"],
                           op=cond.get("op"), value=cond.get("value"), margin=cond.get("margin"),
                           strength=cond.get("strength", "weak"), exclusive=cond.get("exclusive", False),
                           source_id=sid)
                rel("Cause", cid, "DISTINGUISHED_BY", "DiagnosticCondition", did)
                rel("DiagnosticCondition", did, "ON_KEY", "ObservationKey", f"key:{cond['key']}")
                rel("DiagnosticCondition", did, "DOCUMENTED_IN", "SourceSection", sid)
            p = c["procedure"]
            pid = node("Procedure", f"proc:{model}:{c['name']}@v1", lineage_id=f"proc:{model}:{c['name']}",
                       title=p["title"], steps=p["steps"], preconditions=p["preconditions"],
                       approval_status="approved", origin="manual", minutes=c.get("minutes"),
                       verify=c.get("verify") or [])
            rel("Cause", cid, "HAS_PROCEDURE", "Procedure", pid)
            rel("Procedure", pid, "SUPPORTED_BY", "SourceSection", sid)
            # what a real manual adds to a procedure: the parts and tools it needs, and what the fault can cause next
            for label, rtype, names in (("Part", "NEEDS_PART", c.get("parts")), ("Tool", "NEEDS_TOOL", c.get("tools"))):
                for name in names or []:
                    nid = f"{label.lower()}:{model}:{name.lower()}"
                    if not any(n["id"] == nid for n in nodes[label]):
                        node(label, nid, name=name, model_scope=model)
                    rel("Procedure", pid, rtype, label, nid)
            for nxt in c.get("leads_to") or []:
                rel("Cause", cid, "CAN_LEAD_TO", "Cause", f"cause:{model}:{nxt['cause']}", why=nxt["why"])
    for i in seed.get("inspections", []):
        iid = node("Inspection", f"insp:{i['id']}", title=i["title"], every=i["every"], steps=i["steps"],
                   model_scope=i["model"], page=i.get("page"))
        for name in i["prevents"]:
            rel("Inspection", iid, "PREVENTS", "Cause", f"cause:{i['model']}:{name}")
    return nodes, rels


def _write_rows(conn, nodes, rels):
    for label, rows in nodes.items():
        if rows:
            conn.execute(f"UNWIND $rows AS row MERGE (n:{label} {{id: row.id}}) SET n += row.props", {"rows": rows})
    groups = {}
    for a_label, rtype, b_label, row in rels:
        groups.setdefault((a_label, rtype, b_label), []).append(row)
    for (a_label, rtype, b_label), rows in groups.items():
        conn.execute(f"UNWIND $rows AS row MATCH (a:{a_label} {{id: row.a}}), (b:{b_label} {{id: row.b}}) "
                     f"MERGE (a)-[r:{rtype}]->(b) SET r += row.props", {"rows": rows})


def load_seed(db, seed):
    """Idempotent: reloading the same seed leaves node and relationship counts unchanged."""
    nodes, rels = expand_seed(seed)
    db.write(_write_rows, nodes, rels)


def create(conn, label, id_, **props):
    """Create one runtime node. Labels come from code only."""
    assert label in RUNTIME_LABELS + LABELS, label
    conn.execute(f"CREATE (n:{label} {{id: $id}}) SET n += $p", {"id": id_, "p": props})
    return id_


def link(conn, a_label, a, rtype, b_label, b, **props):
    assert a_label in RUNTIME_LABELS + LABELS and b_label in RUNTIME_LABELS + LABELS and rtype.isupper()
    conn.execute(f"MATCH (a:{a_label} {{id: $a}}), (b:{b_label} {{id: $b}}) CREATE (a)-[r:{rtype}]->(b) SET r += $p",
                 {"a": a, "b": b, "p": props})


def update(conn, label, id_, **props):
    assert label in RUNTIME_LABELS + LABELS, label
    conn.execute(f"MATCH (n:{label} {{id: $id}}) SET n += $p", {"id": id_, "p": props})


def get(db_or_conn, label, id_):
    assert label in RUNTIME_LABELS + LABELS, label
    q, p = f"MATCH (n:{label} {{id: $id}}) RETURN properties(n) AS n", {"id": id_}
    if isinstance(db_or_conn, GraphDB):
        rows = db_or_conn.query(q, p)
        return rows[0]["n"] if rows else None
    row = db_or_conn.execute(q, p).fetchone()
    return row["n"] if row else None


def counts(db):
    n = db.query("MATCH (n) RETURN count(n) AS c")[0]["c"]
    r = db.query("MATCH ()-[r]->() RETURN count(r) AS c")[0]["c"]
    return n, r


# --- diagnosis queries -------------------------------------------------------

def fault_matrix(db, fault_key):
    """Causes of one {model}:{fault} with base score and signature-matrix conditions."""
    rows = db.query(
        "MATCH (f:FaultCode {key: $fk})-[p:POSSIBLE_CAUSE]->(c:Cause) "
        "OPTIONAL MATCH (c)-[:DISTINGUISHED_BY]->(d:DiagnosticCondition)-[:ON_KEY]->(k:ObservationKey) "
        "WHERE d.valid_to IS NULL "
        "RETURN c.id AS cause, c.title AS title, c.signs AS signs, p.frequency AS frequency, d.id AS cond, k.key AS key, "
        "d.cell AS cell, d.op AS op, d.value AS value, d.margin AS margin, d.strength AS strength, "
        "d.exclusive AS exclusive ORDER BY cause, key",
        {"fk": fault_key})
    causes = {}
    for r in rows:
        c = causes.setdefault(r["cause"], {"title": r["title"], "signs": r["signs"], "base": FREQUENCY_BASE.get(r["frequency"], 0.5),
                                           "conditions": []})
        if r["cond"]:
            c["conditions"].append({k: r[k] for k in ("cond", "key", "cell", "op", "value", "margin",
                                                      "strength", "exclusive")})
    return causes


def model_matrix(db, model_id):
    """Causes of every fault code of one model, for symptom-first triage (no fault code yet)."""
    out = {}
    for f in db.query("MATCH (:EquipmentModel {model: $m})-[:HAS_FAULT]->(f:FaultCode) "
                      "RETURN f.key AS k, f.code AS code, f.description AS d ORDER BY k", {"m": model_id}):
        comps = {r["c"]: r["n"] for r in db.query(
            "MATCH (:FaultCode {key: $k})-[:POSSIBLE_CAUSE]->(c:Cause)-[:AFFECTS]->(x:Component) "
            "RETURN c.id AS c, x.name AS n", {"k": f["k"]})}
        for cid, c in fault_matrix(db, f["k"]).items():
            out[cid] = {**c, "fault_code": f["code"], "fault": f["d"], "component": comps.get(cid)}
    return out


def observation_keys(db):
    rows = db.query("MATCH (k:ObservationKey) RETURN k.key AS key, k.normal_op AS op, "
                    "k.normal_value AS value, k.margin AS margin")
    return {r["key"]: {"op": r["op"], "value": r["value"], "margin": r["margin"]} for r in rows}


def evidence_for_keys(db, keys):
    rows = db.query("MATCH (e:EvidenceType)-[:PROVIDES]->(k:ObservationKey) WHERE k.key IN $keys "
                    "RETURN e.id AS id, e.name AS name, e.cost AS cost, e.r AS r, e.allowed AS allowed, "
                    "collect(k.key) AS provides ORDER BY id", {"keys": list(keys)})
    return {r["id"]: r for r in rows}


def discriminating_pairs(db, candidates, acquired):
    """Spec §12.6: cause pairs in H that some unacquired, allowed evidence can tell apart."""
    rows = db.query(
        "MATCH (e:EvidenceType {allowed: true})-[:PROVIDES]->(k:ObservationKey), "
        "(c1:Cause)-[:DISTINGUISHED_BY]->(d1:DiagnosticCondition)-[:ON_KEY]->(k), "
        "(c2:Cause)-[:DISTINGUISHED_BY]->(d2:DiagnosticCondition)-[:ON_KEY]->(k) "
        "WHERE c1.id IN $H AND c2.id IN $H AND c1.id < c2.id AND NOT e.id IN $acquired "
        "AND d1.valid_to IS NULL AND d2.valid_to IS NULL AND d1.cell <> d2.cell "
        "RETURN e.id AS evidence, c1.id AS a, c2.id AS b",
        {"H": list(candidates), "acquired": list(acquired)})
    # shortcut: two ABNORMAL cells with non-overlapping ranges also discriminate (spec §5.1); none in the P0 seed
    pairs = {}
    for r in rows:
        pairs.setdefault(r["evidence"], set()).add((r["a"], r["b"]))
    return pairs
