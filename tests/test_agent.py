import re
"""Agent (spec §16): the model chooses each step with tool calls; the knowledge graph only gates proposed causes."""
from typing import Any, Callable

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from core.agent import triage_agent as agent
from core.graph import repository as repo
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
        if any(t.startswith("Not accepted yet") for t in seen):   # advice: this model takes it and asks for the reading
            n = int(next(t for t in seen if t.startswith("Not accepted yet")).split("(reading ")[1].split(")")[0])
            if not any(t.startswith("Plan kept") for t in seen):   # a reading is requested only as part of a plan
                return [("make_plan", {"causes": [number(messages, "Brake not releasing")], "readings": [n],
                                       "why": "The brake signal shows whether the brake follows the command."})]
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
        if any(t.startswith("Not accepted yet") for t in seen):   # advice: this model takes it and asks for the reading
            n = int(next(t for t in seen if t.startswith("Not accepted yet")).split("(reading ")[1].split(")")[0])
            if not any(t.startswith("Plan kept") for t in seen):   # a reading is requested only as part of a plan
                return [("make_plan", {"causes": [number(messages, "Brake not releasing")], "readings": [n],
                                       "why": "The brake signal shows whether the brake follows the command."})]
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


def test_unlisted_symptom_is_kept_and_joins_the_manual_only_when_the_manager_says_so(clients, monkeypatch):
    """Spec §17: words are saved with the incident, shown in the report, and the manager decides on the manual."""
    import test_api
    from core.perception import vlm
    from test_api import call
    test_api.shown.clear()
    tech, rev = clients["tech1"], clients["rev1"]
    said = "a loud bang from the trolley rail when it changes direction"
    _, b = call(tech, "POST", "/api/incidents", json={
        "asset_id": "CR-01", "fault_code": "OTHER", "symptom": said,
        "answers": [{"q": "Does it happen with an empty spreader too?", "a": "yes, every time"}]})
    iid = b["refs"]["incident_id"]
    assert call(tech, "POST", f"/api/incidents/{iid}/observations", json={"key": "load_pct", "value": 50})[0] == 200
    assert call(tech, "POST", f"/api/incidents/{iid}/actions", json={"action_text": "Re-seated the trolley rail clamp"})[0] == 200
    code, b = call(tech, "POST", f"/api/incidents/{iid}/outcome", json={
        "result": "success", "root_cause_confirmed": True, "reported_cause_text": "Loose trolley rail clamp",
        "after": [{"key": "load_pct", "value": 50}]})
    assert code == 200, b
    report = tech.get(tech.get(f"/api/incidents/{iid}/report").json()["refs"]["url"]).text
    assert said in report and "Answered: yes, every time" in report
    assert "Out of service" in report and "min" in report and "Reviewed by (records manager)" in report
    assert "Homil Inc." in report and "fictional company" in report and "<svg" in report
    assert call(rev, "POST", f"/api/incidents/{iid}/promote", json={})[0] == 200

    # the manager sees what was reported and decides; the technician cannot
    assert call(tech, "GET", "/api/manual/pending")[0] == 403
    _, b = call(rev, "GET", "/api/manual/pending")
    item, cid = b["view"]["items"][0], b["refs"]["causes"][0]
    assert item["cause"] == "Loose trolley rail clamp" and item["reported"] == [said]
    assert item["repairs"] == ["Re-seated the trolley rail clamp"]

    listed = []
    def policy(messages):
        seen = results(messages)
        listed[:] = seen
        if not seen:
            return [("list_manual_causes", {})]
        if "Loose trolley rail clamp" not in seen[0]:
            return [("not_in_manual", {"reason": "nothing fits"})]
        if len(seen) == 1:
            return [("past_verified_repairs", {"cause_number": number(messages, "Loose trolley rail clamp")})]
        return [("propose_cause", {"cause_number": number(messages, "Loose trolley rail clamp"), "reason": "bang"})]
    monkeypatch.setattr(vlm, "enabled", lambda: True)
    monkeypatch.setattr(vlm, "ask_text", lambda p, max_tokens=8: "not json")
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=policy))
    ask = {"asset_id": "CR-01", "text": "banging noise at the trolley"}
    assert call(tech, "POST", "/api/triage", json=ask)[1]["refs"]["stage"] == "unknown"   # not in the manual yet

    assert call(rev, "POST", f"/api/manual/causes/{cid}", json={"decision": "add"})[0] == 422  # part and signs needed
    code, b = call(rev, "POST", f"/api/manual/causes/{cid}", json={
        "decision": "add", "part": "Trolley rail", "signs": "Loud bang from the trolley rail when changing direction.",
        "steps": ["Inspect the rail clamps", "Re-seat and torque the loose clamp"],
        "safety_checks": ["Trolley parked and isolated"]})
    assert code == 200 and "Added to the manual" in b["view"]["message"]
    assert call(rev, "POST", f"/api/manual/causes/{cid}", json={"decision": "reject"})[0] == 409  # decided once

    _, b = call(tech, "POST", "/api/triage", json=ask)                                    # now the agent can use it
    assert b["refs"]["stage"] == "likely" and "loose trolley rail clamp" in b["view"]["headline"].lower()
    assert "inspect the rail clamps" in b["view"]["guidance"].lower()
    assert f"The technician then described it as: {said}" in listed[1]                    # past words reach the agent
    added = next(l for l in listed[0].splitlines() if "Loose trolley rail clamp" in l)
    assert added.endswith("Source: added from site experience.")                          # never passed off as manual text
    assert sum("Source: added" in l for l in listed[0].splitlines()) == 1
    leaks = [(p.pattern, x) for x in test_api.shown for p in FORBIDDEN if p.search(x)]
    assert not leaks, leaks


def _unknown_incident(tech, rev, said, cause, repair, call):
    _, b = call(tech, "POST", "/api/incidents", json={"asset_id": "CR-01", "fault_code": "OTHER", "symptom": said})
    iid = b["refs"]["incident_id"]
    assert call(tech, "POST", f"/api/incidents/{iid}/observations", json={"key": "load_pct", "value": 50})[0] == 200
    assert call(tech, "POST", f"/api/incidents/{iid}/actions", json={"action_text": repair})[0] == 200
    code, b = call(tech, "POST", f"/api/incidents/{iid}/outcome", json={
        "result": "success", "root_cause_confirmed": True, "reported_cause_text": cause,
        "after": [{"key": "load_pct", "value": 50}]})
    assert code == 200, b
    assert call(rev, "POST", f"/api/incidents/{iid}/promote", json={})[0] == 200
    return iid


