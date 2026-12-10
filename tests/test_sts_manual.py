"""The synthetic manuals (PL-STS40, PL-RTG16): their text and the graph built from it must agree, and diagnosis must work on it."""
import hashlib
import json
import re
from pathlib import Path

import pytest

from core.agent import triage_agent as agent
from core.diagnosis import triage
from core.graph import repository as repo
from core.perception import vlm
from test_agent import Scripted, number, obs, results  # noqa
from test_api import clients  # noqa: F401  (fixture)

SEED = json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8"))
# model, manual, fault codes, causes
BOTH = pytest.mark.parametrize("model,manual,n_codes,n_causes", [("PL-STS40", "SYN-STS40", 31, 105),
                                                                 ("PL-RTG16", "SYN-RTG16", 10, 32)])


def meaning(monkeypatch):
    """Fake vectors stand in for the embedding model, so links from the technician's words can be tested."""
    import re as _re
    import zlib
    from core.perception import embed

    def fake(texts):  # a test stand-in only: texts with the same words get close vectors
        out = []
        for t in texts:
            v = [0.0] * embed.DIM
            for w in _re.findall(r"[a-z]{4,}", t.lower()):
                v[zlib.crc32(w.encode()) % embed.DIM] += 1.0
            out.append(v if any(v) else [1.0] + [0.0] * (embed.DIM - 1))
        return out
    monkeypatch.setenv("PORTLENS_EMBED", "1")
    monkeypatch.setattr(embed, "vectors", fake)


@BOTH
def test_graph_seed_points_at_the_manual_text_it_was_built_from(model, manual, n_codes, n_causes):
    MAN = next(m for m in SEED["manuals"] if m["id"] == manual)
    TEXT = Path(MAN["source"]).read_text(encoding="utf-8")
    FAULTS = [f for f in SEED["faults"] if f["model"] == model and f["causes"]]
    assert hashlib.sha256(Path(MAN["source"]).read_bytes()).hexdigest() == MAN["sha256"]   # text not edited alone
    pages = {int(n): body for n, body in re.findall(r"<!-- page (\d+) -->\n(.*?)(?=<!-- page|\Z)", TEXT, re.S)}
    assert max(pages) == MAN["pages"] and "Synthetic" in TEXT[:400]
    for f in FAULTS:
        assert f"{f['code']} {f['description']}" in pages[f["page"]], f["code"]             # page reference is real
        for c in f["causes"]:
            assert f"### {c['title']}" in TEXT and c["signs"] in TEXT
            assert all(step in TEXT for step in c["procedure"]["steps"])
    assert len(FAULTS) == n_codes and sum(len(f["causes"]) for f in FAULTS) == n_causes


@BOTH
def test_every_cause_can_be_confirmed_by_a_reading_someone_is_allowed_to_take(db, model, manual, n_codes, n_causes):
    MAN = next(m for m in SEED["manuals"] if m["id"] == manual)
    matrix = repo.model_matrix(db, model)
    assert len(matrix) == n_causes and all(m["component"] and m["signs"] for m in matrix.values())
    keys = {c["key"] for m in matrix.values() for c in m["conditions"]}
    allowed = {k for e in repo.evidence_for_keys(db, keys).values() if e["allowed"] for k in e["provides"]}
    assert keys <= allowed
    man = db.query("MATCH (m:ManualVersion)-[:APPLIES_TO]->(:EquipmentModel {model: $m}) "
                   "RETURN m.source AS s, m.pages AS p, m.sha256 AS h", {"m": model})[0]
    assert man["s"] == MAN["source"] and man["p"] == MAN["pages"] and man["h"] == MAN["sha256"]


@BOTH
def test_fixed_steps_diagnose_each_cause_from_its_own_reading(db, model, manual, n_codes, n_causes):
    """Every cause, given its own abnormal reading, is found and guided with its own manual procedure."""
    matrix = repo.model_matrix(db, model)
    for cid, m in matrix.items():
        # its own reading: the strong one. A weak reading is shared with other causes and cannot name one alone.
        c = next(x for x in m["conditions"] if x["cell"] == "ABNORMAL" and x["strength"] == "strong")
        value = c["value"][0] if isinstance(c["value"], list) else \
            c["value"] + (10 if c["op"] == "gt" else -10) if isinstance(c["value"], (int, float)) else c["value"]
        t = triage.triage(db, model, {c["key"]: {"value": value, "status": "CONFIRMED"}})
        assert t["stage"] in ("ready", "narrowing"), (m["title"], t["stage"])
        assert m["title"] in [s["title"] for s in t["suggestions"]], m["title"]
        if t["stage"] == "ready":
            assert t["cause"]["title"] == m["title"] and t["guidance"]["text"]


