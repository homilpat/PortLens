"""Meaning search inside the graph: text on Cause and Symptom nodes is stored as vectors and indexed by the database.

The vectors only find entry points. What is connected to them is read from the graph, and the agent decides
what the connections mean. The embedding model runs inside the application on the CPU; nothing leaves the site.
Set PORTLENS_EMBED=0 to turn it off (the agent then links by shared words).
"""
import logging
import os

log = logging.getLogger("portlens")
MODEL = os.environ.get("PORTLENS_EMBED_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
DIM = 384  # of the default model; a model with another size needs new indexes
INDEXED = {"Cause": ("cause_text", "trim(coalesce(n.title, '') + '. ' + coalesce(n.signs, ''))"),
           "Sign": ("sign_text", "n.text"),
           "Symptom": ("symptom_text", "n.text")}
_model = None


def enabled():
    return os.environ.get("PORTLENS_EMBED", "1") != "0"


def vectors(texts):
    """-> one list of floats per text. Raises when the model cannot be loaded."""
    global _model
    if _model is None:
        from fastembed import TextEmbedding
        _model = TextEmbedding(MODEL)
    return [[float(x) for x in v] for v in _model.embed(list(texts))]


def ensure(db):
    """Create the indexes and embed every node that has no vector yet (or one from another model)."""
    for label, (index, text) in INDEXED.items():
        rows = db.query(f"MATCH (n:{label}) WHERE n.embedding IS NULL OR n.embedding_model <> $m "
                        f"RETURN n.id AS id, {text} AS text", {"m": MODEL})
        rows = [r for r in rows if r["text"]]
        vecs = vectors(r["text"] for r in rows) if rows else []

        def tx(conn, index=index, label=label, rows=rows, vecs=vecs):
            conn.execute(f"CREATE VECTOR INDEX {index} IF NOT EXISTS FOR (n:{label}) ON (n.embedding) OPTIONS "
                         f"{{indexConfig: {{`vector.dimensions`: {DIM}, `vector.similarity_function`: 'cosine'}}}}")
            for r, v in zip(rows, vecs):
                conn.execute(f"MATCH (n:{label} {{id: $id}}) SET n.embedding = $v, n.embedding_model = $m",
                             {"id": r["id"], "v": v, "m": MODEL})
        db.write(tx)


def search(db, text, model_id, k=6):
    """-> {"causes": [cause id, closest first], "signs": {cause id: its sign closest to the words},
    "symptoms": [{"text", "cause", "n"}]} or None when unavailable.

    A cause is found by its whole text or by any single sign it shows (words -> sign -> every cause showing it),
    whichever is closer. "symptoms" is one traversal from the vector hit: similar words said before -> the
    incident -> the knowledge verified from it -> its cause.
    """
    if not enabled() or not text.strip():
        return None
    try:
        ensure(db)
        v = vectors([text])[0]
        wide = {"k": 200, "v": v, "m": model_id}  # the index holds every equipment model; this one is filtered after
        best, signs, nearest = {}, {}, []
        for r in db.query("CALL db.index.vector.queryNodes('cause_text', $k, $v) YIELD node, score "
                          "WHERE node.model_scope = $m RETURN node.id AS id, score", wide):
            best[r["id"]] = r["score"]
        for r in db.query("CALL db.index.vector.queryNodes('sign_text', $k, $v) YIELD node, score "
                          "WHERE node.model_scope = $m MATCH (c:Cause)-[:SHOWS]->(node) "
                          "RETURN c.id AS id, node.text AS sign, score ORDER BY score DESC", wide):
            signs.setdefault(r["id"], r["sign"])
            if r["sign"] not in nearest:
                nearest.append(r["sign"])
            best[r["id"]] = max(best.get(r["id"], 0), r["score"])
        causes = sorted(best, key=lambda c: (-best[c], c))
        seen = db.query("CALL db.index.vector.queryNodes('symptom_text', $k, $v) YIELD node, score "
                        "WHERE node.model_id = $m "
                        "MATCH (node)<-[r:SHOWED]-(i:Incident)<-[:DERIVED_FROM]-(x:Experience) "
                        "WHERE r.phase = 'before' AND x.status IN ['VERIFIED_ACTIVE', 'PENDING_REVIEW'] "
                        "RETURN node.text AS text, x.cause_id AS cause, count(i) AS n, max(score) AS score "
                        "ORDER BY score DESC", {"k": k, "v": v, "m": model_id})
        return {"causes": causes[:k], "signs": signs, "symptoms": seen, "nearest_signs": nearest[:k]}
    except Exception as e:  # model file missing, index not supported: the agent falls back to shared words
        log.warning("meaning search unavailable: %s", type(e).__name__)
        return None