def test_words_are_refined_into_symptoms_that_connect_incidents_and_split_causes_can_be_merged(clients, monkeypatch):
    import test_api
    from core.perception import vlm
    from test_api import call
    test_api.shown.clear()
    tech, rev = clients["tech1"], clients["rev1"]

    def text_model(p, max_tokens=8):
        if "Known symptoms:" in p:                       # refining the technician's words at report time
            return '{"same": [1], "new": []}' if "1. Loud bang" in p else \
                '{"same": [], "new": ["loud bang from the trolley rail on direction change"]}'
        if "means the same cause" in p:                  # is this reported cause the same as an existing one?
            n = next((l.split(".")[0] for l in p.splitlines() if l.endswith(". Loose trolley rail clamp")), None)
            return n or "none"
        return "not json"
    monkeypatch.setattr(vlm, "enabled", lambda: True)
    monkeypatch.setattr(vlm, "ask_text", text_model)
    monkeypatch.setattr(vlm, "chat_model", lambda: None)

    iid = _unknown_incident(tech, rev, "there was this huge BANG at the trolley when it turned back",
                            "Loose trolley rail clamp", "Re-seated the trolley rail clamp", call)
    report = tech.get(tech.get(f"/api/incidents/{iid}/report").json()["refs"]["url"]).text
    assert "Symptoms: Loud bang from the trolley rail on direction change" in report      # refined
    assert "huge BANG at the trolley" in report                                           # and as said
    # a second technician words both the symptom and the cause differently
    _unknown_incident(tech, rev, "trolley rail bangs every time it reverses", "Rail holding clamp came loose",
                      "Tightened the rail clamp", call)

    _, b = call(rev, "GET", "/api/manual/pending")
    items = {i["cause"]: n for n, i in enumerate(b["view"]["items"])}
    n = items["Rail holding clamp came loose"]
    assert b["view"]["items"][n]["looks_the_same_as"] == "Loose trolley rail clamp"       # model points, manager decides
    split, keep = b["refs"]["causes"][n], b["refs"]["causes"][items["Loose trolley rail clamp"]]
    assert call(rev, "POST", f"/api/manual/causes/{split}", json={"decision": "same"})[0] == 422
    code, b = call(rev, "POST", f"/api/manual/causes/{split}", json={"decision": "same", "same_as": keep})
    assert code == 200 and "Merged" in b["view"]["message"]
    _, b = call(rev, "GET", "/api/manual/pending")
    assert [i["cause"] for i in b["view"]["items"]] == ["Loose trolley rail clamp"]
    assert b["view"]["items"][0]["cases"] == "2 verified case(s)" and len(b["view"]["items"][0]["repairs"]) == 2
    assert call(rev, "POST", f"/api/manual/causes/{keep}", json={
        "decision": "add", "part": "Trolley rail", "signs": "Loud bang from the rail on direction change."})[0] == 200

    # the agent: one symptom node, two incidents, one cause
    seen = []
    def policy(messages):
        seen[:] = results(messages)
        return [("symptoms_seen_before", {})] if not seen else [("ask_technician", {"question": "Is it at the rail?"})]
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=policy))
    call(tech, "POST", "/api/triage", json={"asset_id": "CR-01", "text": "bang"})
    assert seen[0].startswith("- Loud bang from the trolley rail on direction change: cause ")
    assert "(Loose trolley rail clamp), 2 verified incident(s)" in seen[0] and "sym:" not in seen[0]
    leaks = [(p.pattern, x) for x in test_api.shown for p in FORBIDDEN if p.search(x)]
    assert not leaks, leaks


def test_notes_during_the_incident_feed_the_report_and_after_repair_symptoms_stay_apart(clients, monkeypatch):
    import test_api
    from core.perception import vlm
    from test_api import call
    test_api.shown.clear()
    tech = clients["tech1"]
    prompts = []

    def text_model(p, max_tokens=8):
        if "Known symptoms:" not in p:
            return "not json"
        prompts.append(p)
        said = p.split("Technician's words:")[1]
        if "humming" in said:                                   # what was noticed after the repair
            return '{"same": [], "new": ["Faint humming from the cabinet after restart"]}'
        return '{"same": [], "new": ["Burnt smell near the cabinet", "Scorch mark on the fan connector"]}'
    monkeypatch.setattr(vlm, "enabled", lambda: True)
    monkeypatch.setattr(vlm, "ask_text", text_model)
    monkeypatch.setattr(vlm, "chat_model", lambda: None)

    _, b = call(tech, "POST", "/api/incidents", json={"asset_id": "CR-01", "fault_code": "OTHER",
                                                      "symptom": "smells burnt near the cabinet"})
    iid = b["refs"]["incident_id"]
    assert call(tech, "POST", f"/api/incidents/{iid}/notes", json={"text": "  "})[0] == 422
    _, b = call(tech, "POST", f"/api/incidents/{iid}/notes", json={"text": "opened it, scorch mark on the fan connector"})
    assert b["view"]["message"] == "Noted. It will be in the report."
    assert call(tech, "POST", f"/api/incidents/{iid}/observations", json={"key": "load_pct", "value": 50})[0] == 200
    assert call(tech, "POST", f"/api/incidents/{iid}/actions", json={"action_text": "Replaced the fan connector"})[0] == 200
    _, b = call(tech, "POST", f"/api/incidents/{iid}/notes", json={"text": "now a faint humming after restart"})
    assert "after the repair" in b["view"]["message"]
    # written late, but seen before the repair: the technician says so and it stays with the fault's symptoms
    _, b = call(tech, "POST", f"/api/incidents/{iid}/notes", json={
        "text": "forgot to say: the scorch smelled strongest at the connector", "seen_after_repair": False})
    assert b["view"]["message"] == "Noted. It will be in the report."
    assert call(tech, "POST", f"/api/incidents/{iid}/outcome", json={
        "result": "success", "root_cause_confirmed": True, "reported_cause_text": "Burnt fan connector",
        "after": [{"key": "load_pct", "value": 50}]})[0] == 200
    assert call(tech, "POST", f"/api/incidents/{iid}/notes", json={"text": "one more thing"})[0] == 409  # finished

    report = tech.get(tech.get(f"/api/incidents/{iid}/report").json()["refs"]["url"]).text
    assert "Symptoms: Burnt smell near the cabinet; Scorch mark on the fan connector" in report
    assert "Noticed after the repair: Faint humming from the cabinet after restart" in report
    assert "opened it, scorch mark on the fan connector" in report and "now a faint humming after restart" in report
    # before and after were refined apart: the humming was never mixed into the fault's own symptoms
    assert len(prompts) == 2 and "humming" not in prompts[0] and "strongest at the connector" in prompts[0] and "scorch" not in prompts[1].split("Technician's words:")[1]
    leaks = [(p.pattern, x) for x in test_api.shown for p in FORBIDDEN if p.search(x)]
    assert not leaks, leaks


def test_a_symptom_noticed_after_the_repair_holds_the_knowledge_for_review_and_warns_the_next_technician(db):
    from core import presenter
    from core.experience import service as exp
    from core.incident import service as svc
    from test_experience_loop import FAN, REV, TECH, Clock, fan_incident
    clock = Clock()
    iid = fan_incident(db, clock, verify=False)
    assert svc.add_note(db, TECH, iid, "new fan rattles a bit at low speed", now=clock()) is True
    svc.record_outcome(db, TECH, iid, "success", root_cause_confirmed=True, confirmed_cause_id=FAN,
                       after=[{"key": "cooling_fan_status", "value": "running"},
                              {"key": "heatsink_temp_c", "value": 60}], now=clock())
    svc.record_symptoms(db, iid, ask=lambda p: '{"same": [], "new": ["Fan rattles at low speed"]}', now=clock())
    p = exp.promote(db, REV, iid, now=clock())
    assert p["status"] == "PENDING_REVIEW"            # "it worked" is not reused until a person looks at it
    assert "K6" in db.query("MATCH (x:Experience) RETURN x.flags AS f")[0]["f"]

    seen = []
    def policy(messages):
        seen[:] = results(messages)
        if not seen:
            return [("list_manual_causes", {})]
        if len(seen) == 1:
            return [("past_verified_repairs", {"cause_number": number(messages, "Cooling fan failure")})]
        return [("propose_cause", {"cause_number": number(messages, "Cooling fan failure"), "reason": "fan stopped"})]
    t = agent.run(db, "PL-CR01", obs(cooling_fan_status="stopped"), "tripped again", llm=Scripted(policy=policy))
    assert "After the repair they noticed: Fan rattles at low speed" in seen[1]
    view = presenter.triage(t, obs(cooling_fan_status="stopped"), presenter.labels(db))
    assert "After this repair, technicians have noticed: fan rattles at low speed." in view["guidance"]


