"""Meaning search inside the graph: text on Cause and Symptom nodes is stored as vectors and indexed by the database.

The vectors only find entry points. What is connected to them is read from the graph, and the agent decides
what the connections mean. The embedding model runs inside the application on the CPU; nothing leaves the site.
Set PORTLENS_EMBED=0 to turn it off (the agent is then told that searching by meaning is not available).
"""
import logging
import math
import os
import re
import weakref
from collections import Counter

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


_ensured = weakref.WeakKeyDictionary()   # db -> MODEL once every node had its vector (until invalidate)
_indexed = weakref.WeakKeyDictionary()   # db -> True once its vector indexes were created in this process
_bm25 = weakref.WeakKeyDictionary()      # db -> {model id: (docs, avg, df)} (until invalidate)


def _cached(cache, db):
    try:
        return cache.get(db)
    except TypeError:   # a db that cannot be weakly referenced is simply not cached
        return None


def _remember(cache, db, value):
    try:
        cache[db] = value
    except TypeError:
        pass


def invalidate(db):
    """A Cause, Sign or Symptom was added or changed: the next search embeds new nodes and reads causes again."""
    for cache in (_ensured, _bm25):
        try:
            cache.pop(db, None)
        except TypeError:
            pass


def ensure(db, force=False):
    """Create the indexes and embed every node that has no vector yet (or one from another model)."""
    if not force and _cached(_ensured, db) == MODEL:
        return
    indexed = _cached(_indexed, db)
    for label, (index, text) in INDEXED.items():
        rows = db.query(f"MATCH (n:{label}) WHERE n.embedding IS NULL OR n.embedding_model <> $m "
                        f"RETURN n.id AS id, {text} AS text", {"m": MODEL})
        rows = [r for r in rows if r["text"]]
        if not rows and indexed:
            continue   # nothing to embed and the index exists: no write transaction
        vecs = vectors(r["text"] for r in rows) if rows else []

        def tx(conn, index=index, label=label, rows=rows, vecs=vecs):
            conn.execute(f"CREATE VECTOR INDEX {index} IF NOT EXISTS FOR (n:{label}) ON (n.embedding) OPTIONS "
                         f"{{indexConfig: {{`vector.dimensions`: {DIM}, `vector.similarity_function`: 'cosine'}}}}")
            for r, v in zip(rows, vecs):
                conn.execute(f"MATCH (n:{label} {{id: $id}}) SET n.embedding = $v, n.embedding_model = $m",
                             {"id": r["id"], "v": v, "m": MODEL})
        db.write(tx)
    _remember(_indexed, db, True)
    _remember(_ensured, db, MODEL)


RRF = 60  # the usual constant for mixing two rankings by rank (reciprocal rank fusion); not tuned here


def keyword(db, text, model_id, k1=1.5, b=0.75):
    """BM25 of the words against each cause's title, part and signs -> {cause id: score} (usual k1, b; not tuned)."""
    words = lambda t: re.findall(r"\w+", t.lower())                                   # noqa: E731
    per_db = _cached(_bm25, db)
    if per_db is None:
        per_db = {}
        _remember(_bm25, db, per_db)
    if model_id not in per_db:
        rows = db.query("MATCH (c:Cause {model_scope: $m}) OPTIONAL MATCH (c)-[:AFFECTS]->(x:Component) "
                        "RETURN c.id AS id, coalesce(c.title, '') + ' ' + coalesce(x.name, '') + ' ' + coalesce(c.signs, '') AS t",
                        {"m": model_id})
        docs = {r["id"]: words(r["t"]) for r in rows}
        per_db[model_id] = (docs, sum(map(len, docs.values())) / len(docs) if docs else 0,
                            Counter(w for d in docs.values() for w in set(d)))
    docs, avg, df = per_db[model_id]
    if not docs:
        return {}
    asked = set(words(text))
    out = {}
    for cid, d in docs.items():
        tf = Counter(d)
        out[cid] = sum(math.log(1 + (len(docs) - df[w] + .5) / (df[w] + .5)) * tf[w] * (k1 + 1) /
                       (tf[w] + k1 * (1 - b + b * len(d) / avg)) for w in asked if w in tf)
    return out


def search(db, text, model_id, k=6):
    """-> {"causes": [cause id, closest first], "signs": {cause id: its sign closest to the words},
    "symptoms": [{"text", "cause", "n"}], "scores": {cause id: closeness, for every cause}} or None when unavailable.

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
        # the order mixes closeness in meaning with the words themselves (exact part and sign names), by rank
        # (measured on the 137 scripted first reports: true cause among the first 6 in 77% by meaning alone, 86% mixed)
        kw = keyword(db, text, model_id)
        by_v = {c: i for i, c in enumerate(sorted(best, key=lambda c: (-best[c], c)))}
        by_k = {c: i for i, c in enumerate(sorted((c for c in kw if kw[c] > 0), key=lambda c: (-kw[c], c)))}
        mixed = {c: 1 / (RRF + by_v.get(c, len(by_v))) + 1 / (RRF + by_k.get(c, len(kw))) for c in {*best, *by_k}}
        causes = sorted(mixed, key=lambda c: (-mixed[c], c))
        seen = db.query("CALL db.index.vector.queryNodes('symptom_text', $k, $v) YIELD node, score "
                        "WHERE node.model_id = $m "
                        "MATCH (node)<-[r:SHOWED]-(i:Incident)<-[:DERIVED_FROM]-(x:Experience) "
                        "WHERE r.phase = 'before' AND x.status IN ['VERIFIED_ACTIVE', 'PENDING_REVIEW'] "
                        "RETURN node.text AS text, x.cause_id AS cause, count(i) AS n, max(score) AS score "
                        "ORDER BY score DESC", {"k": k, "v": v, "m": model_id})
        return {"causes": causes[:k], "signs": signs, "symptoms": seen, "nearest_signs": nearest[:k], "scores": best}
    except Exception as e:  # model file missing, index not supported: the agent is told, nothing is matched by letters
        log.warning("meaning search unavailable: %s", type(e).__name__)
        return None
