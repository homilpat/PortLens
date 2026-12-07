"""Agent (spec §16): the model chooses each step with tool calls; the knowledge graph only gates proposed causes."""
from typing import Any, Callable

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from core.agent import triage_agent as agent
from test_api import FORBIDDEN, clients  # noqa: F401  (fixture)


class Scripted(BaseChatModel):
    """Fake tool-calling model: `policy(messages)` returns [(tool, args)] or a plain string."""
    policy: Callable[[list], Any]
    calls: list = []

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kw):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        out = self.policy(messages)
        msg = AIMessage(content=out) if isinstance(out, str) else AIMessage(content="", tool_calls=[
            {"name": n, "args": a, "id": f"call{len(messages)}_{i}"} for i, (n, a) in enumerate(out)])
        return ChatResult(generations=[ChatGeneration(message=msg)])


def results(messages):
    return [m.content for m in messages if isinstance(m, ToolMessage)]


def number(messages, title):
    """Find a cause's number in the manual list the agent was shown."""
    for text in results(messages):
        for line in text.splitlines():
            if f": {title} (fault" in line:
                return int(line.split(".")[0])
    raise AssertionError(f"{title} not listed yet")


def obs(**kv):
    return {k: {"value": v, "status": "CONFIRMED"} for k, v in kv.items()}


def test_agent_chooses_its_own_steps_and_the_gate_makes_it_confirm(db):
    """Vague smell -> the model looks at the manual, asks, proposes; the gate refuses until a reading confirms."""
    def policy(messages):
        seen = results(messages)
        if not seen:
            return [("list_manual_causes", {})]
        if any(t.startswith("Refused for now") for t in seen):
            n = int(next(t for t in seen if t.startswith("Refused for now")).split("Request reading ")[1].split(" ")[0])
            return [("request_reading", {"reading_number": n})]
        if "Technician answered" not in messages[1].content:
            return [("ask_technician", {"question": "Does the hoist shudder when it starts to lift?"})]
        return [("propose_cause", {"cause_number": number(messages, "Brake not releasing"),
                                   "reason": "Hot smell and shudder at start fit a dragging brake."})]

    llm = Scripted(policy=policy)
    words = "there is a strange smell near the hoist"
    t = agent.run(db, "PL-CR01", {}, words, llm=llm)
    assert t["agent"] and t["stage"] == "narrowing" and t["question"]["model"]
    history = [{"q": t["question"]["text"], "a": "yes, mostly at the start"}]
    t = agent.run(db, "PL-CR01", {}, words, history, llm=llm)
    assert t["stage"] == "narrowing" and t["question"]["key"] == "brake_status"       # gate: confirm first
    assert any("not accepted yet" in step for step in t["trace"])
    t = agent.run(db, "PL-CR01", obs(brake_status="mismatch"), words, history, llm=llm)
    assert t["stage"] == "ready" and t["cause"]["title"] == "Brake not releasing"
    assert "check the brake release signal" in t["guidance"]["text"]


def test_gate_refuses_a_cause_the_readings_rule_out_and_the_model_moves_on(db):
    def policy(messages):
        seen = results(messages)
        if not seen:
            return [("list_manual_causes", {})]
        if any("rules out Cooling fan failure" in t for t in seen):
            return [("propose_cause", {"cause_number": number(messages, "High ambient temperature"), "reason": "hot room"})]
        return [("propose_cause", {"cause_number": number(messages, "Cooling fan failure"), "reason": "fan?"})]

    t = agent.run(db, "PL-CR01", obs(cooling_fan_status="running", ambient_temp_c=46), "cabinet is hot",
                  llm=Scripted(policy=policy))
    assert t["stage"] == "ready" and t["cause"]["title"] == "High ambient temperature"
    assert t["ruled_out"] == ["Cooling fan failure"]


def test_only_manual_causes_and_no_giving_up_against_the_evidence(db):
    def policy(messages):
        seen = results(messages)
        if not seen:
            return [("propose_cause", {"cause_number": 99, "reason": "Replace the IGBT module."})]
        if len(seen) == 1:
            return [("not_in_manual", {"reason": "no idea"})]
        return [("list_manual_causes", {})] if len(seen) == 2 else \
            [("propose_cause", {"cause_number": number(messages, "Cooling fan failure"), "reason": "fan stopped"})]

    llm = Scripted(policy=policy)
    t = agent.run(db, "PL-CR01", obs(cooling_fan_status="stopped"), "it tripped", llm=llm)
    assert t["stage"] == "ready" and t["cause"]["title"] == "Cooling fan failure"


def test_unknown_symptom_can_be_declared_not_in_manual(db):
    def policy(messages):
        return [("list_manual_causes", {})] if not results(messages) else [("not_in_manual", {"reason": "mechanical"})]
    t = agent.run(db, "PL-CR01", {}, "a loud bang from the trolley rail", llm=Scripted(policy=policy))
    assert t["stage"] == "unknown" and t["agent"]