def test_knowledge_already_in_use_goes_back_to_review_when_a_repeat_shows_an_after_repair_symptom(db):
    from core.experience import service as exp
    from core.incident import service as svc
    from test_experience_loop import FAN, REV, TECH, Clock, fan_incident
    clock = Clock()
    assert exp.promote(db, REV, fan_incident(db, clock), now=clock())["status"] == "VERIFIED_ACTIVE"
    iid = fan_incident(db, clock, asset="CR-02", verify=False)          # same repair again, on another crane
    svc.add_note(db, TECH, iid, "new fan rattles a bit at low speed", now=clock())
    svc.record_outcome(db, TECH, iid, "success", root_cause_confirmed=True, confirmed_cause_id=FAN,
                       after=[{"key": "cooling_fan_status", "value": "running"},
                              {"key": "heatsink_temp_c", "value": 60}], now=clock())
    svc.record_symptoms(db, iid, ask=lambda p: '{"same": [], "new": ["Fan rattles at low speed"]}', now=clock())
    assert exp.promote(db, REV, iid, now=clock())["created"] is False   # counted on the existing record...
    x = db.query("MATCH (x:Experience) RETURN x.status AS s, x.support_count AS n, x.flags AS f")
    assert len(x) == 1 and x[0]["n"] == 2 and x[0]["s"] == "PENDING_REVIEW" and "K6" in x[0]["f"]  # ...and held
    xid = db.query("MATCH (x:Experience) RETURN x.id AS id")[0]["id"]
    assert exp.review(db, REV, xid, "activate") == "VERIFIED_ACTIVE"

    def repeat(asset, note, refined):
        clock(minutes=60 * 24 * 40)  # later than the 30-day repeat window, so this is not a comeback of the fault
        i = fan_incident(db, clock, asset=asset, verify=False)
        svc.add_note(db, TECH, i, note, now=clock())
        svc.record_outcome(db, TECH, i, "success", root_cause_confirmed=True, confirmed_cause_id=FAN,
                           after=[{"key": "cooling_fan_status", "value": "running"},
                                  {"key": "heatsink_temp_c", "value": 60}], now=clock())
        svc.record_symptoms(db, i, ask=lambda p: refined, now=clock())
        exp.promote(db, REV, i, now=clock())
        return repo.get(db, "Experience", xid)["status"]
    # the same after-effect the manager already approved: stays in use
    assert repeat("CR-02", "rattles at low speed again", '{"same": [1], "new": []}') == "VERIFIED_ACTIVE"
    # a different after-effect: back to review
    assert repeat("CR-01", "cabinet door now vibrates", '{"same": [], "new": ["Cabinet door vibrates"]}') == "PENDING_REVIEW"


def test_the_agent_says_itself_which_word_it_does_not_know(db):
    """No separate read and no fixed answer format: the agent calls a tool for a word it does not know."""
    def policy(messages):
        said = [m.content for m in messages if m.type == "tool"]
        return [[("unknown_word", {"word": "invented"})], [("unknown_word", {"word": "wotsit"})],
                [("ask_technician", {"question": "What do you mean by 'wotsit'"})]][len(said)]   # any form of question
    t = agent.run(db, "PL-CR01", {}, "the wotsit by the hoist is gubbed", llm=Scripted(policy=policy))
    assert t["unsure"] == ["wotsit"]                                    # only a word the technician really used
    assert any("Not sure what 'wotsit' means" in step for step in t["trace"])
    assert t["question"]["text"] == "What do you mean by 'wotsit'"


def test_the_technician_can_ask_a_question_of_their_own_and_the_diagnosis_goes_on(db):
    """Their question is answered from what was looked up, shown apart from the diagnosis, and not counted."""
    from core import presenter
    seen = []

    def policy(messages):
        seen[:] = results(messages)
        steps = [("answer_technician", {"answer": "Too early."}), ("list_manual_causes", {}),
                 ("answer_technician", {"answer": "The brake reading shows whether the brake drags, which fits the smell."}),
                 ("ask_technician", {"question": "Does the hoist shudder when it starts to lift?"})]
        return [steps[len(seen)]]
    words = "there is a strange smell near the hoist"
    t = agent.run(db, "PL-CR01", {}, words, [{"q": agent.ASKS, "a": "why do you want the brake reading?"}],
                  llm=Scripted(policy=policy))
    assert seen[0].startswith("Refused: look the matter up")                 # no answer before looking
    assert t["said"].startswith("The brake reading shows") and t["question"]["text"].endswith("lift?")
    assert t["memory"]["turns"] == 0                                           # their own question is not counted
    view = presenter.triage(t, {}, presenter.labels(db))
    assert view["answer"] == t["said"] and "Answered the technician's question" in " ".join(view["steps"])
    t = agent.run(db, "PL-CR01", {}, words, llm=Scripted(policy=lambda m: [
        ("answer_technician", {"answer": "Nobody asked, but here is an answer anyway."})] if not results(m) else [
        ("ask_technician", {"question": "Does the hoist shudder when it starts to lift?"})]))
    assert not t["said"]                                                       # nothing asked: nothing answered


def test_where_the_manual_has_nothing_the_assistant_may_give_its_own_reasoning_marked_as_such(db):
    from core import presenter

    def policy(messages):
        return [("list_manual_causes", {})] if not results(messages) else [("not_in_manual", {
            "reason": "No cause covers the seat heater.",
            "hypothesis": "The seat heater is fed from the cabin supply {x}, so a tripped cabin breaker could be behind it."})]
    t = agent.run(db, "PL-CR01", {}, "the heater in the operator's seat does not get warm", llm=Scripted(policy=policy))
    assert t["stage"] == "unknown" and "{" not in t["hypothesis"]
    view = presenter.triage(t, {}, presenter.labels(db))
    assert "The assistant's own reasoning, not from the manual: The seat heater is fed" in view["guidance"]
    assert "do not repair on it" in view["guidance"] and view["headline"].startswith("This does not match anything")


