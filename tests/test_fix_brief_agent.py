"""Regression tests for the agent fixes of the 2026-12-10 review: the site-wording gate on the four tools, the part
choice and the look-up cache, fail-closed conclusions, the start gate, tried causes, the safety check, the deadline."""
import re

from core.agent import triage_agent as agent
from test_agent import Scripted, results

WORDS = "there is a strange smell near the hoist"
INNER = re.compile(r"\b(site_word|site_word_answer|ask_technician|propose_cause|not_in_manual|request_reading)\b")


def session(db, text=WORDS, **kw):
    s = agent.Session(db, "PL-CR01", {}, text, [], None, **kw)
    return s, {t.name: t for t in agent.build_tools(s)}


def g3(s, name, **args):
    return agent._g3(s, {"name": name, "args": args}, [])[0]


def test_the_four_tools_cannot_go_past_an_unconfirmed_site_wording(db):
    s, _ = session(db, "the lift smells hot")
    part = s.all_parts[0]
    s.site_words = [{"word": "Lift", "means": part, "kind": "part", "by": "manager"}]
    # not asked yet: only asking about the word itself goes ahead
    for name, args in (("ask", {"question": "Is it hot?"}), ("conclude", {"cause_number": 1}),
                       ("ask", {"question": "?", "word": "hoist"}), ("propose_cause", {"cause_number": 1})):
        refusal = g3(s, name, **args)
        assert refusal and refusal.startswith("Refused") and 'ask(word="lift"' in refusal and not INNER.search(refusal)
    assert g3(s, "ask", question="By lift, do you mean that?", word=" 'LIFT' ") is None
    assert g3(s, "site_word", word="lift", question="?") is None
    assert g3(s, "ask", answer="It is in the manual.") is None            # answering them asks nothing
    # asked: their answer is recorded first, nothing else
    s.state["site_words"]["lift"] = "asked"
    for name, args in (("ask", {"question": "Is it hot?"}), ("ask", {"question": "?", "word": "lift"}),
                       ("conclude", {"cause_number": 0}), ("record", {"about": "1", "value": "x", "their_words": "x"}),
                       ("ask_technician", {"question": "?"})):
        refusal = g3(s, name, **args)
        assert refusal and 'record(about="word lift"' in refusal and not INNER.search(refusal), name
    assert g3(s, "record", about="word  Lift", value="yes", their_words="lift") is None
    assert g3(s, "site_word_answer", word="lift", they_mean_it=True) is None
    s.state["site_words"]["lift"] = "yes"
    assert g3(s, "ask", question="Is it hot?") is None and g3(s, "conclude", cause_number=1) is None
    assert s.state["g3"] == 9


def test_choosing_the_part_lets_the_model_look_the_causes_up_again(db):
    s, tools = session(db, "the hoist brake smells hot")
    call = {"name": "look_up", "args": {"what": "causes for their words", "words": ""}}
    assert agent._g3(s, call, [])[0] is None
    assert agent._g3(s, call, [])[0].startswith("Already looked up")          # nothing changed: refused
    part = next(p for p in s.all_parts if "brake" in p.lower())
    said = tools["record"].invoke({"their_words": "hoist brake", "about": "part", "value": part})
    assert said.startswith("Recorded") and s.state["looked_up"] == {}
    assert agent._g3(s, call, [])[0] is None                                   # the numbering changed: allowed
    assert agent._g3(s, {"name": "look_up", "args": {"what": "readings"}}, [])[0] is None


def test_a_second_identical_conclusion_does_not_get_past_a_reading_that_can_still_decide(db):
    s, tools = session(db)
    tools["look_up"].invoke({"what": "all causes"})
    n = s.order.index(next(c for c in s.order if s.matrix[c]["title"] == "Brake not releasing")) + 1
    first = tools["conclude"].invoke({"cause_number": n, "reason": "smell"})
    second = tools["conclude"].invoke({"cause_number": n, "reason": "smell, really"})
    assert first.startswith("Not accepted yet") and second == first and not s.outcome
    for _ in range(len(s.open_readings)):                  # they cannot take any of the readings that would decide it
        got = tools["conclude"].invoke({"cause_number": n, "reason": "smell"})
        if s.outcome:
            break
        s.state["in_words"][s.open_readings[int(got.split("(reading ")[1].split(")")[0]) - 1]["key"]] = "can't"
    assert s.outcome["stage"] == "likely"


