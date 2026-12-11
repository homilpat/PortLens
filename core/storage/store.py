"""Backup, archive, compaction and capacity (spec §13). One JSONL format serves all three.

A .rl file never shrinks, so compaction rebuilds it from a JSONL export. Archiving moves old closed incidents
that no knowledge depends on into JSONL files and deletes them from the hot store. Run archive/compaction with
the server stopped (one writer process per store): `python scripts/maintenance.py ...`.
"""
import hashlib
import json
import os
import shutil
from datetime import timedelta
from pathlib import Path

from core.audit import chain
from core.common import now_iso, parse_iso
from core.graph import repository as repo
from core.perception import embed

BUDGET_BYTES = 2 * 1024 ** 3
WARN_AT, PROPOSE_AT = 0.70, 0.80
RETENTION_DAYS = 180
BATCH = 2000  # rows per commit, far below the 64 MiB commit limit
COMPACT_FACTOR = 2.0


# --- export / load -------------------------------------------------------------

def _dump(rows):
    return "".join(json.dumps(r, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows)


def snapshot(db_or_conn, node_ids=None):
    """-> (nodes, rels) sorted by id. With node_ids: only those nodes and relationships touching them."""
    q = db_or_conn.query if isinstance(db_or_conn, repo.GraphDB) else \
        (lambda s, p=None: db_or_conn.execute(s, p).fetchall())
    where = "WHERE n.id IN $ids " if node_ids is not None else ""
    p = {"ids": list(node_ids)} if node_ids is not None else None
    nodes = [{"label": r["l"][0], "props": r["p"]} for r in q(
        f"MATCH (n) {where}RETURN labels(n) AS l, properties(n) AS p", p)]
    rel_where = "WHERE a.id IN $ids OR b.id IN $ids " if node_ids is not None else ""
    rels = [{"a": r["a"], "a_label": r["al"][0], "type": r["t"], "b": r["b"], "b_label": r["bl"][0], "props": r["p"]}
            for r in q(f"MATCH (a)-[r]->(b) {rel_where}RETURN a.id AS a, labels(a) AS al, type(r) AS t, "
                       f"b.id AS b, labels(b) AS bl, properties(r) AS p", p)]
    nodes.sort(key=lambda n: (n["props"]["id"], n["label"]))
    rels.sort(key=lambda r: (r["a"], r["type"], r["b"], json.dumps(r["props"], sort_keys=True)))
    return nodes, rels


def write_jsonl(out_dir, nodes, rels, **extra):
    """Writes nodes.jsonl, rels.jsonl and a manifest with counts and a content hash; returns the manifest."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    n_txt, r_txt = _dump(nodes), _dump(rels)
    (out / "nodes.jsonl").write_text(n_txt, encoding="utf-8")
    (out / "rels.jsonl").write_text(r_txt, encoding="utf-8")
    manifest = {"nodes": len(nodes), "rels": len(rels), "sha256": hashlib.sha256((n_txt + r_txt).encode()).hexdigest(),
                "bytes": len(n_txt) + len(r_txt), **extra}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def read_jsonl(in_dir):
    """Reads an export and checks it against its manifest before anything uses it."""
    src = Path(in_dir)
    n_txt = (src / "nodes.jsonl").read_text(encoding="utf-8")
    r_txt = (src / "rels.jsonl").read_text(encoding="utf-8")
    manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256((n_txt + r_txt).encode()).hexdigest() != manifest["sha256"]:
        raise ValueError(f"export {src.name} does not match its manifest")
    return [json.loads(x) for x in n_txt.splitlines()], [json.loads(x) for x in r_txt.splitlines()], manifest


def load(db, nodes, rels):
    """Loads an export into an empty store, in bounded commits."""
    repo.ensure_schema(db)
    by_label = {}
    for n in nodes:
        by_label.setdefault(n["label"], []).append(n["props"])
    for label, rows in by_label.items():
        for i in range(0, len(rows), BATCH):
            chunk = rows[i:i + BATCH]
            db.write(lambda c, ch=chunk, lb=label: c.execute(
                f"UNWIND $rows AS row CREATE (n:{lb}) SET n = row", {"rows": ch}))
    by_type = {}
    for r in rels:
        by_type.setdefault((r["a_label"], r["type"], r["b_label"]), []).append(r)
    for (al, t, bl), rows in by_type.items():
        for i in range(0, len(rows), BATCH):
            chunk = [{"a": r["a"], "b": r["b"], "p": r["props"]} for r in rows[i:i + BATCH]]
            db.write(lambda c, ch=chunk, a=al, ty=t, b=bl: c.execute(
                f"UNWIND $rows AS row MATCH (x:{a} {{id: row.a}}), (y:{b} {{id: row.b}}) "
                f"CREATE (x)-[r:{ty}]->(y) SET r = row.p", {"rows": ch}))
    embed.invalidate(db)


def backup(db, out_dir):
    nodes, rels = snapshot(db)
    return write_jsonl(out_dir, nodes, rels, created_at=now_iso())


def backup_bundle(db, store_dir, layers=(), keep=14):
    """A complete, versioned backup of a deployment: the site's graph, every technician's own word file, and the
    photo files the records point to, in backup/<time>/ (the newest `keep` are kept). Photos are content-addressed and
    never change, so they are copied once into backup/evidence and shared by every version.
    layers: (owner, GraphDB) of each technician's file. -> the new folder."""
    root = Path(store_dir) / "backup"
    out = root / now_iso().replace(":", "-")
    backup(db, out / "site")
    for owner, g in layers:
        backup(g, out / "layers" / owner)
    src, dst = Path(store_dir) / "evidence", root / "evidence"
    for f in src.rglob("*") if src.exists() else ():
        target = dst / f.relative_to(src)
        if f.is_file() and f.suffix != ".tmp" and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
    done = sorted(d for d in root.iterdir() if d.is_dir() and d.name not in ("evidence", "latest"))
    for old in done[:-keep]:
        shutil.rmtree(old, ignore_errors=True)
    return out


# --- compaction (§13.3) -------------------------------------------------------

def compact(store_path):
    """Rebuild the store from a JSONL export. Store must be closed. Keeps the old file as <name>.prev.rl."""
    store = Path(store_path)
    work = store.parent / "compaction"
    shutil.rmtree(work, ignore_errors=True)
    old = repo.GraphDB(store)
    try:
        manifest = backup(old, work / "export")
    finally:
        old.close()
    nodes, rels, _ = read_jsonl(work / "export")
    fresh_path = work / store.name
    fresh = repo.GraphDB(fresh_path)
    try:
        load(fresh, nodes, rels)
        n2, r2 = snapshot(fresh)
        if (len(n2), len(r2)) != (manifest["nodes"], manifest["rels"]) or \
                hashlib.sha256((_dump(n2) + _dump(r2)).encode()).hexdigest() != manifest["sha256"]:
            raise RuntimeError("compaction check failed; the original store was not touched")
        if chain.verify(fresh) is not None:
            raise RuntimeError("audit chain broken after rebuild; the original store was not touched")
    finally:
        fresh.close()
    before = store.stat().st_size
    prev = store.with_name(store.stem + ".prev.rl")
    os.replace(store, prev)
    os.replace(fresh_path, store)
    after = store.stat().st_size
    (store.parent / "compaction.json").write_text(json.dumps({"bytes_after": after, "at": now_iso()}), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    return {"bytes_before": before, "bytes_after": after, **manifest}


def needs_compaction(store_path):
    """Startup trigger: file grew past COMPACT_FACTOR × its size right after the last compaction."""
    store = Path(store_path)
    marker = store.parent / "compaction.json"
    if not store.exists() or not marker.exists():
        return False
    return store.stat().st_size > COMPACT_FACTOR * json.loads(marker.read_text(encoding="utf-8"))["bytes_after"]


# --- archive (§13.2) ----------------------------------------------------------

CHILDREN = ("MATCH (i:Incident) WHERE i.id IN $ids "
            "OPTIONAL MATCH (i)-[:HAS_OBSERVATION|HAS_EVIDENCE|HAS_HYPOTHESIS|RECOMMENDED|HAS_ACTION]->(c) "
            "OPTIONAL MATCH (c)-[:HAS_OUTCOME]->(o) "
            "RETURN collect(DISTINCT c.id) + collect(DISTINCT o.id) AS ids")


def archivable(db, now, retention_days=RETENTION_DAYS):
    """Finished incidents past retention that no knowledge was derived from (knowledge provenance stays hot)."""
    cutoff = now - timedelta(days=retention_days)
    rows = db.query("MATCH (i:Incident) WHERE i.status IN ['CLOSED', 'CANCELLED', 'OUTCOME_VERIFIED'] "
                    "AND NOT (:Experience)-[:DERIVED_FROM]->(i) "
                    "RETURN i.id AS id, coalesce(i.closed_at, i.outcome_verified_at, i.opened_at) AS t")
    return sorted(r["id"] for r in rows if parse_iso(r["t"]) < cutoff)


def archive(db, archive_root, evidence_root, now, retention_days=RETENTION_DAYS, actor="operator"):
    incidents = archivable(db, now, retention_days)
    if not incidents:
        return {"incidents": 0}
    child_ids = [x for x in db.query(CHILDREN, {"ids": incidents})[0]["ids"] if x]
    ids = sorted(set(incidents) | set(child_ids))
    nodes, rels = snapshot(db, ids)
    # audit events are copied, not moved: the global hash chain in the hot store stays complete
    events = db.query("MATCH (i:Incident)-[:HAS_AUDIT_EVENT]->(e:AuditEvent) WHERE i.id IN $ids "
                      "RETURN properties(e) AS e ORDER BY e.seq", {"ids": incidents})
    ref = f"{now.year}-Q{(now.month - 1) // 3 + 1}/{now_iso(now).replace(':', '').replace('.', '')}"
    target = Path(archive_root) / ref
    manifest = write_jsonl(target, nodes, rels, incidents=len(incidents), created_at=now_iso(now))
    (target / "audit.jsonl").write_text(_dump([r["e"] for r in events]), encoding="utf-8")
    read_jsonl(target)  # verify what was written before deleting anything
    sha_files = {n["props"]["sha256"]: n["props"]["relative_path"] for n in nodes if n["label"] == "Evidence"}
    ts = now_iso(now)

    per_fault = {}
    for n in nodes:
        if n["label"] == "Incident" and n["props"]["status"] != "CANCELLED":
            per_fault[n["props"]["fault_key"]] = per_fault.get(n["props"]["fault_key"], 0) + 1

    def tx(conn):
        # history counts survive archiving: "seen N times" must not drop when old records leave the hot store
        for fk, n in per_fault.items():
            conn.execute("MATCH (f:FaultCode {key: $fk}) SET f.archived_incidents = coalesce(f.archived_incidents, 0) + $n",
                         {"fk": fk, "n": n})
        conn.execute("MATCH (n) WHERE n.id IN $ids DETACH DELETE n", {"ids": ids})
        chain.append(conn, "incidents_archived", actor, ts,
                     {"archive_ref": ref, "incidents": len(incidents), "sha256": manifest["sha256"]}, [])
    db.write(tx)

    still_used = {r["s"] for r in db.query("MATCH (e:Evidence) WHERE e.sha256 IN $s RETURN e.sha256 AS s",
                                           {"s": list(sha_files)})}
    moved = 0
    for sha, rel_path in sha_files.items():
        src = Path(evidence_root) / rel_path
        if sha in still_used or not src.exists():
            continue
        dst = Path(archive_root) / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dst)
        moved += 1
    return {"incidents": len(incidents), "nodes": len(nodes), "archive_ref": ref, "evidence_files_moved": moved}


# --- capacity (§13.4) -----------------------------------------------------------

def capacity(store_path):
    size = Path(store_path).stat().st_size if Path(store_path).exists() else 0
    share = size / BUDGET_BYTES
    level = "propose_archive" if share >= PROPOSE_AT else "warn" if share >= WARN_AT else "ok"
    return {"bytes": size, "budget": BUDGET_BYTES, "share": share, "level": level}