def test_symptoms_said_in_the_technicians_own_words_count_like_a_reading_that_was_requested(db):
    """One symptom graph: words the model understands are matched by meaning to a reading's value or to a sign."""
    words = "hot smell at the hoist, the brake light says one thing and the brake does another"

    def steps(*calls):  # one scripted call per model reply; a callable gets the messages
        it = iter(calls)
        return Scripted(policy=lambda messages: [(lambda c: c(messages) if callable(c) else c)(next(it))])

    def brake(their_words, value="mismatch"):
        return ("heard_symptom", {"symptom": "Brake", "value": value, "their_words": their_words})

    readings = {}
    t = agent.run(db, "PL-CR01", readings, words, llm=steps(
        ("check_readings", {}),
        brake("the brake signal is broken"),                                  # not what they said: refused
        brake("the brake light says one thing and the brake does another"),   # alone it would settle the cause
        ("ask_technician", {"question": "Do you mean the brake does not follow the command?"})))
    assert t["stage"] == "narrowing" and "brake_status" not in readings and not t["heard"]
    assert any("that alone would settle the cause" in step for step in t["trace"])
    # they were asked, in the model's own words, and their answer is what records it
    history = [{"q": t["question"]["text"], "a": "yes that is it"}]
    t = agent.run(db, "PL-CR01", readings, words, history, memory=t["memory"], llm=steps(
        brake("yes that is it"), ("list_manual_causes", {}),
        lambda m: ("propose_cause", {"cause_number": number(m, "Brake not releasing"), "reason": "Signal and command differ."})))
    assert t["stage"] == "ready" and t["cause"]["title"] == "Brake not releasing"
    assert t["heard"] == [{"key": "brake_status", "value": "mismatch", "heard": True}]   # marked: from words, not measured
    assert readings["brake_status"]["value"] == "mismatch"
    # they say it is not what they meant, in their own words: corrected, and it uses up no question
    said = [{"q": agent.ASKS, "a": "No, the brake is fine. That is not what I meant."}]
    t = agent.run(db, "PL-CR01", readings, words, said, llm=steps(
        brake("that is not what i meant", ""), ("ask_technician", {"question": "Does it shudder when it starts to lift?"})))
    assert t["unheard"] == ["brake_status"] and "brake_status" not in readings and t["stage"] == "narrowing"
    # a sign that is seen or heard is taken the same way, stays in the conversation, and uses up no question
    probe = agent.Session(db, "PL-CR01", {}, words, [], None)
    t = agent.run(db, "PL-CR01", {}, words, llm=steps(
        ("related_causes", {}),
        ("heard_symptom", {"symptom": str(probe.number(probe.sign_list[0])), "value": "seen", "their_words": "hot smell at the hoist"}),
        ("ask_technician", {"question": "Does it shudder when it starts to lift?"})))
    assert len(t["noted"]) == 1 and t["noted"][0]["a"] == "seen" and t["noted"][0]["q"].startswith(agent.NOTED)
    again = agent.Session(db, "PL-CR01", {}, words, t["noted"], None)
    assert list(again.noted.values()) == [True]


def test_harness_checks_the_plan_the_meaning_and_the_sentence_against_the_graph(db):
    """G2: a plan is checked against the graph; G1: a second read of the technician's own words; G6: a sentence the
    agent writes is checked against the manual's facts. The model judges; the checks only compare."""
    words = "there is a strange smell near the hoist"

    def steps(*calls):
        it = iter(calls)
        return Scripted(policy=lambda m: [(lambda c: c(m) if callable(c) else c)(next(it))])

    probe = agent.Session(db, "PL-CR01", {}, words, [], None)
    brake = next(i for i, r in enumerate(probe.open_readings, 1) if r["key"] == "brake_status")
    cause = lambda m: number(m, "Brake not releasing")                                  # noqa: E731

    # a reading may be requested without a plan first (the model decides its own order); it joins the plan
    t = agent.run(db, "PL-CR01", {}, words, llm=steps(
        ("list_manual_causes", {}), ("request_reading", {"reading_number": brake})))
    assert t["question"]["key"] == "brake_status" and t["memory"]["state"]["plan"] is None

    # G6: the sentence names a value the manual does not have: written again, then the plain wording is used
    verdicts = []

    def judge(prompt, name, description, properties):
        if name != "verdict":  # the read of what the words are about is another check
            return None
        verdicts.append(prompt)
        return {"fits": False, "problem": "it names 90 percent, which the manual does not give"}
    ask = ("request_reading", {"reading_number": brake, "question": "Is the brake at 90 percent?"})
    t = agent.run(db, "PL-CR01", {}, words, memory={"state": t["memory"]["state"]}, judge=judge,
                  llm=steps(ask, ask))
    assert "Possible results:" in verdicts[0] and not t["question"].get("ask")
    assert any("plain wording was used" in step for step in t["trace"])

    # G1: the second read means something else: not recorded, the technician is asked; their answer decides
    said = "the brake light says one thing and the brake does another"
    other = lambda prompt, name, description, properties: {"number": 0}             # noqa: E731
    readings = {}
    t = agent.run(db, "PL-CR01", readings, said, judge=other, llm=steps(
        ("check_readings", {}),
        ("heard_symptom", {"symptom": "Brake", "value": "mismatch", "their_words": said}),
        ("ask_technician", {"question": "Do you mean the brake does not follow the command?"})))
    assert "brake_status" not in readings and any("understood them differently" in step for step in t["trace"])
    # asking is not enough: the second read looks again at their answer, and only agreement records it
    history = [{"q": t["question"]["text"], "a": "yes it does not follow"}]
    again = steps(("heard_symptom", {"symptom": "Brake", "value": "mismatch", "their_words": "yes it does not follow"}),
                  ("ask_technician", {"question": "Does it shudder?"}))
    t2 = agent.run(db, "PL-CR01", readings, said, history, memory={"state": t["memory"]["state"]}, judge=other, llm=again)
    assert "brake_status" not in readings
    agree = lambda prompt, name, description, properties: {                          # noqa: E731
        "number": next(int(ln.split(".")[0]) for ln in prompt.splitlines() if ln.endswith("Brake: mismatch"))}
    t2 = agent.run(db, "PL-CR01", readings, said, history, memory={"state": t["memory"]["state"]}, judge=agree,
                   llm=steps(("heard_symptom", {"symptom": "Brake", "value": "mismatch", "their_words": "yes it does not follow"}),
                             ("ask_technician", {"question": "Does it shudder?"})))
    assert readings["brake_status"]["value"] == "mismatch"

    # the check itself cannot be done (server down, no answer in the tool's fields): the technician is asked, and a
    # question the agent wrote is replaced by the plain wording; nothing goes through unchecked
    down = lambda prompt, name, description, properties: None                        # noqa: E731
    readings = {}
    t = agent.run(db, "PL-CR01", readings, said, judge=down, llm=steps(
        ("heard_symptom", {"symptom": "Brake", "value": "mismatch", "their_words": said}),
        ("ask_technician", {"question": "Do you mean the brake does not follow the command?"})))
    assert "brake_status" not in readings and any("could not be done; they are asked" in s for s in t["trace"])


def test_words_that_could_mean_two_things_keep_both_open_and_asking_about_them_is_not_counted(db):
    """G1 on the first understanding: a separate read lists what the words could be about; while it is more than one
    thing, a plan leaving one out is refused, and a question about what they meant does not use up a question."""
    words = "the lift will not go"
    probe = agent.Session(db, "PL-CR01", {}, words, [], None)
    parts = sorted({m["component"] for m in probe.matrix.values() if m["component"]})
    on = {p: probe.order.index(next(c for c in probe.order if probe.matrix[c]["component"] == p)) + 1 for p in parts[:2]}
    reads = []

    def two(prompt, name, description, properties):  # the separate read: two different things, then one
        reads.append(name)
        return {"meanings": [[1], [2]]} if name == "meanings" else None

    def steps(*calls):
        it = iter(calls)
        return Scripted(policy=lambda m: [next(it)])

    plan_one = ("make_plan", {"causes": [on[parts[0]]], "readings": [], "why": "it fits"})
    t = agent.run(db, "PL-CR01", {}, words, judge=two, llm=steps(
        ("list_manual_causes", {}), plan_one, ("ask_technician", {"question": "Is it the one people ride in?"})))
    assert "meanings" in reads and t["memory"]["turns"] == 0           # the question about their meaning is free
    assert t["memory"]["state"]["clarified"] == 1 and not t["memory"]["state"]["plan"]
    assert any("more than one thing" in step for step in t["trace"])

    # an answer that does not tell them apart: both stay open, the plan is still refused
    history = [{"q": t["question"]["text"], "a": "dunno"}]
    llm = steps(plan_one, ("ask_technician", {"question": "Does it hum?"}))
    t2 = agent.run(db, "PL-CR01", {}, words, history, judge=two, llm=llm, memory={"state": t["memory"]["state"], "turns": 0})
    assert not t2["memory"]["state"]["plan"]

    # their answer makes it clear: one thing, the plan goes through, and questions count again
    one = lambda prompt, name, description, properties: {"meanings": [[1]]}   # noqa: E731
    t3 = agent.run(db, "PL-CR01", {}, words, history, judge=one, llm=steps(
        plan_one, ("ask_technician", {"question": "Does it shudder?"})), memory={"state": t["memory"]["state"], "turns": 0})
    assert t3["memory"]["state"]["plan"] and t3["memory"]["turns"] == 1
    assert any("made clear" in step for step in t3["trace"])

    # free questions about their meaning are capped; after that they count like any other
    capped = {**t["memory"]["state"], "clarified": agent.MAX_CLARIFY}
    t4 = agent.run(db, "PL-CR01", {}, words, history, judge=two, llm=steps(
        ("ask_technician", {"question": "Which one?"})), memory={"state": capped, "turns": 0})
    assert t4["memory"]["turns"] == 1