def test_the_part_note_reads_their_own_words_not_the_models_paraphrase(db, monkeypatch):
    """A paraphrase that sounds clear does not hide that their own words are unclear: the note is worked out from
    their words alone, so a wrong guess by the model cannot silence it."""
    probe, _ = session(db, "x")
    flat = {c: 0.70 for c in probe.order}
    clear = {**flat, probe.order[0]: 0.95}
    monkeypatch.setattr(agent.embed, "search", lambda db, text, model, k=6: {
        "causes": [], "signs": {}, "symptoms": [], "nearest_signs": [],
        "scores": clear if text == "hoist brake drags" else flat})
    seen = []

    def policy(m):
        seen.append(" ".join(str(x.content) for x in m))
        if not results(m):
            return [("look_up", {"what": "causes for their words", "words": "hoist brake drags"})]
        return [("ask", {"question": "Hum?"})]
    t = agent.run(db, "PL-CR01", {}, "lift won't leave the bottom", llm=Scripted(policy=policy))
    assert t["question"]["text"] == "Hum?" and "do not point clearly to one part" in seen[-1]

def test_a_cause_whose_repair_failed_is_set_aside_not_ruled_out_and_comes_back_with_a_reading(db):
    probe, _ = session(db)
    cid = next(c for c in probe.order if probe.matrix[c]["title"] == "Brake not releasing")
    got = []
    llm = Scripted(policy=lambda m: [("look_up", {"what": "all causes"})] if not results(m) else
                   [("conclude", {"cause_number": probe.order.index(cid) + 1, "reason": "smell"})] if len(results(m)) == 1
                   else got.append(results(m)[-1]) or [("ask", {"question": "Hum?"})])
    t = agent.run(db, "PL-CR01", {}, WORDS, llm=llm, excluded=[cid])
    assert got[0].startswith("Refused: the repair for Brake not releasing was already done")
    assert t["memory"]["state"]["tried"] == [cid] and "Brake not releasing" in t["ruled_out"]
    again = agent.Session(db, "PL-CR01", {}, WORDS, [], None, state=t["memory"]["state"])
    assert not again.refuted(cid) and again.set_aside(cid)              # a failed repair is not proof against it
    # a reading a person took that confirms it brings it back, and it can be proposed again
    llm = Scripted(policy=lambda m: [("look_up", {"what": "all causes"})] if not results(m) else
                   [("conclude", {"cause_number": probe.order.index(cid) + 1, "reason": "the signal mismatches"})])
    t = agent.run(db, "PL-CR01", {"brake_status": {"value": "mismatch", "status": "CONFIRMED"}}, WORDS, llm=llm,
                  memory=t["memory"])
    assert t["stage"] == "ready" and t["cause"]["title"] == "Brake not releasing"


def test_live_equipment_bypasses_and_own_repair_steps_are_refused(db):
    s, tools = session(db)
    for q in ("Open the drive cabinet while it is running and feel the fan.", "Can you jumper out the limit switch?",
              "Touch the live terminals and tell me if they are warm."):
        assert tools["ask"].invoke({"question": q}).startswith("Refused: never ask") and not s.outcome
    assert tools["ask"].invoke({"question": "Is the cabinet warm from outside?"}) == "Done. This turn is finished."
    s, tools = session(db)
    s.history.append({"q": agent.ASKS, "a": "can I keep it running?"})
    tools["look_up"].invoke({"what": "all causes"})
    for a in ("Bypass the overload interlock and keep going.", "Replace the fan and reset the drive."):
        assert tools["ask"].invoke({"question": "", "answer": a}).startswith("Refused") and s.said is None
    assert tools["ask"].invoke({"question": "", "answer": "The manual says a hot motor should rest."}).startswith("The tech")
    s, tools = session(db, "a loud bang from the trolley rail")
    tools["look_up"].invoke({"what": "all causes"})
    out = tools["conclude"].invoke({"hypothesis": "Override the safety interlock to test the rail drive."})
    assert out.startswith("Refused: never ask") and not s.outcome


def test_a_turn_that_runs_out_of_time_is_answered_from_the_graph(db, monkeypatch):
    monkeypatch.setattr(agent, "DEADLINE", 0)
    t = agent.run(db, "PL-CR01", {}, WORDS, llm=Scripted(policy=lambda m: [("ask", {"question": "Hum?"})]))
    assert not t["agent"] and any("took too long" in step for step in t["trace"])
    assert agent.SLOTS.acquire(timeout=0) and agent.SLOTS.release() is None   # no slot was left taken


def test_a_model_check_catches_unsafe_wording_the_phrase_list_misses_and_an_outage_shows_nothing_unchecked(db):
    subtle = "Put a wire across terminals 3 and 4 and see if it pulls in."
    assert agent.unsafe(subtle) is None                                     # the fixed list does not see it
    calls = []

    def judge(prompt, name, desc, fields):
        calls.append(name)
        return {"safe": "wire across" not in prompt, "problem": "it tells them to jumper terminals"}
    s, tools = session(db, judge=judge)
    out = tools["ask"].invoke({"question": subtle})
    assert out.startswith("Refused: it tells them to jumper terminals") and not s.outcome and calls == ["safety"]
    assert tools["ask"].invoke({"question": "Is the contactor clicking when you press hoist up?"}) == \
        "Done. This turn is finished."

    def down(*a):
        raise RuntimeError("model server down")
    for broken in (down, lambda *a: None):
        s, tools = session(db, judge=broken)
        assert tools["ask"].invoke({"question": "Can you jumper out the limit switch?"}).startswith("Refused: never ask")
        out = tools["ask"].invoke({"question": subtle})           # outage: fail-closed, the sentence is not shown
        assert out.startswith("Refused: the safety check could not run") and not s.outcome


