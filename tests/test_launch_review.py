"""Launch review fixes at the API: a stale window cannot overwrite a newer turn, a conversation keeps its equipment."""
from core.perception import vlm
from test_api import call, clients  # noqa: F401  (fixture)


def test_a_window_that_saw_an_older_turn_cannot_overwrite_the_conversation(clients, monkeypatch):  # noqa: F811
    monkeypatch.setattr(vlm, "chat_model", lambda: None)   # the graph's own steps: no model needed
    tech = clients["tech1"]
    body = {"asset_id": "CR-01", "text": "cabinet is hot", "keep": True}
    code, first = call(tech, "POST", "/api/triage", json=body)
    assert code == 200 and first["refs"]["seq"] == 1
    cid = first["refs"]["conversation_id"]
    code, second = call(tech, "POST", "/api/triage", json={**body, "conversation_id": cid, "seq": 1})
    assert code == 200 and second["refs"]["seq"] == 2
    code, stale = call(tech, "POST", "/api/triage", json={**body, "conversation_id": cid, "seq": 1})
    assert code == 409 and "another window" in stale["message"]
    code, other = call(tech, "POST", "/api/triage", json={**body, "asset_id": "CR-02", "conversation_id": cid, "seq": 2})
    assert code == 422 and "other equipment" in other["message"]


def test_an_oversized_request_is_refused_in_one_plain_sentence(clients):  # noqa: F811
    code, b = call(clients["tech1"], "POST", "/api/triage", json={"asset_id": "CR-01", "text": "x" * 5000})
    assert code == 422 and set(b) == {"message"} and "too long" in b["message"]


def test_a_look_up_that_would_overflow_the_models_input_is_refused_and_the_turn_goes_on(db, monkeypatch):
    from core.agent import triage_agent as agent
    from test_agent import Scripted, results
    monkeypatch.setenv("PORTLENS_MODEL_INPUT_CHARS", "8000")
    seen = []

    def policy(m):
        seen[:] = results(m)
        return [("look_up", {"what": "all causes"})] if not seen else [("ask", {"question": "Which part is it?"})]
    t = agent.run(db, "PL-STS40", {}, "the hoist is not right", llm=Scripted(policy=policy))
    assert seen[0].startswith("Refused: that answer is too long") and t["question"]["text"] == "Which part is it?"