def test_giving_up_is_refused_while_a_reading_can_still_check_and_accepted_once_they_cannot_take_it(db):
    """Not among the causes looked at is not "not in the manual": while a reading could still check a cause that
    fits, giving up is refused however often it is declared (fail-closed); once the technician says they cannot take
    it, it is accepted. A pending reading never blocks a question of its own."""
    words = "there is a strange smell near the hoist"
    probe = agent.Session(db, "PL-CR01", {}, words, [], None)
    brake = next(i for i, r in enumerate(probe.open_readings, 1) if r["key"] == "brake_status")

    def steps(*calls):
        it = iter(calls)
        return Scripted(policy=lambda m: [(lambda c: c(m) if callable(c) else c)(next(it))])
    cause = lambda m: number(m, "Brake not releasing")                                   # noqa: E731
    seen = []
    t = agent.run(db, "PL-CR01", {}, words, llm=steps(
        ("list_manual_causes", {}),
        lambda m: ("make_plan", {"causes": [cause(m)], "readings": [brake], "why": "the brake signal shows it"}),
        ("not_in_manual", {"reason": "nothing fits"}),
        lambda m: seen.append(results(m)[-1]) or ("not_in_manual", {"reason": "the smell is from the paint shop"}),
        lambda m: seen.append(results(m)[-1]) or ("request_reading", {"reading_number": brake})))
    assert len(seen) == 2 and all(x.startswith("Not accepted yet: not ruled out yet") for x in seen)
    assert "Brake not releasing" in seen[0] and t["stage"] == "narrowing" and t["question"]["key"] == "brake_status"
    # every reading still owed is answered "can't get to it now": then giving up is accepted
    give_up = Scripted(policy=lambda m: [("not_in_manual", {"reason": "the smell is from the paint shop"})]
                       if not results(m) else [("request_reading", {"reading_number": int(
                           results(m)[-1].split("(reading ")[1].split(")")[0])})])
    history = []
    for _ in range(len(probe.open_readings)):
        if t["stage"] != "narrowing":
            break
        history.append({"q": t["question"].get("label", "?"), "a": "can't get to it now"})
        t = agent.run(db, "PL-CR01", {}, words, history, memory=t["memory"], llm=give_up)
    assert t["stage"] == "unknown" and len(t["memory"]["state"]["in_words"]) == len(history)
    t = agent.run(db, "PL-CR01", {}, words, llm=steps(
        ("list_manual_causes", {}),
        lambda m: ("propose_cause", {"cause_number": cause(m), "reason": "smell"}),
        ("ask_technician", {"question": "Does it shudder?"})))
    assert t["stage"] == "narrowing" and t["question"]["text"] == "Does it shudder?"


def test_what_was_understood_from_words_never_rules_a_cause_out_or_replaces_a_measurement(db):
    probe = agent.Session(db, "PL-CR01", {}, "", [], None)
    cid = next(c for c in probe.order if probe.matrix[c]["title"] == "Brake not releasing")
    normal = repo.observation_keys(db)["brake_status"]["value"]
    measured = agent.Session(db, "PL-CR01", obs(brake_status=normal), "", [], None)
    heard = agent.Session(db, "PL-CR01", {"brake_status": {"value": normal, "status": "CONFIRMED", "heard": True}},
                          "", [], None)
    assert measured.refuted(cid) and not heard.refuted(cid)
    words = "the brake follows the command fine"
    t = agent.run(db, "PL-CR01", obs(brake_status="mismatch"), words, llm=Scripted(policy=lambda m: [
        ("heard_symptom", {"symptom": "Brake", "value": normal, "their_words": words})] if not results(m) else
        [("ask_technician", {"question": "Does it shudder?"})]))
    assert t["trace"] and not t["heard"]       # refused: a person's reading stands


def test_a_reading_of_their_words_is_asked_about_once_then_left_out(db):
    said = "the brake light says one thing and the brake does another"
    other = lambda prompt, name, description, properties: {"number": 0}                # noqa: E731
    got = []
    llm = Scripted(policy=lambda m: [("heard_symptom", {"symptom": "Brake", "value": "mismatch", "their_words": said})]
                   if not results(m) else got.append(results(m)[-1]) or [("ask_technician", {"question": "Brake?"})])
    t = agent.run(db, "PL-CR01", {}, said, judge=other, llm=llm)
    history = [{"q": t["question"]["text"], "a": "dunno"}]
    t = agent.run(db, "PL-CR01", {}, said, history, judge=other, llm=llm,
                  memory={"state": t["memory"]["state"], "turns": t["memory"]["turns"]})
    assert got[0].startswith("Not recorded: a second") and got[1].startswith("Not recorded, and do not ask about it again")
    assert t["memory"]["turns"] == 1           # the first was about their meaning; the second counts


def test_without_a_model_answer_the_next_reading_comes_from_the_graph_and_the_plan_is_kept(db):
    words = "there is a strange smell near the hoist"
    probe = agent.Session(db, "PL-CR01", {}, words, [], None)
    brake = next(i for i, r in enumerate(probe.open_readings, 1) if r["key"] == "brake_status")
    calls = iter([("list_manual_causes", {}), None])

    def policy(m):
        c = next(calls)
        if c is None:
            raise TimeoutError
        return [c] if c[0] == "list_manual_causes" else c
    plan = {"causes": [c for c in probe.order if probe.matrix[c]["title"] in ("Brake not releasing", "Cooling fan failure")],
            "readings": ["brake_status"], "why": "x"}
    t = agent.run(db, "PL-CR01", {}, words, llm=Scripted(policy=policy), memory={"state": {"plan": plan}, "turns": 2})
    assert not t["agent"] and t["stage"] == "narrowing" and t["memory"]["state"]["plan"] == plan
    assert t["memory"]["turns"] == 3 and any("manual's links alone" in step for step in t["trace"])
    q = t["question"]["key"]                    # a reading that really splits the two planned causes
    assert probe.tells(q, plan["causes"]), q
    assert brake  # the reading list is unchanged


