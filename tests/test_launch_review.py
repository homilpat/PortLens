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
