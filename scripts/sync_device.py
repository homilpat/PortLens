"""On a technician's device: one exchange with the server (core/sync.py). Run it now and then (a scheduled task)
or by hand. The password is read from PORTLENS_SYNC_PASSWORD, never from the command line.

  python scripts/sync_device.py --server https://server:8000 --user tech1 --store storage/portlens.rl
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import layer, sync  # noqa: E402
from core.graph import repository as repo  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--store", default="storage/portlens.rl")
    args = ap.parse_args()
    store = Path(args.store)
    store.parent.mkdir(parents=True, exist_ok=True)
    layer.ROOT = store.parent / "layers"
    db = repo.GraphDB(store)
    try:
        repo.ensure_schema(db)
        out = sync.run(sync.client(args.server, args.user, os.environ["PORTLENS_SYNC_PASSWORD"]), args.user, db,
                       store.parent / "site-version.json")
        print(f"Words in your list: {out['words']}. Unsure words sent: {out['sent']}. "
              f"Site graph {'updated' if out['site_updated'] else 'already up to date'}.")
    finally:
        layer.close_all()
        db.close()


if __name__ == "__main__":
    main()
