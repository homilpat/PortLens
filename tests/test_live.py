"""A manager watching a conversation in progress, and stepping in: the turn runs again on the changed graph."""
import json

from core.perception import vlm
from tests.test_agent import Scripted, results
from tests.test_api import call, clients  # noqa: F401  (fixture)


def test_a_manager_stops_the_assistant_changes_the_graph_and_the_turn_is_made_again(clients, monkeypatch):  # noqa: F811
    told = []

    def policy(messages):
        board = str(messages[1].content)
        told.append(board)
        if "with site_word)" in board:
            return [("site_word", {"word": "lift", "question": "By lift, do you mean that part?"})]
        if not results(messages):
            return [("list_parts", {})]
        return [("ask_technician", {"question": "Is the door shut?" if "asks you to look at" in board
                                    else "Is the light on?"})]
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=policy))
    tech, mgr = clients["tech1"], clients["rev1"]
    _, b = call(tech, "POST", "/api/triage", json={"asset_id": "QC-01", "text": "the lift is stuck", "keep": True})
    cid = b["refs"]["conversation_id"]
    assert call(tech, "GET", "/api/live")[0] == 403                     # managers only
    _, w = call(mgr, "GET", "/api/live")
    item = w["view"]["items"][0]
    assert w["refs"]["ids"] == [cid] and item["technician"] == "tech1" and item["question"] == "Is the light on?"
    assert "conv:" not in json.dumps(w["view"]) and "cause:" not in json.dumps(w["view"])   # no internal ids shown
    part = item["all_parts"][0]
    # stepping in: the graph can be changed only after the assistant is stopped on this conversation
    assert call(mgr, "POST", f"/api/live/{cid}/look", json={"part": part})[0] == 409
    assert call(mgr, "POST", f"/api/live/{cid}/stop")[0] == 200
    _, w = call(mgr, "GET", "/api/live")
    assert w["view"]["items"][0]["stopped"]
    # meanwhile the technician's answer is not sent to the model; it stays on their screen
    asked = len(told)
    assert call(tech, "POST", "/api/triage", json={"asset_id": "QC-01", "text": "the lift is stuck", "keep": True,
                                                   "conversation_id": cid,
                                                   "answers": [{"q": "Is the light on?", "a": "yes"}]})[0] == 409
    assert len(told) == asked
    # changes: "look here" (this conversation only) and a word (the site's graph); nothing runs yet
    assert call(mgr, "POST", f"/api/live/{cid}/look", json={"part": "no such part"})[0] == 422
    assert call(mgr, "POST", f"/api/live/{cid}/look", json={"part": part})[0] == 200
    assert call(mgr, "POST", f"/api/live/{cid}/word", json={"word": "lift", "kind": "part", "target": part})[0] == 200
    assert len(told) == asked
    # go on: the last turn is made again once, on the changed graph, and the technician's question is replaced
    assert call(mgr, "POST", f"/api/live/{cid}/go")[0] == 200
    assert f'look at the part "{part}" first' in told[-1] and "'lift' stands for" in told[-1]
    # a manager's link is settled: the model is told not to ask which part again (the review's re-ask finding)
    assert f"A manager confirmed that their words are about the {part}" in told[-1]
    assert "settled by a manager: do not ask about it again" in told[-1]
    _, mine = call(tech, "GET", "/api/conversations")
    assert mine["refs"]["active"]["revised"] == 1 and not mine["refs"]["active"]["paused"]
    # the manager linked it while watching: taken as confirmed, not asked about again; the link is on the path
    assert mine["refs"]["active"]["last"]["view"]["question"]["text"] == "Is the door shut?"
    _, w = call(mgr, "GET", "/api/live")
    assert f"'lift' means {part}" in json.dumps(w["view"]["items"][0]["path"])
    assert {g["part"] for g in w["view"]["items"][0]["parts"]} <= {part}   # only that part's causes are left
    assert w["view"]["items"][0]["pointed"] == f'the part "{part}"' and not w["view"]["items"][0]["stopped"]
    assert call(mgr, "POST", f"/api/live/{cid}/go")[0] == 409             # not stopped any more


