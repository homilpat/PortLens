"""Go/no-go smoke test: checks every Relate feature the spec (docs/spec/diagnostic-spec.md §12) assumes.

Run: python scripts/smoke_relate.py
Each check prints PASS/FAIL; nothing stops on failure so one run shows the full picture.
"""
import shutil
import sys
from pathlib import Path

import relate

STORE = Path("storage/smoke/smoke.rl")
results = []


def check(name, fn):
    try:
        detail = fn()
        results.append((name, True, detail))
    except Exception as e:  # report every failure, keep going
        results.append((name, False, f"{type(e).__name__}: {e}"))


def count(conn, q):
    return next(iter(conn.execute(q).fetchone().values()))


SEED = """
MERGE (m:EquipmentModel {id: 'model:PL-CR01'})
MERGE (f:FaultCode {id: 'fault:PL-CR01:T01', key: 'PL-CR01:T01'})
MERGE (m)-[:HAS_FAULT]->(f)
MERGE (fan:Cause {id: 'cause:PL-CR01:fan_failure'})
MERGE (flt:Cause {id: 'cause:PL-CR01:filter_clogged'})
MERGE (f)-[:POSSIBLE_CAUSE {frequency: 'common'}]->(fan)
MERGE (f)-[:POSSIBLE_CAUSE {frequency: 'occasional'}]->(flt)
MERGE (k:ObservationKey {id: 'key:cooling_fan_status', key: 'cooling_fan_status'})
MERGE (e:EvidenceType {id: 'ev:fan_check', allowed: true})
MERGE (e)-[:PROVIDES]->(k)
MERGE (d1:DiagnosticCondition {id: 'cond:fan:fan_status@v1', cell: 'ABNORMAL'})
MERGE (d2:DiagnosticCondition {id: 'cond:filter:fan_status@v1', cell: 'NORMAL'})
MERGE (fan)-[:DISTINGUISHED_BY]->(d1)-[:ON_KEY]->(k)
MERGE (flt)-[:DISTINGUISHED_BY]->(d2)-[:ON_KEY]->(k)
"""

SELECT = """
MATCH (e:EvidenceType {allowed: true})-[:PROVIDES]->(k:ObservationKey),
      (c1:Cause)-[:DISTINGUISHED_BY]->(d1:DiagnosticCondition)-[:ON_KEY]->(k),
      (c2:Cause)-[:DISTINGUISHED_BY]->(d2:DiagnosticCondition)-[:ON_KEY]->(k)
WHERE c1.id IN $H AND c2.id IN $H AND c1.id < c2.id
  AND NOT e.id IN $acquired
  AND d1.valid_to IS NULL AND d2.valid_to IS NULL
  AND d1.cell <> d2.cell
RETURN e.id AS evidence, c1.id AS a, c2.id AS b
"""

H = ["cause:PL-CR01:fan_failure", "cause:PL-CR01:filter_clogged"]


def main():
    shutil.rmtree(STORE.parent, ignore_errors=True)
    STORE.parent.mkdir(parents=True)
    conn = relate.connect(str(STORE))
    print("autocommit default:", conn.autocommit)

    def constraint():
        conn.execute("CREATE CONSTRAINT cause_id IF NOT EXISTS FOR (n:Cause) REQUIRE n.id IS UNIQUE")
        conn.commit()
        conn.execute("CREATE (:Cause {id: 'dup'})")
        conn.commit()
        try:
            conn.execute("CREATE (:Cause {id: 'dup'})")
            conn.commit()
        except relate.Error as e:
            conn.rollback()
            return f"duplicate rejected ({type(e).__name__})"
        raise AssertionError("duplicate id accepted")

    def merge_idempotent():
        for _ in range(2):
            conn.execute(SEED)
            conn.commit()
        n = count(conn, "MATCH (n) RETURN count(n)")
        r = count(conn, "MATCH ()-[r]->() RETURN count(r)")
        conn.execute(SEED)
        conn.commit()
        assert (n, r) == (count(conn, "MATCH (n) RETURN count(n)"), count(conn, "MATCH ()-[r]->() RETURN count(r)"))
        return f"nodes={n} rels={r} unchanged after reload"

    def rollback_partial():
        conn.autocommit = False  # explicit transaction; default is autocommit
        before = count(conn, "MATCH (n) RETURN count(n)")
        try:
            conn.execute("CREATE (:Incident {id: 'tx-test'})")
            conn.execute("THIS IS NOT CYPHER")
            conn.commit()
        except relate.Error:
            conn.rollback()
        after = count(conn, "MATCH (n) RETURN count(n)")
        conn.autocommit = True
        assert before == after, f"half-written data left: {before} -> {after}"
        return "failed transaction left no nodes"

    def selection_query():
        rows = conn.execute(SELECT, {"H": H, "acquired": []}).fetchall()
        assert len(rows) == 1, rows
        return f"pairs={rows}"

    def distinct_list_count():
        q = SELECT.replace("RETURN e.id AS evidence, c1.id AS a, c2.id AS b",
                           "RETURN e.id AS evidence, count(DISTINCT [c1.id, c2.id]) AS pairs")
        return conn.execute(q, {"H": H, "acquired": []}).fetchall()

    def rel_property():
        return conn.execute("MATCH (:FaultCode)-[p:POSSIBLE_CAUSE]->(c) RETURN c.id, p.frequency").fetchall()

    def var_length():
        return count(conn, "MATCH (m:EquipmentModel)-[*1..3]->(c:Cause) RETURN count(DISTINCT c)")

    def explain():
        cur = conn.execute("EXPLAIN " + SELECT, {"H": H, "acquired": []})
        return "ok, plan available" if cur.consume().plan is not None else "ok, no plan object"

    def profile():
        cur = conn.execute("PROFILE " + SELECT, {"H": H, "acquired": []})
        cur.fetchall()
        return "ok"

    def persistence():
        n = count(conn, "MATCH (n) RETURN count(n)")
        conn.close()
        c2 = relate.connect(str(STORE))
        m = count(c2, "MATCH (n) RETURN count(n)")
        c2.close()
        assert n == m, (n, m)
        return f"{m} nodes after reopen"

    for name, fn in [
        ("unique constraint", constraint),
        ("MERGE idempotent reload", merge_idempotent),
        ("rollback leaves nothing", rollback_partial),
        ("evidence selection query (§12.6)", selection_query),
        ("count(DISTINCT list)", distinct_list_count),
        ("relationship property", rel_property),
        ("variable-length path", var_length),
        ("EXPLAIN", explain),
        ("PROFILE", profile),
        ("persist + reopen", persistence),
    ]:
        check(name, fn)

    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