@BOTH
def test_causes_share_readings_and_all_of_a_causes_readings_still_single_it_out(db, model, manual, n_codes, n_causes):
    """Readings overlap between causes (weak), yet a cause's whole set of readings names that cause and no neighbour."""
    def value(c):
        return c["value"][0] if isinstance(c["value"], list) else \
            c["value"] + (10 if c["op"] == "gt" else -10) if isinstance(c["value"], (int, float)) else c["value"]

    def meets(a, b):  # the same reading value is abnormal for both
        both = [set(x["value"]) if isinstance(x["value"], list) else {x["value"]} for x in (a, b)]
        return a["key"] == b["key"] and (a["op"] == b["op"] if a["op"] not in ("eq", "in") or b["op"] not in ("eq", "in")
                                         else bool(both[0] & both[1]))
    matrix = repo.model_matrix(db, model)
    own = {cid: [c for c in m["conditions"] if c["cell"] == "ABNORMAL"] for cid, m in matrix.items()}
    with_shared = 0
    for cid, m in matrix.items():
        for c in own[cid]:
            shared = any(meets(c, x) for other in own if other != cid for x in own[other])
            assert c["strength"] == ("weak" if shared else "strong"), (m["title"], c["key"])
        with_shared += any(c["strength"] == "weak" for c in own[cid])
        assert not {c["key"] for c in own[cid]} & {c["key"] for c in m["conditions"] if c["cell"] == "NORMAL"}
        t = triage.triage(db, model, {c["key"]: {"value": value(c), "status": "CONFIRMED"} for c in own[cid]})
        assert t["stage"] == "ready" and t["cause"]["title"] == m["title"], (m["title"], t["stage"])
    assert with_shared * 2 >= n_causes


def test_consequence_links_and_inspections_name_causes_of_their_own_model():
    names = {}
    for f in SEED["faults"]:
        names.setdefault(f["model"], set()).update(c["name"] for c in f["causes"])
    links = [(f["model"], x["cause"]) for f in SEED["faults"] for c in f["causes"] for x in c.get("leads_to", [])]
    prevents = [(i["model"], n) for i in SEED["inspections"] for n in i["prevents"]]
    assert links and prevents and all(n in names[m] for m, n in links + prevents)


def test_agent_can_still_list_the_whole_larger_manual(db):
    listed = []

    def policy(messages):
        seen = results(messages)
        listed[:] = seen
        if not seen:
            return [("list_manual_causes", {})]
        return [("propose_cause", {"cause_number": number(messages, "Twistlock position sensor out of place"),
                                   "reason": "One lock light disagrees while all locks turn."})]
    t = agent.run(db, "PL-STS40", obs(twistlock_feedback="one_differs"), "one lock light is wrong",
                  llm=Scripted(policy=policy))
    assert t["stage"] == "ready" and t["cause"]["fault_code"] == "SP06"
    assert "lock and unlock ten times" in t["guidance"]["text"].lower()
    # one line per cause; the whole list still fits one call, though the agent starts from related_causes (next test)
    assert listed[0].count("\n") == 104 and len(listed[0]) < vlm.input_budget()


