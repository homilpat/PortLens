"""Regressions for gaps found in review: gates that accepted too much and model output that broke a request."""
from core.agent import triage_agent as agent
from core.incident import observations as obsmod
from core.perception import vlm
from test_agent import Scripted, number, obs, results
from test_api import clients  # noqa: F401  (fixture)


def test_a_matching_side_sign_does_not_outvote_a_checked_strong_sign_that_is_absent(db):
    def policy(messages):
        if not results(messages):
            return [("list_manual_causes", {})]
        return [("propose_cause", {"cause_number": number(messages, "Hoist overload"), "reason": "It trips on lifting."})]
    t = agent.run(db, "PL-CR01", obs(load_pct=50, fault_timing="hoist_up"), "trips when lifting", llm=Scripted(policy=policy))
    assert not (t["stage"] in ("ready", "likely") and t["cause"]["title"] == "Hoist overload")
    assert "Hoist overload" in t["ruled_out"] or t["agent"] is False


def test_not_in_manual_needs_a_look_at_causes_not_just_at_part_names(db):
    def policy(messages):
        seen = results(messages)
        if not seen:
            return [("list_parts", {})]
        if len(seen) == 1:
            return [("not_in_manual", {"reason": "Nothing fits."})]
        assert seen[1].startswith("Refused: you have not looked at any cause yet")
        return [("list_manual_causes", {})] if len(seen) == 2 else [("not_in_manual", {"reason": "Nothing fits."})]
    t = agent.run(db, "PL-STS40", {}, "the seat heater is cold", llm=Scripted(policy=policy))
    assert t["agent"] and t["stage"] == "unknown"


def test_odd_nested_model_output_is_dropped_not_a_server_error(db):
    reg = obsmod.key_registry(db)
    raw = {"model": None, "asset_id": None, "fault_code": None, "unreadable": [3, None],
           "readings": [{"name": "Heatsink temperature", "value": 70, "unit": 3}]}
    out = vlm.normalize(raw, reg, [])
    assert out["observations"] == [{"key": "heatsink_temp_c", "value": 70.0}] and out["unreadable"] == ["3", "None"]


def test_agent_doubts_a_fault_code_from_what_the_graph_shows_and_asks_to_read_it_again(db):
    """HB01 was given, but the graph links the reading to a twistlock cause. The graph only shows the links;
    the agent decides that they do not fit and asks, in its own words, for the code to be read again."""
    from core import presenter

    def policy(messages):
        seen = results(messages)
        if not seen:
            return [("related_causes", {})]
        assert "Graph check" not in seen[0]                 # the graph shows links; it passes no verdict
        now = next(m.content for m in reversed(messages) if m.type == "human")   # the conversation as it is now
        if "read again by" not in now and "read it again" not in now:
            assert "Also pointed to by a reading so far (a different fault code)" in seen[0]
            return [("recheck_fault_code", {"reason": "A lock light problem is on the spreader, not on the hoist brake."})]
        return [("propose_cause", {"cause_number": number(messages, "Twistlock position sensor out of place"),
                                   "reason": "A checked reading shows one lock light disagrees."})]
    readings, words, llm = obs(twistlock_feedback="one_differs"), "one lock light is wrong", Scripted(policy=policy)
    t = agent.run(db, "PL-STS40", readings, words, fault_code="HB01", llm=llm)
    q = presenter.triage(t, readings, presenter.labels(db))["question"]
    assert q["text"].startswith("A lock light problem is on the spreader, not on the hoist brake. Please read")
    assert q["text"].endswith("Which code does it show?") and "SP06" in q["choices"] and "HB01" in q["choices"]
    # the technician reads SP06: the corrected code is used and nothing is flagged any more
    asked = t["memory"]  # that the code was asked for again is kept with the conversation, not read from the sentence
    t = agent.run(db, "PL-STS40", readings, words, [{"q": "Any wording at all?", "a": "it says SP06"}], fault_code="HB01",
                  llm=llm, memory=asked)
    assert t["stage"] == "ready" and t["cause"]["fault_code"] == "SP06" and t["code_given"] is None
    # the technician reads HB01 again: asked only once, and the mismatch is still pointed out with the guidance
    t = agent.run(db, "PL-STS40", readings, words, [{"q": q["text"], "a": "HB01"}], fault_code="HB01", llm=llm, memory=asked)
    assert t["stage"] == "ready" and t["code_given"] == "HB01"


