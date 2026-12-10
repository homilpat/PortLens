import pytest
import relate

from core.graph import repository as repo
from tests.conftest import SEED


def test_reload_keeps_counts(db):
    before = repo.counts(db)
    repo.load_seed(db, SEED)
    assert repo.counts(db) == before
    assert before[0] > 0 and before[1] > 0


def test_failed_load_leaves_nothing(tmp_path):
    g = repo.GraphDB(tmp_path / "fail.rl")
    repo.ensure_schema(g)
    nodes, rels = repo.expand_seed(SEED)

    def half_then_fail(conn):
        repo._write_rows(conn, nodes, rels)
        conn.execute("THIS IS NOT CYPHER")

    with pytest.raises(relate.Error):
        g.write(half_then_fail)
    assert repo.counts(g) == (0, 0)
    g.close()


def test_duplicate_id_rejected(db):
    with pytest.raises(relate.Error):
        db.write(lambda c: c.execute("CREATE (:Cause {id: 'cause:PL-CR01:fan_failure'})"))


def test_persists_after_reopen(tmp_path):
    g = repo.GraphDB(tmp_path / "p.rl")
    repo.load_seed(g, SEED)
    n = repo.counts(g)
    g.close()
    g2 = repo.GraphDB(tmp_path / "p.rl")
    assert repo.counts(g2) == n
    g2.close()


def test_fault_key_separates_models(db):
    cr = repo.fault_matrix(db, "PL-CR01:T01")
    st = repo.fault_matrix(db, "PL-ST01:T01")
    assert len(cr) == 4 and len(st) == 2
    assert not set(cr) & set(st)


def test_symptoms_are_one_graph_and_any_cells_have_no_link(db):
    """What a reading shows is a Sign node like a sign that is seen or heard; there is no separate condition node."""
    assert db.query("MATCH (d:DiagnosticCondition) RETURN count(d) AS c")[0]["c"] == 0
    measured = db.query("MATCH (c:Cause)-[r:SHOWS]->(g:Sign)-[:ON_KEY]->(k:ObservationKey) "
                        "RETURN count(r) AS n, count(DISTINCT g) AS signs")[0]
    felt = db.query("MATCH (:Cause)-[:SHOWS]->(g:Sign) WHERE g.key IS NULL RETURN count(DISTINCT g) AS c")[0]["c"]
    assert measured["n"] > measured["signs"] > 0 and felt > 0     # causes share measured symptoms, as they share signs