def test_a_turn_already_running_stops_when_a_manager_steps_in_and_is_made_again_with_the_technicians_answer(clients, monkeypatch):  # noqa: F811
    from core import conversation
    db, told, box = clients["tech1"].app.state.db, [], {}

    def policy(messages):
        board = str(messages[1].content)
        told.append(board)
        if "Technician answered: yes" in board and not results(messages) and "cid" in box and not box.get("done"):
            box["done"] = True
            conversation.pause(db, box["cid"], "rev1")             # the manager presses stop while it is working
            return [("list_parts", {})]
        if not results(messages):
            return [("list_parts", {})]
        return [("ask_technician", {"question": "Is the door shut?" if "Technician answered: yes" in board
                                    else "Is the light on?"})]
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=policy))
    tech, mgr = clients["tech1"], clients["rev1"]
    ask = {"asset_id": "QC-01", "text": "the lift is stuck", "keep": True}
    _, b = call(tech, "POST", "/api/triage", json=ask)
    box["cid"] = cid = b["refs"]["conversation_id"]
    code, b = call(tech, "POST", "/api/triage", json={**ask, "conversation_id": cid,
                                                      "answers": [{"q": "Is the light on?", "a": "yes"}]})
    assert code == 409 and "A manager is stepping in" in b["message"]               # told why it stopped
    asked = len(told)
    _, mine = call(tech, "GET", "/api/conversations")
    assert mine["refs"]["active"]["paused"] and mine["refs"]["active"]["request"]["answers"][-1]["a"] == "yes"
    assert call(mgr, "POST", f"/api/live/{cid}/go")[0] == 200                        # made again, with their answer
    assert len(told) > asked and "Technician answered: yes" in told[-1]
    _, mine = call(tech, "GET", "/api/conversations")
    assert mine["refs"]["active"]["last"]["view"]["question"]["text"] == "Is the door shut?"


def test_own_word_lists_are_kept_by_the_technician_and_the_managers_and_a_word_can_be_linked_for_one_person(clients, monkeypatch):  # noqa: F811
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=lambda m: [("ask_technician", {"question": "Hm?"})]))
    tech, mgr = clients["tech1"], clients["rev1"]
    _, b = call(tech, "POST", "/api/triage", json={"asset_id": "QC-01", "text": "the lift is stuck", "keep": True})
    cid = b["refs"]["conversation_id"]
    part = call(mgr, "GET", "/api/live")[1]["view"]["items"][0]["all_parts"][0]
    # while stepping in: a word for this technician only
    call(mgr, "POST", f"/api/live/{cid}/stop")
    _, r = call(mgr, "POST", f"/api/live/{cid}/word", json={"word": "lift", "kind": "part", "target": part,
                                                            "scope": "technician"})
    assert r["view"]["message"] == 'Saved for tech1 only: "lift".'
    _, mine = call(tech, "GET", "/api/words/mine")
    assert mine["view"]["items"] == [f'"lift" stands for {part} (added by a manager)']
    # the technician cannot remove what a manager added; managers see everyone's lists and can move a word up
    ref = mine["refs"]["items"][0]
    assert call(tech, "POST", "/api/words/mine/remove", json=ref)[0] == 403
    assert call(tech, "GET", "/api/words/people")[0] == 403
    _, people = call(mgr, "GET", "/api/words/people")
    assert [p["technician"] for p in people["view"]["people"]] == ["tech1"]
    assert call(mgr, "POST", "/api/words/people/tech1/add", json={"asset_id": "QC-01", "word": "sparky",
                                                                  "kind": "part", "target": part})[0] == 200
    assert call(mgr, "POST", "/api/words/people/tech1/promote", json=ref)[0] == 200
    _, mine = call(tech, "GET", "/api/words/mine")
    assert mine["view"]["items"] == [f'"sparky" stands for {part} (added by a manager)']   # lift is everyone's now
    assert "conv:" not in str(people["view"]) and "PL-" not in str(mine["view"])         # no internal ids shown


def test_each_role_gets_its_own_screen_and_managers_find_repairs_to_check(clients):  # noqa: F811
    tech, mgr = clients["tech1"], clients["rev1"]
    assert call(tech, "GET", "/api/me")[1]["refs"]["role"] == "technician"
    assert call(mgr, "GET", "/api/me")[1]["refs"]["role"] == "manager"
    assert call(tech, "GET", "/api/repairs/to-check")[0] == 403
    db = tech.app.state.db
    db.write(lambda c: c.execute("CREATE (:Incident {id: 'inc-x', status: 'OUTCOME_VERIFIED', asset_id: 'QC-01', "
                                 "fault_key: 'PL-STS65:E101', opened_by: 'tech1', opened_at: '2026-12-10T01:00:00Z'})"))
    _, r = call(mgr, "GET", "/api/repairs/to-check")
    assert r["view"]["items"] == ["QC-01 · fault E101 · repaired by tech1 on 2026-12-10"] and r["refs"]["items"] == ["inc-x"]
    page = tech.get("/").text
    for tab in ("assistant", "held", "mywords"):
        assert f'data-go="{tab}" data-for="technician"' in page
    for tab in ("live", "words", "manual", "repairs"):
        assert f'data-go="{tab}" data-for="manager"' in page
