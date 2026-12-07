"""Operator commands. Stop the server first: the store allows one writer process.

  python scripts/maintenance.py backup              # JSONL export to storage/backup/<timestamp>/
  python scripts/maintenance.py archive [--days N]  # move finished incidents older than N days (default 180)
  python scripts/maintenance.py compact             # rebuild the .rl file to reclaim disk
  python scripts/maintenance.py restore DIR NEW.rl  # load an export or archive into a fresh store to inspect it
"""
import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.common import now_iso  # noqa: E402
from core.graph import repository as repo  # noqa: E402
from core.storage import store  # noqa: E402

STORE = Path(os.environ.get("PORTLENS_STORE", "storage/portlens.rl"))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup")
    a = sub.add_parser("archive")
    a.add_argument("--days", type=int, default=store.RETENTION_DAYS)
    sub.add_parser("compact")
    r = sub.add_parser("restore")
    r.add_argument("src")
    r.add_argument("target")
    args = ap.parse_args()

    if args.cmd == "compact":
        print(store.compact(STORE))
    elif args.cmd == "restore":
        nodes, rels, manifest = store.read_jsonl(args.src)
        db = repo.GraphDB(args.target)
        try:
            store.load(db, nodes, rels)
        finally:
            db.close()
        print(f"Loaded {manifest['nodes']} nodes and {manifest['rels']} relationships.")
    else:
        db = repo.GraphDB(STORE)
        try:
            if args.cmd == "backup":
                out = STORE.parent / "backup" / now_iso().replace(":", "").replace(".", "")
                print(store.backup(db, out))
            else:
                print(store.archive(db, STORE.parent / "archive", STORE.parent, datetime.now(timezone.utc),
                                    retention_days=args.days))
        finally:
            db.close()