def test_a_conversation_is_kept_can_wait_on_hold_and_resumes_with_what_the_agent_already_looked_up(clients, monkeypatch):
    from test_api import call
    lookups = []

    def policy(messages):
        seen = results(messages)
        if "no cause looked at yet" in str(messages[1].content) and not seen:   # the board says nothing was looked at
            return [("list_manual_causes", {})]
        lookups.append(len(seen))
        if not any("Is the stop button out" in str(m.content) for m in messages[1:] if m.type == "human"):
            return [("ask_technician", {"question": "Is the stop button out?"})]
        return [("ask_technician", {"question": "Is the chain intact?"})]
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=policy))
    tech, other = clients["tech1"], clients["rev1"]
    ask = {"asset_id": "QC-01", "text": "the controls are dead", "keep": True}
    _, b = call(tech, "POST", "/api/triage", json=ask)
    cid = b["refs"]["conversation_id"]
    assert b["view"]["question"]["text"] == "Is the stop button out?" and "memory" not in b
    # a second one cannot start while the first is in progress; someone else's conversation cannot be touched
    assert call(tech, "POST", "/api/triage", json={**ask, "text": "another fault"})[0] == 409
    assert call(other, "POST", f"/api/conversations/{cid}/hold")[0] == 404
    # next turn: where the diagnosis stands is worked out again, so it does not open the manual again
    _, b = call(tech, "POST", "/api/triage", json={**ask, "conversation_id": cid,
                                                   "answers": [{"q": "Is the stop button out?", "a": "Yes"}]})
    assert b["view"]["question"]["text"] == "Is the chain intact?" and "Looked at all causes in the manual." not in b["view"]["steps"]
    # on hold: another can start; resuming needs the other one out of the way; the saved screen comes back
    assert call(tech, "POST", f"/api/conversations/{cid}/hold")[0] == 200
    _, second = call(tech, "POST", "/api/triage", json={**ask, "text": "another fault"})
    assert call(tech, "POST", f"/api/conversations/{cid}/resume")[0] == 409
    assert call(tech, "POST", f"/api/conversations/{second['refs']['conversation_id']}/close")[0] == 200
    assert call(tech, "POST", f"/api/conversations/{cid}/resume")[0] == 200
    _, mine = call(tech, "GET", "/api/conversations")
    assert mine["view"] == {"active": "QC-01: the controls are dead", "on_hold": []}
    assert mine["refs"]["active"]["last"]["view"]["question"]["text"] == "Is the chain intact?"
    assert mine["refs"]["active"]["request"]["answers"] == [{"q": "Is the stop button out?", "a": "Yes"}]