def test_agent_starts_from_the_connected_part_of_the_graph_and_can_widen(db, monkeypatch):
    """The fault code and readings give a small starting set; the agent widens by part when the words do not fit."""
    meaning(monkeypatch)
    seen = []

    def policy(messages):
        seen[:] = results(messages)
        steps = [("related_causes", {}), ("list_parts", {})]
        if len(seen) < 2:
            return [steps[len(seen)]]
        if len(seen) == 2:
            n = next(int(l.split(".")[0]) for l in seen[1].splitlines() if ". Cable reel (" in l)
            return [("causes_for_part", {"part_number": n})]
        return [("ask_technician", {"question": "Does the cable lie loose on the quay?"})]
    agent.run(db, "PL-STS40", obs(twistlock_feedback="one_differs"), "gantry stops when it turns back",
              fault_code="hb01", llm=Scripted(policy=policy))
    start = seen[0].splitlines()
    assert start[0] == "Fault code given: HB01." and sum("(fault HB01)" in l for l in start) == 4
    assert "Also pointed to by a reading so far" in seen[0] and "Twistlock position sensor out of place (fault SP06)" in seen[0]
    assert "Graph check" not in seen[0]                       # the graph shows links; it passes no verdict
    assert "closest in meaning to the description" in seen[0]            # links from the technician's own words
    causes = [ln for ln in start if ln[:1].isdigit()]   # a fraction of the 105: by code, by reading, nearest in meaning
    assert len(causes) <= 4 + 1 + 6
    assert "Hoist brake (4 cause(s))" in seen[1]
    assert seen[2].count("\n") == 0 and "Cable reel tension wrong (fault CR10)" in seen[2]   # widened by part

    # searching by meaning is down: the agent is told so, and nothing is matched by letters instead
    monkeypatch.setenv("PORTLENS_EMBED", "0")
    agent.run(db, "PL-STS40", {}, "the emergency stop is pressed", llm=Scripted(policy=policy))
    assert "Searching by meaning is not available right now" in seen[0] and "Emergency stop" not in seen[0]
    monkeypatch.setenv("PORTLENS_EMBED", "1")
    # the technician's own words link to causes: shown as links, with no verdict
    agent.run(db, "PL-STS40", {}, "the controls are dead, someone pressed the emergency stop", fault_code="HB01",
              llm=Scripted(policy=policy))
    other = seen[0].split("Causes under other fault codes whose typical signs are closest in meaning to the description:")[1]
    assert "Emergency stop pressed or its chain open (fault CM13)" in other and "Graph check" not in seen[0]


def test_fault_code_that_does_not_fit_the_cause_is_flagged_not_trusted(db):
    from core import presenter

    def policy(messages):
        seen = results(messages)
        if not seen:
            return [("related_causes", {})]
        return [("propose_cause", {"cause_number": number(messages, "Twistlock position sensor out of place"),
                                   "reason": "A checked reading shows one lock light disagrees."})]
    readings = obs(twistlock_feedback="one_differs")
    t = agent.run(db, "PL-STS40", readings, "one lock light is wrong", fault_code="HB01", llm=Scripted(policy=policy))
    assert t["stage"] == "ready" and t["cause"]["fault_code"] == "SP06" and t["code_given"] == "HB01"
    view = presenter.triage(t, readings, presenter.labels(db))
    assert "The fault code you gave (HB01) does not usually go with this cause" in view["guidance"]
    t = agent.run(db, "PL-STS40", readings, "one lock light is wrong", fault_code="SP06", llm=Scripted(policy=policy))
    assert t["code_given"] is None and "fault code you gave" not in presenter.triage(t, readings, presenter.labels(db))["guidance"]


def test_guidance_names_the_manual_page_and_the_page_can_be_read(clients, monkeypatch):  # noqa: F811
    from core.perception import vlm
    from test_api import call

    def policy(messages):
        if not results(messages):
            return [("related_causes", {})]
        return [("propose_cause", {"cause_number": number(messages, "Twistlock position sensor out of place"),
                                   "reason": "A checked reading shows one lock light disagrees."})]
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=policy))
    tech = clients["tech1"]
    _, b = call(tech, "POST", "/api/triage", json={"asset_id": "QC-01", "text": "one lock light is wrong", "fault_code": "SP06",
                                                   "readings": [{"key": "twistlock_feedback", "value": "one differs"}]})
    assert b["refs"]["stage"] == "ready" and b["view"]["source"].startswith("Manual page ")
    src = b["refs"]["source"]
    code, page = call(tech, "GET", f"/api/manual/page?asset_id={src['asset_id']}&page={src['page']}")
    assert code == 200 and "Twistlock position sensor out of place" in page["view"]["text"]
    assert call(tech, "GET", "/api/manual/page?asset_id=QC-01&page=999")[0] == 404
    assert call(tech, "GET", "/api/manual/page?asset_id=CR-01&page=1")[0] == 404          # no manual text on file


