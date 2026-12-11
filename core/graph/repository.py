"""Relate access layer. One dedicated thread owns the only connection (Relate connections are thread-bound).

All queries are fixed and parameterized; labels and relationship types come from code, never from input.
"""
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import relate
from core.common import DomainError
from core.diagnosis import engine
from core.perception import embed

LABELS = ["EquipmentModel", "Equipment", "FaultCode", "Cause", "ObservationKey",
          "EvidenceType", "ManualVersion", "SourceSection", "Procedure", "Component", "Part", "Tool", "Inspection", "Sign"]
RUNTIME_LABELS = ["Conversation", "Wording", "Incident", "Evidence", "Observation", "Hypothesis", "Recommendation",
                  "ExecutedAction", "Outcome", "Experience", "AuditEvent", "User", "Report", "Symptom"]
FREQUENCY_BASE = {"common": 1.0, "occasional": 0.5, "rare": 0.0}


class GraphDB:
    # jobs waiting for the one store thread before a new one is turned away (a busy answer instead of a queue that
    # grows without end); a deployment setting, to be set from a load test of the site's own server
    MAX_WAITING = int(os.environ.get("PORTLENS_DB_QUEUE", "500"))

    def __init__(self, path):
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="relate-db")
        self._conn = self._pool.submit(relate.connect, str(path)).result()
        self._waiting, self._count = 0, threading.Lock()

    def run(self, fn, *args):
        """Run fn(conn, *args) on the DB thread; refused when too many are already waiting for it."""
        with self._count:
            if self._waiting >= self.MAX_WAITING:
                raise DomainError("busy", "The system is very busy right now. Please try again in a minute.")
            self._waiting += 1
        try:
            return self._pool.submit(fn, self._conn, *args).result()
        finally:
            with self._count:
                self._waiting -= 1

    def waiting(self):
        return self._waiting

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


