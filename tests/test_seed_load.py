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


def test_any_cells_have_no_node(db):
    rows = db.query("MATCH (d:DiagnosticCondition) WHERE d.cell = 'ANY' RETURN count(d) AS c")
    assert rows[0]["c"] == 0