def test_g3_refuses_a_look_up_that_cannot_have_changed_and_leaves_a_repeated_proposal_to_the_model(db):
    """G3, checked against the conversation's state: the same look-up with nothing new known is refused; once a reading
    or an answer came in it is allowed; the same proposal again is the model's call, not replaced by the harness."""
    words = "there is a strange smell near the hoist"
    s = agent.Session(db, "PL-CR01", {}, words, [], None)
    tools = agent.build_tools(s)
    call = {"name": "list_manual_causes", "args": {}}
    assert agent._g3(s, call, tools) == (None, None)
    assert agent._g3(s, call, tools)[0].startswith("Already looked up")
    s.observations["brake_status"] = {"value": "mismatch", "status": "CONFIRMED"}    # something new is known
    assert agent._g3(s, call, tools) == (None, None)
    s.history.append({"q": "Does it shudder?", "a": "yes"})                          # a new answer
    assert agent._g3(s, call, tools) == (None, None)

    cid = next(c for c in s.order if s.matrix[c]["title"] == "Brake not releasing")
    del s.observations["brake_status"]
    n = next(i for i, r in enumerate(s.open_readings, 1) if r["key"] == "brake_status")
    s.state["owed"], s.asked_first = [cid, "brake_status"], [cid]
    propose = {"name": "propose_cause", "args": {"cause_number": s.order.index(cid) + 1, "reason": "x"}}
    assert n and agent._g3(s, propose, tools) == (None, None)   # the harness never takes the model's next step

    # in a run: the repeated look-up is refused and the model goes on; after an answer it is allowed again
    seen = []
    t = agent.run(db, "PL-CR01", {}, words, llm=Scripted(policy=lambda m: [("list_manual_causes", {})]
                  if len(results(m)) < 2 else
                  seen.append(results(m)[-1]) or [("ask_technician", {"question": "Does it shudder?"})]))
    assert seen[0].startswith("Already looked up") and t["stage"] == "narrowing"
    seen = []
    agent.run(db, "PL-CR01", {}, words, [{"q": "Does it shudder?", "a": "no"}], llm=Scripted(policy=lambda m: [
        ("list_manual_causes", {})] if not results(m) else seen.append(results(m)[-1]) or [
        ("ask_technician", {"question": "Is it hot?"})]), memory=t["memory"])
    assert not seen[0].startswith("Already looked up")


def test_each_turn_starts_from_where_the_diagnosis_stands_not_from_earlier_steps(db):
    """Earlier turns' raw steps are not replayed: the model gets the board worked out from the graph (causes still
    possible with how they stand, causes a person's reading ruled out and why, readings that tell them apart),
    with the numbers its tools take, and what a manager watching asked it to look at."""
    words = "the hoist brake will not let go"
    s = agent.Session(db, "PL-CR01", {}, words, [], None)
    brake = next(c for c in s.order if s.matrix[c]["title"] == "Brake not releasing")
    part = sorted({m["component"] for m in s.matrix.values() if m["component"]}).index(s.matrix[brake]["component"]) + 1
    first = []
    t = agent.run(db, "PL-CR01", {}, words, llm=Scripted(policy=lambda m: first.append(m) and [] or [
        ("causes_for_part", {"part_number": part})] if not results(m) else
        [("ask_technician", {"question": "Does the drum turn at all?"})]))
    board = t["memory"]["board"]
    assert "messages" not in t["memory"] and brake in [r["cause"] for r in board["remaining"]]
    assert "Still possible: no cause looked at yet." in first[0][-1].content
    later = []
    memory = {**t["memory"], "state": {**t["memory"]["state"], "pointed": "the part \"Hoist brake\""}}
    t = agent.run(db, "PL-CR01", {"brake_status": {"value": "match", "status": "CONFIRMED"}}, words,
                  [{"q": "Does the drum turn at all?", "a": "no"}], memory=memory,
                  llm=Scripted(policy=lambda m: later.append(m) and [] or [("ask_technician", {"question": "Hot?"})]))
    told = later[0][-1].content
    assert len(later[0]) == 2 and f"{s.order.index(brake) + 1}. " in told              # no earlier steps replayed
    assert 'look at the part "Hoist brake" first' in told
    out = {r["cause"]: r for r in t["memory"]["board"]["ruled_out"]}
    assert brake in out and out[brake]["reading"] and out[brake]["needs"]    # ruled out by the person's reading, and why
    assert agent._board_text(s, {**t["memory"]["board"], "pointed": None}).count("Ruled out by a reading") == 1


def test_the_agents_own_reading_of_their_words_is_searched_only_when_a_separate_read_agrees(db):
    words = "lift won't leave the bottom"
    other = lambda prompt, name, description, properties: (                         # noqa: E731
        {"follows": False, "other": "the personnel elevator"} if name == "reading" else None)
    seen = []
    t = agent.run(db, "PL-CR01", {}, words, judge=other, llm=Scripted(policy=lambda m: [
        ("related_causes", {"in_other_words": "the hoist will not lift the load"})] if not results(m) else
        seen.append(results(m)[-1]) or [("ask_technician", {"question": "Which lift do you mean?"})]))
    assert 'Your reading "the hoist will not lift the load" was not searched' in seen[0]
    assert "the personnel elevator" in seen[0] and t["memory"]["turns"] == 0      # asking what they meant is free
    # searches of their first words and of their answers are taken from in turn, the first words' best first
    a = {"causes": ["c1", "c2"], "signs": {"c1": "x"}, "symptoms": [], "nearest_signs": ["x"]}
    b = {"causes": ["c3", "c1"], "signs": {"c3": "y"}, "symptoms": [], "nearest_signs": ["y"]}
    assert agent._merge([a, None, b])["causes"] == ["c1", "c3", "c2"] and agent._merge([None]) is None


def searching(words="", log=None):
    """A model that first searches the graph with its own reading of their words, then asks."""
    def policy(m):
        if log is not None:
            log.append(" ".join(str(x.content) for x in m))
        return [("look_up", {"what": "causes for their words", "words": words})] if not results(m) else [
            ("ask", {"question": "Hum?"})]
    return Scripted(policy=policy)


def test_words_that_point_to_no_part_clearly_are_answered_by_choosing_the_part(db, monkeypatch):
    """The model searches with its own reading; when the closest causes are all about as close, the technician
    chooses the part from a list instead (the harness does not guess). A tapped choice is taken; typed words are
    read by the model, which may search again (the list is offered at most twice)."""
    words = "lift won't leave the bottom"
    probe = agent.Session(db, "PL-CR01", {}, words, [], None)
    flat = {c: 0.70 + i * 0.001 for i, c in enumerate(reversed(probe.order))}       # all within 0.10
    monkeypatch.setattr(agent.embed, "search", lambda db, text, model, k=6: {
        "causes": [], "signs": {}, "symptoms": [], "nearest_signs": [], "scores": flat})
    t = agent.run(db, "PL-CR01", {}, words, llm=searching("the elevator does not go up"))
    q = t["question"]
    assert q["text"] == agent.PICK and q["choices"][-1] == agent.NONE_OF_THESE and len(q["choices"]) <= agent.PARTS + 1
    assert t["memory"]["turns"] == 0              # which part they mean is not a question about the fault
    part = q["choices"][0]
    typed = [{"q": q["text"], "a": f"the {part.lower()}, yes"}]
    again = agent.run(db, "PL-CR01", {}, words, typed, llm=searching(f"{part}, not moving"), memory=t["memory"])
    assert again["question"]["text"] == agent.PICK and again["memory"]["state"]["part_picked"] is None
    third = agent.run(db, "PL-CR01", {}, words, typed + [{"q": agent.PICK, "a": "dunno"}], llm=searching("x"),
                      memory=again["memory"])
    assert third["question"]["text"] == "Hum?"                     # offered twice: the model goes on
    seen = []
    t = agent.run(db, "PL-CR01", {}, words, [{"q": q["text"], "a": part}], llm=searching(log=seen), memory=t["memory"])
    assert t["memory"]["state"]["part_picked"] == part and f"chose the part: {part}" in seen[0]
    assert t["question"]["text"] == "Hum?"
    # a clear search goes straight on
    clear = dict(flat, **{probe.order[0]: 0.95})
    monkeypatch.setattr(agent.embed, "search", lambda db, text, model, k=6: {
        "causes": [], "signs": {}, "symptoms": [], "nearest_signs": [], "scores": clear})
    assert agent.run(db, "PL-CR01", {}, words, llm=searching())["question"]["text"] == "Hum?"
    # nothing close at all: the same list, not an end
    far = {c: 0.30 + i * 0.05 for i, c in enumerate(probe.order)}                   # spread out, but all low
    monkeypatch.setattr(agent.embed, "search", lambda db, text, model, k=6: {
        "causes": [], "signs": {}, "symptoms": [], "nearest_signs": [], "scores": {c: min(v, 0.49) for c, v in far.items()}})
    assert agent.run(db, "PL-CR01", {}, words, llm=searching())["question"]["text"] == agent.PICK