def test_agent_can_look_at_past_verified_repairs(db):
    from core.experience import service as exp
    from test_experience_loop import REV, Clock, fan_incident
    clock = Clock()
    exp.promote(db, REV, fan_incident(db, clock), now=clock())
    seen_text = []

    def policy(messages):
        seen = results(messages)
        seen_text[:] = seen
        if not seen:
            return [("list_manual_causes", {})]
        if len(seen) == 1:
            return [("past_verified_repairs", {"cause_number": number(messages, "Cooling fan failure")})]
        if len(seen) == 2:
            return [("same_part_causes", {"cause_number": number(messages, "Cooling fan failure")})]
        return [("ask_technician", {"question": "Is the cabinet fan turning?"})]

    agent.run(db, "PL-CR01", {}, "hot cabinet", llm=Scripted(policy=policy))
    assert "fixed it (1 verified case(s))" in seen_text[1] and "not trusted" not in seen_text[1]
    # the graph is followed back to the incident: which crane, and what the readings were before the repair
    assert "verified on crane CR-01" in seen_text[1] and "Cooling fan stopped" in seen_text[1] and "Ambient temperature 32;" in seen_text[1], seen_text[1]
    assert "exp:" not in seen_text[1] and "same part" in seen_text[2] or "No other manual cause" in seen_text[2]


def test_broken_or_runaway_model_falls_back_to_the_standard_steps(db):
    for policy in (lambda m: "I think you should replace the fan.",            # no tool call
                   lambda m: [("list_manual_causes", {})],                      # never decides
                   lambda m: (_ for _ in ()).throw(TimeoutError())):            # model down
        t = agent.run(db, "PL-CR01", obs(cooling_fan_status="stopped"), "fan", llm=Scripted(policy=policy))
        assert not t["agent"] and t["stage"] == "ready" and t["cause"]["title"] == "Cooling fan failure"
    assert not agent.run(db, "PL-CR01", {}, "fan", llm=None)["agent"]            # not configured


def test_model_sees_no_internal_ids_and_trace_is_plain(db):
    shown = []

    def policy(messages):
        seen = results(messages)
        shown[:] = [m.content for m in messages]
        steps = [("list_manual_causes", {}), ("check_readings", {}), ("cause_details", {"cause_number": 1}),
                 ("ask_technician", {"question": "Is there dust on the intake?"})]
        return [steps[len(seen)]]

    t = agent.run(db, "PL-CR01", obs(ambient_temp_c=30), "it stops sometimes", llm=Scripted(policy=policy))
    text = "\n".join(shown)
    assert "cause:" not in text and "ev:" not in text and "key:" not in text and "as information about the fault" in text
    leaks = [(p.pattern, s) for s in t["trace"] for p in FORBIDDEN if p.search(s)]
    assert not leaks and len(t["trace"]) == 4, (leaks, t["trace"])


def test_api_round_trip_through_the_agent_is_plain(clients, monkeypatch):
    import test_api
    from core.perception import vlm
    from test_api import call
    test_api.shown.clear()

    def policy(messages):
        seen = results(messages)
        if not seen:
            return [("list_manual_causes", {})]
        if any(t.startswith("Refused for now") for t in seen):
            n = int(next(t for t in seen if t.startswith("Refused for now")).split("Request reading ")[1].split(" ")[0])
            return [("request_reading", {"reading_number": n})]
        if "Technician answered" not in messages[1].content:
            return [("ask_technician", {"question": "Does the hoist shudder when it starts to lift?"})]
        return [("propose_cause", {"cause_number": number(messages, "Brake not releasing"), "reason": "Shudder fits."})]

    monkeypatch.setattr(vlm, "enabled", lambda: True)
    monkeypatch.setattr(vlm, "ask_text", lambda p, max_tokens=8: "not json")  # word reading and wording fall back
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=policy))
    tech = clients["tech1"]
    body = {"asset_id": "CR-01", "text": "strange smell"}
    _, b = call(tech, "POST", "/api/triage", json=body)
    assert b["view"]["question"]["choices"] == ["Yes", "No", "Not sure"] and b["view"]["steps"]
    answers = [{"q": b["refs"]["question"]["follow_up"], "a": "Yes"}]
    _, b = call(tech, "POST", "/api/triage", json={**body, "answers": answers})
    assert b["refs"]["stage"] == "narrowing" and b["refs"]["question"]["key"] == "brake_status"
    _, b = call(tech, "POST", "/api/triage", json={**body, "answers": answers,
                                                   "readings": [{"key": "brake_status", "value": "mismatch"}]})
    assert b["refs"]["stage"] == "ready" and b["refs"]["fault_code"] == "C01"
    assert "check the brake release signal" in b["view"]["guidance"]
    leaks = [(p.pattern, x) for x in test_api.shown for p in FORBIDDEN if p.search(x)]
    assert not leaks, leaks