def test_parts_tools_consequences_and_inspections_from_the_manual_are_in_the_graph_and_reach_the_agent(tmp_path):
    import copy
    import json
    from pathlib import Path
    from core import presenter
    from core.graph import repository as repo
    seed = copy.deepcopy(json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8")))
    causes = {c["name"]: c for f in seed["faults"] if f["model"] == "PL-STS40" for c in f["causes"]}
    causes["lining_worn"].update(parts=["Brake lining set"], tools=["Feeler gauge"], minutes=90,
                                 verify=["Air gap 1.0 mm on both sides"],
                                 leads_to=[{"cause": "thruster_failed", "why": "The thruster works at the end of its stroke."}])
    seed["inspections"] = [{"id": "PL-STS40:brake-check", "model": "PL-STS40", "title": "Hoist brake check",
                            "every": "weekly", "steps": ["Measure the lining"], "prevents": ["lining_worn"]}]
    db = repo.GraphDB(tmp_path / "rich.rl")
    repo.ensure_schema(db)
    repo.load_seed(db, seed)
    assert db.query("MATCH (i:Inspection)-[:PREVENTS]->(c:Cause) RETURN c.title AS t")[0]["t"] == "Hoist brake lining worn"
    rows = db.query("MATCH (:Cause {name: 'lining_worn'})-[:HAS_PROCEDURE]->(p:Procedure) "
                    "OPTIONAL MATCH (p)-[:NEEDS_PART]->(x:Part) OPTIONAL MATCH (p)-[:NEEDS_TOOL]->(y:Tool) "
                    "RETURN p.minutes AS minutes, p.verify AS verify, collect(DISTINCT x.name) AS parts, "
                    "collect(DISTINCT y.name) AS tools")
    assert presenter.needs(rows) == ["Parts: Brake lining set.", "Tools: Feeler gauge.", "Typical time: about 90 minutes.",
                                     "After the repair, confirm: Air gap 1.0 mm on both sides."]
    assert presenter.needs([]) == []
    seen = []

    def policy(messages):
        seen[:] = results(messages)
        if not seen:
            return [("list_manual_causes", {})]
        if len(seen) == 1:
            return [("linked_causes", {"cause_number": number(messages, "Hoist brake lining worn")})]
        return [("ask_technician", {"question": "Is there oil under the thruster?"})]
    t = agent.run(db, "PL-STS40", {}, "the load creeps after stopping", llm=Scripted(policy=policy))
    assert "Can lead to: " in seen[1] and "Hoist brake thruster not lifting" in seen[1] and "end of its stroke" in seen[1]
    assert ["cause", "Hoist brake lining worn", "cause", "Hoist brake thruster not lifting", "can lead to"] in t["path"]
    db.close()


def test_shared_evidence_does_not_settle_a_cause_until_its_rivals_are_ruled_out_and_readings_show_how_they_split(tmp_path, monkeypatch):
    """Two causes share a weak reading; one has a tell-tale of its own. The shared one alone confirms neither."""
    monkeypatch.setenv("PORTLENS_MODEL_INPUT_CHARS", "200000")   # checks the content of whole-manual lists
    import copy
    import json
    from pathlib import Path
    from core.graph import repository as repo
    seed = copy.deepcopy(json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8")))
    causes = {c["name"]: c for f in seed["faults"] if f["model"] == "PL-STS40" for c in f["causes"]}
    a, b = causes["lining_worn"], causes["thruster_failed"]
    key = next(c["key"] for c in b["conditions"] if c["cell"] == "ABNORMAL")
    shared = next(c for c in b["conditions"] if c["key"] == key)
    a["conditions"] = [c for c in a["conditions"] if c["key"] != key] + [{**shared, "strength": "weak"}]
    shared["strength"] = "weak"
    own = next(c["key"] for c in a["conditions"] if c["cell"] == "ABNORMAL" and c["key"] != key)
    db = repo.GraphDB(tmp_path / "shared.rl")
    repo.ensure_schema(db)
    repo.load_seed(db, seed)
    value = shared["value"][0] if isinstance(shared["value"], list) else shared["value"]
    seen = []

    def policy(messages):
        seen[:] = results(messages)
        if not seen:
            return [("list_manual_causes", {})]
        if len(seen) == 1:
            return [("check_readings", {})]
        if len(seen) == 2:
            return [("propose_cause", {"cause_number": number(messages, "Hoist brake lining worn"), "reason": "fits"})]
        return [("ask_technician", {"question": "Is the lining thin?"})]
    t = agent.run(db, "PL-STS40", {key: {"value": value, "status": "CONFIRMED"}}, "the brake is not right",
                  llm=Scripted(policy=policy))
    assert "Not accepted yet: the readings so far also fit Hoist brake thruster not lifting" in seen[2]
    assert "would tell them apart" in seen[2] and t["stage"] == "narrowing"
    assert "points to" in seen[1] and "do not yet tell them apart" in seen[1]
    # its own tell-tale settles it
    lining = next(c for c in a["conditions"] if c["key"] == own)
    t = agent.run(db, "PL-STS40", {key: {"value": value, "status": "CONFIRMED"},
                                   own: {"value": lining["value"] - 1, "status": "CONFIRMED"}}, "the brake is not right",
                  llm=Scripted(policy=lambda m: [("list_manual_causes", {})] if not results(m) else [
                      ("propose_cause", {"cause_number": number(m, "Hoist brake lining worn"), "reason": "thin lining"})]))
    assert t["stage"] == "ready" and t["cause"]["title"] == "Hoist brake lining worn"
    db.close()


def test_signs_only_some_remaining_causes_show_are_listed_as_things_to_ask(db, monkeypatch):
    """The graph's sign links split the causes looked at: the agent sees which sign belongs to which of them."""
    monkeypatch.setenv("PORTLENS_MODEL_INPUT_CHARS", "200000")   # checks the content of whole-manual lists
    seen = []

    def policy(messages):
        seen[:] = results(messages)
        return [("list_manual_causes", {})] if not seen else [("check_readings", {})] if len(seen) == 1 else \
            [("ask_technician", {"question": "Do you smell it only after lowering?"})]
    agent.run(db, "PL-STS40", {}, "the hoist is not right", llm=Scripted(policy=policy))
    block = seen[1].split("Signs in the manual that only some of them show")[1]
    assert block.count("\n- [") == 10 and " of 105 (" in block
    assert "cause:" not in seen[1] and "sign:" not in seen[1]      # titles and statements only, no graph ids


def test_sign_wordings_a_person_confirmed_as_the_same_become_one_shared_node(tmp_path):
    import copy
    import json
    from pathlib import Path
    from core.graph import repository as repo
    seed = copy.deepcopy(json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8")))
    causes = [c for f in seed["faults"] if f["model"] == "PL-RTG16" for c in f["causes"]]
    a, b = causes[0], causes[1]
    a["signs"], b["signs"] = "a burnt smell near the cabinet; own sign of a", "it smells of burning by the cabinet"
    seed["sign_same"] = {"PL-RTG16": {"it smells of burning by the cabinet": "a burnt smell near the cabinet"}}
    db = repo.GraphDB(tmp_path / "same.rl")
    repo.ensure_schema(db)
    repo.load_seed(db, seed)
    rows = db.query("MATCH (c:Cause)-[:SHOWS]->(g:Sign {text: 'a burnt smell near the cabinet'}) "
                    "RETURN c.title AS t, g.also_said AS also ORDER BY t")
    assert sorted(r["t"] for r in rows) == sorted([a["title"], b["title"]])
    assert rows[0]["also"] == "it smells of burning by the cabinet"
    assert not db.query("MATCH (g:Sign {text: 'it smells of burning by the cabinet'}) RETURN g.id AS i")
    db.close()


def test_causes_that_cannot_be_told_apart_are_both_shown_and_the_technician_chooses(tmp_path):
    """Nothing separates two causes: neither is picked for the person. They choose, get that manual, and can move on."""
    import copy
    import json
    import re
    from pathlib import Path
    from core import presenter
    from core.graph import repository as repo
    seed = copy.deepcopy(json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8")))
    causes = {c["name"]: c for f in seed["faults"] if f["model"] == "PL-STS40" for c in f["causes"]}
    a, b = causes["lining_worn"], causes["thruster_failed"]
    shared = {**next(c for c in b["conditions"] if c["cell"] == "ABNORMAL" and c.get("strength") == "strong"),
              "strength": "weak"}
    a["conditions"], b["conditions"] = [dict(shared)], [dict(shared)]      # one shared reading, nothing else
    db = repo.GraphDB(tmp_path / "either.rl")
    repo.ensure_schema(db)
    repo.load_seed(db, seed)
    value = shared["value"][0] if isinstance(shared["value"], list) else shared["value"]
    obs = {shared["key"]: {"value": value, "status": "CONFIRMED"}}
    A, B = a["title"], b["title"]
    want = [A]

    def policy(messages):
        return [("list_manual_causes", {})] if not results(messages) else \
            [("propose_cause", {"cause_number": number(messages, want[0]), "reason": "fits the reading"})]
    t = agent.run(db, "PL-STS40", obs, "the brake is not right", llm=Scripted(policy=policy))
    q = t["question"]
    assert t["stage"] == "narrowing" and A in q["text"] and B in q["text"] and q["choices"] == [A, B]
    history = [{"q": q["text"], "a": A}]
    t = agent.run(db, "PL-STS40", obs, "the brake is not right", history, llm=Scripted(policy=policy), memory=t["memory"])
    assert t["stage"] == "likely" and t["cause"]["title"] == A and t["one_of"] == [B]
    view = presenter.triage(t, obs, presenter.labels(db))
    assert "as you chose" in view["headline"] and B.lower() in view["headline"]
    assert "the steps for another one" in view["guidance"] and view["question"]["choices"] == ["It is not this one"]
    assert not re.search(r"cause:|[{}\[\]]|\b[A-Z]{4,}_", view["headline"] + view["guidance"] + view["question"]["text"])
    history.append({"q": t["question"]["text"], "a": "It is not this one"})
    want[0] = B
    t = agent.run(db, "PL-STS40", obs, "the brake is not right", history, llm=Scripted(policy=policy), memory=t["memory"])
    assert t["stage"] == "likely" and t["cause"]["title"] == B and t["one_of"] == [] and not t.get("question")
    db.close()


def test_after_the_question_limit_the_answer_comes_from_the_graph_and_is_never_a_guess(db):
    """Eight questions asked: a cause the checked readings settle is given; otherwise it is said to be open."""
    import json
    import re
    from pathlib import Path
    from core import presenter
    seed = json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8"))
    cause = next(c for f in seed["faults"] if f["model"] == "PL-STS40" for c in f["causes"]
                 if any(x["cell"] == "ABNORMAL" and x.get("strength") == "strong" and x["op"] == "in" for x in c["conditions"]))
    strong = next(x for x in cause["conditions"] if x["cell"] == "ABNORMAL" and x.get("strength") == "strong" and x["op"] == "in")
    history = [{"q": f"Question {i}?", "a": "not sure"} for i in range(agent.MAX_QUESTIONS)]

    def never(messages):
        raise AssertionError("the model is not asked again after the limit")
    t = agent.run(db, "PL-STS40", {}, "something is wrong with the hoist", history, llm=Scripted(policy=never))
    assert t["stage"] == "open" and not t.get("cause") and not t.get("question")
    view = presenter.triage(t, {}, presenter.labels(db))
    assert view["headline"].startswith("The cause is not pinned down yet.") and "senior technician" in view["guidance"]
    assert not re.search(r"cause:|[{}\[\]]|\b[A-Z]{4,}_", view["headline"] + view["guidance"])
    obs = {strong["key"]: {"value": strong["value"][0], "status": "CONFIRMED"}}
    t = agent.run(db, "PL-STS40", obs, "something is wrong", history, llm=Scripted(policy=never))
    assert t["stage"] == "ready" and t["cause"]["title"] == cause["title"]


def test_two_problems_at_once_are_both_named_with_the_link_between_them(db):
    """Readings settle two causes: the result names the second, says how the manual links them, and gives its steps next."""
    import json
    import re
    from pathlib import Path
    from core import presenter
    seed = json.loads(Path("data/synthetic/seed.json").read_text(encoding="utf-8"))
    causes = {c["name"]: c for f in seed["faults"] if f["model"] == "PL-STS40" for c in f["causes"]}

    def strong(c):
        x = next(x for x in c["conditions"] if x["cell"] == "ABNORMAL" and x.get("strength") == "strong")
        v = x["value"]
        return x["key"], (v[0] if x["op"] == "in" else v * 1.15 + 1 if x["op"] == "gt" else v * 0.8 if x["op"] == "lt" else v)
    a = next(c for c in causes.values() if c.get("leads_to") and strong(c)[0] != strong(causes[c["leads_to"][0]["cause"]])[0])
    b = causes[a["leads_to"][0]["cause"]]
    obs = {k: {"value": v, "status": "CONFIRMED"} for k, v in (strong(a), strong(b))}
    want = [a["title"]]

    def policy(messages):
        return [("list_manual_causes", {})] if not results(messages) else \
            [("propose_cause", {"cause_number": number(messages, want[0]), "reason": "its own reading is confirmed"})]
    t = agent.run(db, "PL-STS40", obs, "two things look wrong", llm=Scripted(policy=policy))
    assert t["stage"] == "ready" and [x["title"] for x in t["also"]] == [b["title"]] and t["also"][0]["leads"] == "from_this"
    view = presenter.triage(t, obs, presenter.labels(db))
    assert "second problem: " + b["title"].lower() in view["guidance"] and a["leads_to"][0]["why"] in view["guidance"]
    assert view["question"]["choices"] == [f"Show the steps for {b['title']}"]
    assert not re.search(r"cause:|[{}\[\]]|\b[A-Z]{4,}_|from_this", view["headline"] + view["guidance"] + view["question"]["text"])
    want[0] = b["title"]
    t = agent.run(db, "PL-STS40", obs, "two things look wrong",
                  [{"q": t["question"]["text"], "a": view["question"]["choices"][0]}], llm=Scripted(policy=policy),
                  memory=t["memory"])
    assert t["stage"] == "ready" and t["cause"]["title"] == b["title"] and t["also"] == [] and not t.get("question")