def test_close_causes_on_different_parts_are_asked_about_even_above_the_minimum(db, monkeypatch):
    """'lift' on a quay crane: the closest causes are on the load path, the boom and the elevator, all about as close
    and above the minimum -> the technician chooses the part. Two close causes on the same part go straight on."""
    probe = agent.Session(db, "PL-CR01", {}, "x", [], None)
    by_part = {}
    for c in probe.order:
        by_part.setdefault(probe.matrix[c]["component"], []).append(c)
    ca, same = next(cs for cs in by_part.values() if len(cs) > 1)[:2]          # two causes on one part
    cb = next(cs[0] for p, cs in by_part.items() if p != probe.matrix[ca]["component"])

    def scores(top, second):
        monkeypatch.setattr(agent.embed, "search", lambda db, text, model, k=6: {
            "causes": [], "signs": {}, "symptoms": [], "nearest_signs": [],
            "scores": {**{c: 0.50 for c in probe.order}, top: 0.85, second: 0.85 - agent.SPREAD / 2}})
    scores(ca, cb)
    assert agent.run(db, "PL-CR01", {}, "the lift won't leave the bottom", llm=searching())["question"]["text"] == agent.PICK
    scores(ca, same)
    assert agent.run(db, "PL-CR01", {}, "the lift won't leave the bottom", llm=searching())["question"]["text"] == "Hum?"


def test_a_reading_answered_in_words_is_not_asked_for_again(db):
    """'pads look fine to me' to 'what is the lining thickness?': kept as said, and that reading is neither offered
    as the next split nor accepted from the model again. The question's sentence is the model's own, so which reading
    was asked is remembered when it is asked."""
    probe = agent.Session(db, "PL-CR01", {}, "x", [], None)
    n = probe.splitter(probe.order)
    r = probe.open_readings[n - 1]
    probe.finish("narrowing", question=r)                                  # asked this turn
    state = probe.state
    t = agent.run(db, "PL-CR01", {}, "x", [{"q": "How thick is it?", "a": "can't measure it now"}],
                  llm=Scripted(policy=lambda m: [("ask_technician", {"question": "Hum?"})]), memory={"state": state})
    kept = t["memory"]["state"]
    assert kept["in_words"] == {r["key"]: "can't measure it now"}
    s = agent.Session(db, "PL-CR01", {}, "x", [], None, state=kept)
    assert s.said_instead(r["key"]) == "can't measure it now" and n not in s.splits(s.order)


def test_a_cause_is_given_as_likely_only_after_they_say_they_cannot_take_the_reading(db):
    """Fail-closed: proposing the same cause again does not get past a reading that could still confirm or rule it
    out. Once the technician answers that they cannot take it, the same proposal is given as likely."""
    words, seen = "there is a strange smell near the hoist", []

    def policy(m):
        seen.extend(results(m)[-1:])
        if not results(m):
            return [("list_manual_causes", {})]
        last = results(m)[-1]
        if last.startswith("Not accepted yet") and sum(x.startswith("Not accepted yet") for x in results(m)) >= 2:
            return [("request_reading", {"reading_number": int(last.split("(reading ")[1].split(")")[0])})]
        return [("propose_cause", {"cause_number": number(m, "Brake not releasing"), "reason": "smell at the hoist"})]
    t, history = agent.run(db, "PL-CR01", {}, words, llm=Scripted(policy=policy)), []
    refusals = [x for x in seen if x.startswith("Not accepted yet")]
    assert len(refusals) == 2 and refusals[0] == refusals[1] and t["stage"] == "narrowing"   # the 2nd try is refused too
    for _ in range(len(t["memory"]["state"]["in_words"]) + 10):          # each reading that could still decide it
        if t["stage"] != "narrowing":
            break
        history.append({"q": t["question"].get("label", "?"), "a": "can't measure it now"})
        seen.clear()
        t = agent.run(db, "PL-CR01", {}, words, history, memory=t["memory"], llm=Scripted(policy=policy))
    assert t["stage"] == "likely" and t["cause"]["title"] == "Brake not releasing"


def test_a_number_reading_can_be_recorded_from_words_as_a_range_and_never_rules_a_cause_out(db):
    words = "pads look thick, they were changed last month"
    s = agent.Session(db, "PL-STS40", {}, words, [], None)
    tools = {t.name: t for t in agent.build_tools(s)}
    key = "brake_lining_mm"
    ranges = [r for r, _ in s.leaves_results(key)]
    assert ranges and all("mm" in r for r in ranges)
    assert tools["heard_symptom"].invoke({"symptom": "Hoist brake lining thickness", "value": "7",
                                          "their_words": "pads look thick"}).startswith("Refused: from words")
    got = tools["heard_symptom"].invoke({"symptom": "Hoist brake lining thickness", "value": ranges[-1],
                                         "their_words": "pads look thick"})
    assert got.startswith("Recorded from their words") and s.observations[key]["heard"]
    assert ranges[-1] in s.value(key) and not any(s.refuted(c) for c in s.order)


def test_a_value_given_in_words_to_its_own_reading_request_counts_as_measured(db):
    """'reads above 5 mm' in answer to 'what is the lining thickness?' is the reading they took: it is recorded as
    measured, can rule a cause out, and is not asked about again. The same words without that request stay heard."""
    said = "it reads thick, well above the limit"
    key = "brake_lining_mm"
    s = agent.Session(db, "PL-STS40", {}, "the hoist brake drags", [{"q": "How thick is it?", "a": said}], None)
    s.state["in_words"][key] = said
    tools = {t.name: t for t in agent.build_tools(s)}
    ranges = [r for r, _ in s.leaves_results(key)]
    got = tools["heard_symptom"].invoke({"symptom": "Hoist brake lining thickness", "value": ranges[-1],
                                         "their_words": "it reads thick"})
    assert got.startswith("Recorded from their words") and s.by_hand(key) and not s.said_instead(key)
    assert s.heard == [{"key": key, "value": s.observations[key]["value"], "heard": False}]
    plain_words = agent.Session(db, "PL-STS40", {}, "the hoist brake drags", [{"q": "Anything else?", "a": said}], None)
    tools = {t.name: t for t in agent.build_tools(plain_words)}
    tools["heard_symptom"].invoke({"symptom": "Hoist brake lining thickness", "value": ranges[-1],
                                   "their_words": "it reads thick"})
    assert plain_words.observations[key]["heard"] and not plain_words.by_hand(key)


def test_the_model_gives_its_own_answer_choices_for_an_either_or_question(db):
    t = agent.run(db, "PL-CR01", {}, "the hoist kicks out", llm=Scripted(policy=lambda m: [("ask_technician", {
        "question": "Does it kick out at once, or after a while?", "choices": ["At once", "After a while", "{x}"]})]))
    assert t["question"]["choices"] == ["At once", "After a while"]


