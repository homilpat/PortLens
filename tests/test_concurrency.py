"""Two people (or a double click) acting at the same moment must not double-count or overwrite each other."""
import threading

from core.common import DomainError
from core.experience import service as exp
from core.incident import service as svc
from test_experience_loop import REV, TECH, Clock, fan_incident


def race(fn, n=2):
    barrier, out = threading.Barrier(n), []

    def go():
        barrier.wait()
        try:
            out.append(fn())
        except DomainError as e:
            out.append(e)
    threads = [threading.Thread(target=go) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return out


def test_double_promotion_counts_once(db):
    iid = fan_incident(db, Clock())
    race(lambda: exp.promote(db, REV, iid))
    row = db.query("MATCH (x:Experience)-[r:DERIVED_FROM]->() RETURN count(DISTINCT x) AS n, count(r) AS links, "
                   "max(x.support_count) AS support")[0]
    assert row == {"n": 1, "links": 1, "support": 1}


def test_concurrent_repair_records_only_one(db):
    iid = svc.create_incident(db, TECH, "CR-01", "T01")
    out = race(lambda: svc.record_action(db, TECH, iid, "Replaced the fan"))
    assert sum(isinstance(o, DomainError) for o in out) == 1
    assert db.query("MATCH (:Incident {id: $id})-[:HAS_ACTION]->(a) RETURN count(a) AS n", {"id": iid})[0]["n"] == 1


def test_same_idempotency_key_opens_one_incident(db):
    out = race(lambda: svc.create_incident(db, TECH, "CR-01", "T01", idempotency_key="tap-1"))
    assert out[0] == out[1]
    assert db.query("MATCH (i:Incident) RETURN count(i) AS n")[0]["n"] == 1
