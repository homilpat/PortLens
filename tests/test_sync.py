"""Server <-> a technician's device: the site's graph goes down, the technician's own words go both ways."""
from core import layer, sync, wording
from core.graph import repository as repo
from tests.test_api import call, clients  # noqa: F401  (fixture)


def test_a_device_keeps_a_copy_of_the_site_and_its_own_words_and_both_sides_meet(clients, tmp_path):  # noqa: F811
    tech, mgr = clients["tech1"], clients["rev1"]
    server = tech.app.state.db
    server_root, device_root = layer.ROOT, tmp_path / "device-layers"
    device = repo.GraphDB(tmp_path / "device.rl")

    def over_the_network(method, path, body):   # the server answers with its own folder of word files
        layer.ROOT = server_root
        try:
            r = tech.request(method, path, json=body)
            assert r.status_code == 200, r.text
            return r.json()
        finally:
            layer.ROOT = device_root

    def exchange():
        return sync.run(over_the_network, "tech1", device, tmp_path / "site-version.json")

    layer.ROOT = device_root
    try:
        assert exchange()["site_updated"]                                    # first time: the whole site comes down
        assert device.query("MATCH (c:Cause) RETURN count(c) AS n")[0]["n"] > 0
        assert device.query("MATCH (n) WHERE n:User OR n:AuditEvent OR n:Conversation RETURN count(n) AS n")[0]["n"] == 0
        model = device.query("MATCH (e:Equipment {asset_id: 'QC-01'}) RETURN e.model_id AS m")[0]["m"]
        part = wording.targets(device, model)["part"][0]
        # on the device, offline: the technician confirms a word, and a word the assistant was unsure about waits
        layer.add(device, {"username": "tech1", "role": "technician"}, "tech1", model, "lift", "part", part)
        wording.note(device, model, "genny", "the genny died", "tech1")
        out = exchange()
        assert out == {"words": 1, "sent": 1, "site_updated": False}
        layer.ROOT = server_root
        assert [w["word"] for w in layer.items("tech1")] == ["lift"]          # the server has their words
        assert server.query("MATCH (w:Wording {text: 'genny', status: 'pending'}) RETURN count(w) AS n")[0]["n"] == 1
        _, common = call(mgr, "GET", "/api/words/common")
        assert common["view"]["items"][0]["means"] == [f"{part}: 1 person (tech1), used 0 times"]
        # a manager makes it hold for everyone: out of the technician's list, into the site's graph
        assert call(mgr, "POST", "/api/words/common/approve",
                    json={"model": model, "word": "lift", "kind": "part", "target": part})[0] == 200
        layer.ROOT = device_root
        assert exchange()["site_updated"]                                    # the new site's graph comes down
        assert layer.items("tech1") == []                                    # the removal reached the device
        assert [k["by"] for k in wording.known(device, model, "lift is stuck", owner="tech1")] == ["manager"]
        assert device.query("MATCH (w:Wording {status: 'pending'}) RETURN count(w) AS n")[0]["n"] == 0
    finally:
        layer.ROOT = server_root
        device.close()


def test_the_later_change_wins_word_by_word(tmp_path):
    layer.ROOT = tmp_path
    older = {"key": "m:lift", "word": "lift", "means": "Hoist", "kind": "part", "model": "m", "added_by": "tech1",
             "added_at": "2026-12-10T01:00:00.000000Z", "removed_at": None, "uses": 3}
    newer = {**older, "means": "Elevator", "added_at": "2026-12-10T02:00:00.000000Z", "uses": 1}
    layer.merge("tech1", [newer])
    assert layer.merge("tech1", [older])[0]["means"] == "Elevator"           # an older copy does not undo it
    gone = {**newer, "removed_at": "2026-12-10T03:00:00.000000Z"}
    layer.merge("tech1", [gone])
    assert layer.items("tech1") == [] and layer.records("tech1")[0]["uses"] == 3
