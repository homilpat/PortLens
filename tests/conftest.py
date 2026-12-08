import json
import os
from pathlib import Path

import pytest

os.environ["PORTLENS_EMBED"] = "0"  # tests never load the embedding model; one test swaps in fake vectors

from core.graph import repository as repo

SEED = json.loads((Path(__file__).resolve().parents[1] / "data/synthetic/seed.json").read_text(encoding="utf-8"))


@pytest.fixture
def db(tmp_path):
    g = repo.GraphDB(tmp_path / "test.rl")
    repo.ensure_schema(g)
    repo.load_seed(g, SEED)
    yield g
    g.close()
