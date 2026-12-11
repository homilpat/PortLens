"""Create a local account: python scripts/create_user.py <username> <role: technician|manager>
Turn one off: python scripts/create_user.py <username> disable
Stop the server first: the store allows one process at a time (the restart also ends every session)."""
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import auth  # noqa: E402
from core.graph import repository as repo  # noqa: E402

if __name__ == "__main__":
    name, role = sys.argv[1], sys.argv[2]
    store = Path(os.environ.get("PORTLENS_STORE", "storage/portlens.rl"))
    store.parent.mkdir(parents=True, exist_ok=True)
    db = repo.GraphDB(store)
    try:
        repo.ensure_schema(db)
        if role == "disable":
            auth.disable_user(db, name)
            print(f"{name} can no longer sign in.")
        else:
            auth.create_user(db, name, getpass.getpass("Password (8+ characters): "), role)
            print(f"Created {name} ({role}).")
    finally:
        db.close()
