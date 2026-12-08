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


def test_words_the_first_read_is_unsure_about_are_put_in_front_of_the_agent(db):
    """A separate read names the unknown words; the agent sees that as a fact and the trace says it in plain words."""
    got = {}

    def policy(messages):
        got["prompt"] = messages[1].content
        return [("ask_technician", {"question": "What do you mean by 'wotsit'? Is it the sensor under the beam?"})]
    t = agent.run(db, "PL-CR01", {}, "the wotsit by the hoist is gubbed", llm=Scripted(policy=policy),
                  read=lambda p: "Unsure: wotsit, gubbed, invented\nPlain: the thing by the hoist is broken")
    assert "'wotsit', 'gubbed'" in got["prompt"] and "invented" not in got["prompt"]   # only words really said
    assert any("not sure what 'wotsit', 'gubbed' means" in step for step in t["trace"])
    assert t["question"]["text"].startswith("What do you mean by 'wotsit'")
    t = agent.run(db, "PL-CR01", {}, "the hoist brake smells hot", llm=Scripted(policy=policy),
                  read=lambda p: "Unsure: none\nPlain: the hoist brake smells hot")
    assert "not certain" not in got["prompt"]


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