def test_the_part_the_technician_chose_limits_the_causes_until_they_name_another(db):
    """Choosing the part is the technician's decision: from then on only that part's causes are open (a cause on
    another part cannot be proposed); naming another part in an answer moves to it."""
    probe = agent.Session(db, "PL-STS40", {}, "x", [], None)
    part, other = "Hoist brake", "Gantry brake"
    assert {part, other} <= set(probe.all_parts)
    s = agent.Session(db, "PL-STS40", {}, "x", [], None, state={"part_picked": part})
    assert {m["component"] for m in s.matrix.values()} == {part}
    foreign = next(c for c in probe.order if probe.matrix[c]["component"] == other)
    seen = []

    def policy(m):
        seen.extend(results(m)[-1:])
        return [("propose_cause", {"cause_number": 99, "reason": "dragging"})] if not seen else [
            ("ask_technician", {"question": "Is it the left one?"})]
    t = agent.run(db, "PL-STS40", {}, "the disc is dragging", [{"q": agent.PICK, "a": part}], llm=Scripted(policy=policy),
                  memory={"state": {"parts_offered": [part, other]}})
    assert t["memory"]["state"]["part_picked"] == part and seen[0].startswith("Refused: only causes from the manual")
    assert all(s.matrix[c]["component"] == part for c in s.order) and foreign not in s.matrix
    t = agent.run(db, "PL-STS40", {}, "the disc is dragging",
                  [{"q": agent.PICK, "a": part}, {"q": "Is it the left one?", "a": f"no, it's the {other.lower()}"}],
                  llm=Scripted(policy=lambda m: [("ask_technician", {"question": "Which side?"})]),
                  memory={"state": t["memory"]["state"]})
    assert t["memory"]["state"]["part_picked"] == part           # the harness reads nothing into their words
    said = []

    def moves(m):  # the model judges their answer is about the other part and records it, then asks
        said.extend(results(m)[-1:])
        return [("record", {"their_words": f"it's the {other.lower()}", "about": "part", "value": other})]             if not said else [("ask", {"question": "Which side?"})]
    t = agent.run(db, "PL-STS40", {}, "the disc is dragging",
                  [{"q": agent.PICK, "a": part}, {"q": "Is it the left one?", "a": f"no, it's the {other.lower()}"}],
                  llm=Scripted(policy=moves), memory={"state": t["memory"]["state"]})
    assert t["memory"]["state"]["part_picked"] == other and said[0].startswith("Recorded")
    assert t["question"]["text"] == "Which side?"


def test_after_none_of_these_the_model_reads_what_they_type(db, monkeypatch):
    words = "the thing is dragging"
    monkeypatch.setattr(agent.embed, "search", lambda db, text, model, k=6: None)   # nothing to search with
    t = agent.run(db, "PL-STS40", {}, words, [{"q": agent.PICK, "a": agent.NONE_OF_THESE}],
                  llm=Scripted(policy=lambda m: [("ask", {"question": "Which part is dragging?"})]),
                  memory={"state": {"parts_offered": ["Hoist motor", "Gantry brake"]}})
    assert t["question"]["text"] == "Which part is dragging?" and t["memory"]["state"]["part_picked"] == ""
    said = []

    def policy(m):
        said.extend(results(m)[-1:])
        return [("record", {"their_words": "not the gantry one, the hoist brake", "about": "part",
                            "value": "Hoist brake"})] if not said else [("ask", {"question": "Is the disc hot?"})]
    t = agent.run(db, "PL-STS40", {}, words, [{"q": agent.PICK, "a": agent.NONE_OF_THESE},
                                              {"q": "Which part is dragging?", "a": "not the gantry one, the hoist brake"}],
                  llm=Scripted(policy=policy), memory={"state": t["memory"]["state"]})
    assert t["memory"]["state"]["part_picked"] == "Hoist brake" and t["question"]["text"] == "Is the disc hot?"


def test_record_checks_their_words_and_the_part_but_leaves_the_meaning_to_the_model(db):
    s = agent.Session(db, "PL-STS40", {}, "it's not the hoist brake, it's the gantry brake", [], None)
    record = {t.name: t for t in agent.build_tools(s)}["record"]
    assert record.invoke({"their_words": "the gantry brake is hot", "about": "part",
                          "value": "Gantry brake"}).startswith("Refused: give the technician's own words")
    assert record.invoke({"their_words": "it's the gantry brake", "about": "part",
                          "value": "Gantry thing"}).startswith("Refused: that is not a part")
    assert record.invoke({"their_words": "it's the gantry brake", "about": "part",
                          "value": "Gantry brake"}).startswith("Recorded")
    assert {m["component"] for m in s.matrix.values()} == {"Gantry brake"}


def test_the_model_sees_four_tools_and_never_the_inner_step_names(db):
    bound, prompts = [], []

    class Seen(Scripted):
        def bind_tools(self, tools, **kw):
            bound.extend(t.name for t in tools)
            return self

    def policy(m):
        prompts.append(" ".join(str(x.content) for x in m))
        if len(prompts) == 1:
            return [("look_up", {"what": "readings"})]
        if len(prompts) == 2:
            return [("look_up", {"what": "nonsense"})]
        return [("ask", {"question": "Is the brake disc hot?", "choices": ["Hot", "Cold"]})]
    t = agent.run(db, "PL-CR01", {}, "the hoist kicks out", llm=Seen(policy=policy))
    assert bound == list(agent.FOUR)
    assert t["question"]["text"] == "Is the brake disc hot?" and t["question"]["choices"] == ["Hot", "Cold"]
    inner = {"check_readings", "related_causes", "heard_symptom", "propose_cause", "not_in_manual", "request_reading",
             "ask_technician", "site_word_answer", "make_plan"}
    assert not [n for n in inner if re.search(rf"\b{n}\b", " ".join(prompts))]
    assert 'Refused: what can be: "causes for their words"' in prompts[-1]


def test_conclude_goes_through_the_same_checks_as_before(db):
    s = agent.Session(db, "PL-CR01", {}, "the hoist kicks out", [], None)
    four = {t.name: t for t in agent.build_tools(s)}
    assert four["conclude"].invoke({"cause_number": 999, "reason": "x"}).startswith("Refused")
    assert agent.plain("use propose_cause or check_readings") == 'use conclude or look_up("readings")'


def test_the_part_list_is_judged_on_the_models_own_search_words(db, monkeypatch):
    queries = []
    monkeypatch.setattr(agent.embed, "search", lambda db, text, model, k=6: queries.append(text) or None)
    t = agent.run(db, "PL-CR01", {}, "drive's cooked i reckon, trips on the stick, smells burnt",
                  llm=searching("hoist drive burnt out, trips as soon as hoisting starts, burning smell"))
    assert "hoist drive burnt out, trips as soon as hoisting starts, burning smell" in queries
    assert t["question"]["text"] == "Hum?"


def test_a_model_read_works_on_a_server_that_only_accepts_auto_tool_choice(monkeypatch):
    from core.perception import vlm
    seen = []

    class Auto:
        def bind_tools(self, tools, tool_choice=None):
            if tool_choice:
                raise ValueError('only "auto" is supported for `tool_choice`')
            return self

        def invoke(self, prompt):
            seen.append(prompt)
            return AIMessage(content="", tool_calls=[{"name": "reading", "args": {"facts": "x"}, "id": "1"}])
    monkeypatch.setattr(vlm, "chat_model", lambda: Auto())
    assert vlm.judge("read it", "reading", "d", {"facts": {"type": "string"}}) == {"facts": "x"}
    assert "calling the tool reading" in seen[0]