def test_meaning_search_runs_inside_the_graph_and_follows_past_symptoms_to_their_cause(db, monkeypatch):
    """Vectors live on Cause and Symptom nodes and are queried through the database's vector index."""
    from core.perception import embed

    meaning(monkeypatch)
    near = embed.search(db, "the controls are dead, someone pressed the emergency stop button", "PL-STS40")
    assert repo.get(db, "Cause", near["causes"][0])["title"] == "Emergency stop pressed or its chain open"
    assert db.query("MATCH (c:Cause) WHERE c.embedding IS NULL AND c.title IS NOT NULL RETURN count(c) AS n")[0]["n"] == 0

    seen = []

    def policy(messages):
        seen[:] = results(messages)
        return [("related_causes", {})] if not seen else [("ask_technician", {"question": "Is the stop button out?"})]
    agent.run(db, "PL-STS40", {}, "the controls are dead, someone pressed the emergency stop button", fault_code="HB01",
              llm=Scripted(policy=policy))
    other = seen[0].split("Causes under other fault codes whose typical signs are closest in meaning to the description:")[1]
    assert "Emergency stop pressed or its chain open (fault CM13)" in other.splitlines()[1]
    # the starting points: the nearest signs, each with every cause the graph links to it; no graph ids shown
    start = seen[0].split("Signs in the manual closest in meaning to what the technician said")[1]
    assert near["nearest_signs"] and f'] "{near["nearest_signs"][0]}": ' in start
    assert "sign:PL" not in seen[0] and "cause:PL" not in seen[0]


def test_the_path_the_agent_followed_is_drawn_from_plain_words_only(db, monkeypatch):
    """Fault code -> its cause, the technician's words -> a cause under another code, cause -> reading, cause -> result."""
    meaning(monkeypatch)
    import re as _re
    from core import presenter

    def policy(messages):
        seen = results(messages)
        if len(seen) > 1:
            return [("ask_technician", {"question": "Is the stop button out?"})]
        return [("related_causes", {})] if not seen else [("propose_cause", {"cause_number": number(
            messages, "Emergency stop pressed or its chain open"), "reason": "the stop button is out"})]
    t = agent.run(db, "PL-STS40", {}, "the controls are dead, someone pressed the emergency stop", fault_code="HB01",
                  llm=Scripted(policy=policy))
    p = presenter.path(t["path"])
    labels = [n["label"] for n in p["nodes"]]
    assert "Fault code HB01" in labels and "What the technician said" in labels
    drawn = {(labels[x["from"]], x["label"], labels[x["to"]]) for x in p["links"]}
    assert ("What the technician said", "close in meaning", "Emergency stop pressed or its chain open") in drawn
    assert any(a == "Emergency stop pressed or its chain open" and how == "proposed" for a, how, _ in drawn)
    for text in labels + [x["label"] for x in p["links"]]:  # no ids, codes of ours or brackets on the screen
        assert not _re.search(r"[{}\[\]_]|\b[a-z]+:[A-Za-z0-9]|\b[A-Z]{2,}_[A-Z]", text), text
    assert presenter.path([]) is None


def test_signs_are_separate_nodes_that_causes_share_and_a_manager_added_cause_gets_them_too(db):
    n = db.query("MATCH (c:Cause {model_scope: 'PL-STS40'})-[:SHOWS]->(g:Sign) RETURN count(DISTINCT c) AS c, "
                 "count(DISTINCT g) AS g")[0]
    assert n["c"] == 105 and n["g"] > 200
    assert not db.query("MATCH (g:Sign) WHERE g.text CONTAINS ';' RETURN g.id AS id LIMIT 1")
    cid = db.query("MATCH (c:Cause {name: 'lining_worn'}) RETURN c.id AS id")[0]["id"]
    db.write(lambda conn: repo.link_signs(conn, cid, "PL-STS40", "Oil under the thruster; a brand new sign"))
    shared = db.query("MATCH (g:Sign)<-[:SHOWS]-(c:Cause) WHERE toLower(g.text) = 'oil under the thruster' "
                      "RETURN count(c) AS n")
    assert shared and shared[0]["n"] >= 1
