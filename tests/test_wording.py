"""Real-time graph mapping: unknown wordings wait for a manager; approved ones are linked and found by the word."""
import pytest

from core import wording
from core.common import DomainError

MANAGER, TECH = {"username": "mgr", "role": "manager"}, {"username": "tech", "role": "technician"}


def test_a_wording_is_linked_only_after_a_manager_approves_and_then_found_by_the_word(db):
    model = "PL-RTG16"
    part = wording.targets(db, model)["part"][0]
    wid = wording.note(db, model, "genny", "genny keeps dying on me", "tech", explanation="the generator")
    assert wording.note(db, model, "Genny", "the genny again", "tech") == wid          # asked again: counted, not doubled
    row = wording.pending(db, MANAGER)[0]
    assert (row["text"], row["asked"], row["explained"]) == ("genny", 2, "the generator")
    assert wording.known(db, model, "genny keeps dying") == []                          # not used before approval
    with pytest.raises(DomainError):
        wording.approve(db, TECH, model, "genny", "part", part)                         # a technician cannot make it last
    wording.approve(db, MANAGER, model, "genny", "part", part)
    assert wording.known(db, model, "the GENNY is dead") == [{"word": "genny", "means": part, "kind": "part"}]
    assert wording.known(db, model, "the gennyset is dead") == []                       # whole words only
    assert wording.pending(db, MANAGER) == []
    link = db.query("MATCH (w:Wording {text: 'genny'})-[r:MEANS]->(c:Component) RETURN r.approved_by AS by, w.used AS used")
    assert link[0]["by"] == "mgr" and link[0]["used"] == 1


def test_a_manager_can_enter_a_wording_directly_and_reject_one(db):
    model = "PL-RTG16"
    sign = wording.targets(db, model)["sign"][0]
    wording.approve(db, MANAGER, model, "crabbing", "sign", sign)                        # no request needed
    assert wording.known(db, model, "she's crabbing")[0] == {"word": "crabbing", "means": sign, "kind": "sign"}
    wid = wording.note(db, model, "wotsit", "the wotsit is gubbed", "tech")
    wording.reject(db, MANAGER, wid)
    assert wording.pending(db, MANAGER) == [] and wording.known(db, model, "the wotsit") == []
    with pytest.raises(DomainError):
        wording.approve(db, MANAGER, model, "doofer", "part", "no such part")


def test_the_agent_is_told_confirmed_site_wordings_and_reports_the_words_it_is_unsure_about(db):
    from core.agent import triage_agent as agent
    from tests.test_agent import Scripted
    model = "PL-RTG16"
    part = wording.targets(db, model)["part"][0]
    wording.approve(db, MANAGER, model, "genny", "part", part)
    got = {}

    def policy(messages):
        got["prompt"] = messages[1].content
        return [("ask_technician", {"question": "What do you mean by 'wotsit'?"})]
    t = agent.run(db, model, {}, "the genny died and the wotsit is gubbed", llm=Scripted(policy=policy),
                  read=lambda p: "Unsure: genny, wotsit\nPlain: the genny died and the wotsit is broken")
    assert f"'genny' means the part \"{part}\"" in got["prompt"] and "confirmed by a manager" in got["prompt"]
    assert t["unsure"] == ["wotsit"]                                   # the confirmed word is no longer unknown
    assert any("Recognised wording used on this site: 'genny'" in step for step in t["trace"])


def test_managers_see_waiting_words_over_http_and_technicians_do_not(tmp_path):
    from tests.test_api import call
    from fastapi.testclient import TestClient
    from app.main import create_app
    from core import auth
    app = create_app(tmp_path / "words.rl")
    db = app.state.db
    out = {}
    for name, role in (("tech1", "technician"), ("rev1", "manager")):
        auth.create_user(db, name, f"{name}-password", role)
        out[name] = TestClient(app)
        assert out[name].post("/api/login", json={"username": name, "password": f"{name}-password"}).status_code == 200
    asset = db.query("MATCH (e:Equipment {model_id: 'PL-RTG16'}) RETURN e.asset_id AS a LIMIT 1")[0]["a"]
    wording.note(db, "PL-RTG16", "genny", "genny keeps dying on me", "tech1")
    wording.explained(db, "PL-RTG16", "What do you mean by 'genny'?", "the generator set")
    assert call(out["tech1"], "GET", "/api/wordings")[0] == 403
    code, body = call(out["rev1"], "GET", f"/api/wordings?asset_id={asset}")
    item = body["view"]["items"][0]
    assert code == 200 and (item["word"], item["explained"]) == ("genny", "the generator set") and item["parts"]
    assert "wording:" not in str(body["view"])                          # ids stay out of what is shown
    code, done = call(out["rev1"], "POST", "/api/wordings", json={
        "word": "genny", "kind": "part", "target": item["parts"][0], "wording_id": body["refs"]["ids"][0]})
    assert code == 200 and "knows what" in done["view"]["message"]
    assert wording.known(db, "PL-RTG16", "the genny")[0]["means"] == item["parts"][0]
    code, done = call(out["rev1"], "POST", "/api/wordings", json={
        "word": "crabbing", "kind": "sign", "target": body["view"]["signs"][0], "asset_id": asset})
    assert code == 200 and call(out["rev1"], "GET", "/api/wordings")[1]["view"]["items"] == []
    assert call(out["tech1"], "POST", "/api/wordings", json={"word": "x1", "kind": "part", "target": "y", "asset_id": asset})[0] == 403
    db.close()


def test_open_manager_screens_are_told_the_moment_the_waiting_list_changes(db):
    import threading
    seen = wording.wait(-1, timeout=0)
    got = []
    t = threading.Thread(target=lambda: got.append(wording.wait(seen, timeout=5)))
    t.start()
    wording.note(db, "PL-RTG16", "doofer", "the doofer's knackered", "tech")
    t.join(6)
    assert got and got[0] != seen                                       # woken by the new word, not by the timeout
    assert wording.wait(got[0], timeout=0) == got[0]                    # nothing new: the version stays


def test_the_model_proposes_what_a_word_stands_for_and_the_technician_hears_the_managers_answer(db):
    model = "PL-RTG16"
    parts = wording.targets(db, model)["part"]
    wording.note(db, model, "genny", "genny keeps dying on me", "tech")
    asked = []
    wording.explained(db, model, "What do you mean by 'genny'?", "the diesel generator set at the back",
                      ask=lambda p: asked.append(p) or "2")
    row = wording.pending(db, MANAGER)[0]
    assert (row["guess_kind"], row["guess"]) == ("part", parts[1]) and "2. " + parts[1] in asked[0]
    assert wording.known(db, model, "genny") == []                       # a proposal is not a link
    assert wording.answered(db, "tech") == []
    wording.approve(db, MANAGER, model, "genny", "part", parts[0])       # the manager chose another part
    assert wording.answered(db, "tech") == [{"word": "genny", "means": parts[0]}]
    assert wording.answered(db, "tech") == []                            # told once
    wording.known(db, model, "the genny")
    wording.known(db, model, "the genny again", counted=["genny"])       # same conversation: not counted twice
    assert db.query("MATCH (w:Wording {text: 'genny'}) RETURN w.used AS n")[0]["n"] == 1
    long = "the thing at the back that hums and smokes when she is cold and the driver always swears at"
    wording.approve(db, MANAGER, model, long, "part", parts[0])          # no length limit on a wording
    assert wording.known(db, model, "it is " + long + " again")[0]["means"] == parts[0]