def symptom_text(key, cond):
    """The standing wording of a measured symptom: the reading's name and the value a cause shows."""
    v, shown = cond["value"], lambda x: f"{x:g}" if isinstance(x, (int, float)) else str(x).replace("_", " ")
    said = " or ".join(shown(x) for x in v) if isinstance(v, list) else shown(v)
    return (f"{key['label']}{ {'gt': ' above ', 'lt': ' below '}.get(cond['op'], ': ') }{said}"
            + (f" {key['unit']}" if key.get("unit") and cond["op"] in ("gt", "lt") else ""))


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

    keys = {k["key"]: k for k in seed["observation_keys"]}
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
                did = f"cond:{model}:{c['name']}:{cond['key']}@v1"
                how = dict(id=did, lineage_id=did[:-3], margin=cond.get("margin"),
                           exclusive=cond.get("exclusive", False), source_id=sid)
                if cond["cell"] == "NORMAL":  # the cause needs this reading normal
                    rel("Cause", cid, "NEEDS_NORMAL", "ObservationKey", f"key:{cond['key']}", **how)
                    continue
                # one symptom graph: what a reading shows is a symptom node like a sign that is seen or heard,
                # shared by every cause that shows the same value; how strongly it speaks for a cause is on the link
                gid = f"sign:{model}:{cond['key']}:{cond['op']}:{cond['value']}".lower()
                if not any(n["id"] == gid for n in nodes["Sign"]):
                    node("Sign", gid, text=symptom_text(keys[cond["key"]], cond), model_scope=model, also_said="",
                         key=cond["key"], op=cond["op"], value=cond["value"])
                    rel("Sign", gid, "ON_KEY", "ObservationKey", f"key:{cond['key']}")
                rel("Cause", cid, "SHOWS", "Sign", gid, **how)
            p = c["procedure"]
            # one node per manual version; approved_at (the version's effective date) decides which is current
            pid = node("Procedure", f"proc:{model}:{c['name']}@v{man['version']}", lineage_id=f"proc:{model}:{c['name']}",
                       title=p["title"], steps=p["steps"], preconditions=p["preconditions"],
                       approval_status="approved", origin="manual", approved_at=man["effective_date"],
                       minutes=c.get("minutes"),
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
    embed.invalidate(db)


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

def mark_own(causes):
    """Whether a measured symptom is the cause's own ("strong") or shared ("weak"), read from the graph instead of
    written by hand: shared when some result of the reading is abnormal for another cause too."""
    def results(c):  # values that can tell two symptoms on one reading apart
        vs = c["value"] if isinstance(c["value"], list) else [c["value"]]
        return [x for v in vs for x in ((v - 1, v, v + 1) if isinstance(v, (int, float)) and not isinstance(v, bool) else (v,))]

    def meets(a, b):
        return any(engine.eval_predicate(a["op"], a["value"], None, {"value": v, "status": "CONFIRMED"}) and
                   engine.eval_predicate(b["op"], b["value"], None, {"value": v, "status": "CONFIRMED"})
                   for v in results(a) + results(b))
    by_key = {}
    for cid, c in causes.items():
        for x in c["conditions"]:
            if x["cell"] == "ABNORMAL":
                by_key.setdefault(x["key"], []).append((cid, x))
    for rows in by_key.values():
        for cid, x in rows:
            x["strength"] = "weak" if any(o != cid and meets(x, y) for o, y in rows) else "strong"
    return causes


def fault_matrix(db, fault_key):
    """Causes of one {model}:{fault} with base score and the symptoms that tell them apart: a measured symptom
    the cause shows (ABNORMAL), or a reading it needs normal (NORMAL). Whether a symptom is the cause's own
    ("strong") or shared with other causes ("weak") is read from the graph, not written by hand."""
    causes = {r["cause"]: {"title": r["title"], "signs": r["signs"], "base": FREQUENCY_BASE.get(r["frequency"], 0.5),
                           "conditions": []}
              for r in db.query("MATCH (f:FaultCode {key: $fk})-[p:POSSIBLE_CAUSE]->(c:Cause) RETURN c.id AS cause, "
                                "c.title AS title, c.signs AS signs, p.frequency AS frequency", {"fk": fault_key})}
    rows = db.query(
        "MATCH (:FaultCode {key: $fk})-[:POSSIBLE_CAUSE]->(c:Cause)-[r:SHOWS]->(g:Sign) "
        "WHERE g.key IS NOT NULL AND r.valid_to IS NULL "
        "RETURN c.id AS cause, r.id AS cond, g.key AS key, 'ABNORMAL' AS cell, g.op AS op, g.value AS value, "
        "r.margin AS margin, r.exclusive AS exclusive", {"fk": fault_key}) + db.query(
        "MATCH (:FaultCode {key: $fk})-[:POSSIBLE_CAUSE]->(c:Cause)-[r:NEEDS_NORMAL]->(k:ObservationKey) "
        "WHERE r.valid_to IS NULL "
        "RETURN c.id AS cause, r.id AS cond, k.key AS key, 'NORMAL' AS cell, null AS op, null AS value, "
        "r.margin AS margin, r.exclusive AS exclusive", {"fk": fault_key})
    for r in sorted(rows, key=lambda r: (r["cause"], r["key"])):
        causes[r["cause"]]["conditions"].append({**{k: r[k] for k in ("cond", "key", "cell", "op", "value", "margin",
                                                                      "exclusive")}, "strength": "weak"})
    return mark_own(dict(sorted(causes.items())))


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
    return mark_own(out)  # across every fault code of the model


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
        "(c1:Cause)-[r1:SHOWS]->(:Sign)-[:ON_KEY]->(k), (c2:Cause)-[r2:NEEDS_NORMAL]->(k) "
        "WHERE c1.id IN $H AND c2.id IN $H AND c1.id <> c2.id AND NOT e.id IN $acquired "
        "AND r1.valid_to IS NULL AND r2.valid_to IS NULL "
        "RETURN e.id AS evidence, c1.id AS a, c2.id AS b",
        {"H": list(candidates), "acquired": list(acquired)})
    # shortcut: two ABNORMAL cells with non-overlapping ranges also discriminate (spec §5.1); none in the P0 seed
    pairs = {}
    for r in rows:
        pairs.setdefault(r["evidence"], set()).add((min(r["a"], r["b"]), max(r["a"], r["b"])))
    return pairs


def current_procedure(db, cause_id):
    """The one approved, still valid repair for a cause: the most recently approved (a manual version by its effective
    date, a repair added from the site by when a manager approved it). Every screen uses this same one, so the spoken
    guidance, the steps and the cited manual page cannot come from different versions. None: no such repair.
    A repair with no approval date (stored before dates were kept) comes last; the id only breaks exact ties."""
    rows = db.query("MATCH (:Cause {id: $c})-[:HAS_PROCEDURE]->(p:Procedure) WHERE p.approval_status = 'approved' "
                    "AND p.valid_to IS NULL RETURN p.id AS id, p.title AS title, p.steps AS steps, "
                    "p.preconditions AS safety_checks, coalesce(p.approved_at, '') AS at "
                    "ORDER BY at DESC, id DESC LIMIT 1",
                    {"c": cause_id})
    return {k: v for k, v in rows[0].items() if k != "at"} if rows else None