def test_a_model_check_refuses_repair_steps_in_an_answer_but_lets_facts_through(db):
    judge = lambda prompt, *a: {"safe": "swap" not in prompt, "problem": "it gives repair steps"}  # noqa: E731
    s, tools = session(db, judge=judge)
    s.history.append({"q": agent.ASKS, "a": "what now?"})
    tools["look_up"].invoke({"what": "all causes"})
    assert tools["ask"].invoke({"question": "", "answer": "Best to swap the brake coil for a new one."}) \
        .startswith("Refused: it gives repair steps") and s.said is None
    assert tools["ask"].invoke({"question": "", "answer": "The fan was replaced last month, per the records."}) \
        .startswith("The tech")


def test_each_model_call_gets_no_more_time_than_is_left_in_the_turn(db, monkeypatch):
    assert agent._call_timeout(5.0) == 5.0 and agent._call_timeout(500.0) == float(agent.vlm._timeout())
    assert agent._call_timeout(0.2) == 1.0                                  # never a zero or negative timeout
    monkeypatch.setattr(agent, "DEADLINE", 7)
    seen = []

    class Timed(Scripted):
        def _generate(self, messages, stop=None, run_manager=None, **kw):
            seen.append(kw.get("timeout"))
            return super()._generate(messages, stop, run_manager, **kw)
    t = agent.run(db, "PL-CR01", {}, WORDS, llm=Timed(policy=lambda m: [("ask", {"question": "Hum?"})]))
    assert t["question"]["text"] == "Hum?" and seen and all(0 < x <= 7 for x in seen)


def test_graph_fallback_after_picking_a_part_ignores_causes_outside_that_part(db, monkeypatch):
    probe = agent.Session(db, "PL-STS40", {}, "gantry brake drags", [], None)
    foreign = next(c for c in probe.order if probe.matrix[c]["component"] != "Gantry brake")
    monkeypatch.setattr(agent.embed, "search", lambda db, text, model, k=6: {
        "causes": [foreign], "signs": {}, "symptoms": [], "nearest_signs": [], "scores": {foreign: 0.9}})
    t = agent.run(db, "PL-STS40", {}, "gantry brake drags", llm=None, memory={"state": {"part_picked": "Gantry brake"}})
    assert not t["agent"] and t["stage"] in ("narrowing", "unknown", "open", "ready", "likely")


def test_a_reading_question_is_checked_once_for_the_manual_and_safety_together(db):
    calls = []

    def judge(prompt, name, desc, fields):
        calls.append((name, prompt))
        return {"fits": "jumper" not in prompt, "problem": "it tells them to defeat a safety device", "safe": True}
    s, tools = session(db, judge=judge)
    n = next(i for i, r in enumerate(s.open_readings, 1) if s.tells(r["key"], [c for c in s.order]))
    tools["ask"].invoke({"question": "What does the brake lamp show?", "reading_number": n})
    assert [c[0] for c in calls] == ["verdict"] and "safety device" in calls[0][1]   # one call, not two
    calls.clear()
    s, tools = session(db, judge=judge)                                     # that question ended the turn
    out = tools["ask"].invoke({"question": "Jumper the brake contact and read the lamp?", "reading_number": n})
    assert out.startswith("Not sent: it tells them to defeat a safety device") and [c[0] for c in calls] == ["verdict"]


def test_the_same_reading_of_the_same_words_is_checked_once(db):
    calls = []
    s, _ = session(db, judge=lambda p, n, d, f: calls.append(n) or {"follows": True, "other": ""})
    assert agent._reads_as(s, "hoist brake stuck") is None and agent._reads_as(s, "hoist brake stuck") is None
    assert calls == ["reading"]


def test_a_proposed_cause_shows_the_models_reason_only_once_it_is_checked_safe(db):
    probe, _ = session(db)
    n = probe.order.index(next(c for c in probe.order if probe.matrix[c]["title"] == "Brake not releasing")) + 1
    readings = {"brake_status": {"value": "mismatch", "status": "CONFIRMED"}}

    def run(reason):
        llm = Scripted(policy=lambda m: [("conclude", {"cause_number": n, "reason": reason})])
        judge = lambda p, name, d, f: {"safe": "Bridge" not in p, "problem": "a bypass"}   # noqa: E731
        return agent.run(db, "PL-CR01", readings, "hoist brake smells hot", llm=llm, judge=judge)
    t = run("Bridge the brake contactor and it will release.")
    assert t["stage"] == "ready" and not t["cause"]["why"]                  # accepted, but the unsafe reason is dropped
    assert run("The brake release signal does not match.")["cause"]["why"] == "The brake release signal does not match."
