"""Regressions for gaps found in review: gates that accepted too much and model output that broke a request."""
from core.agent import triage_agent as agent
from core.incident import observations as obsmod
from core.perception import vlm
from test_agent import Scripted, number, obs, results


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
        if "read again by" not in messages[1].content and "read it again" not in messages[1].content:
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
    t = agent.run(db, "PL-STS40", readings, words, [{"q": t["question"]["text"], "a": "it says SP06"}], fault_code="HB01", llm=llm)
    assert t["stage"] == "ready" and t["cause"]["fault_code"] == "SP06" and t["code_given"] is None
    # the technician reads HB01 again: asked only once, and the mismatch is still pointed out with the guidance
    t = agent.run(db, "PL-STS40", readings, words, [{"q": q["text"], "a": "HB01"}], fault_code="HB01", llm=llm)
    assert t["stage"] == "ready" and t["code_given"] == "HB01"
