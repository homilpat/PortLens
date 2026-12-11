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


def test_the_store_turns_work_away_once_too_many_jobs_wait_for_it(db, monkeypatch):
    import pytest
    from core.common import DomainError
    monkeypatch.setattr(type(db), "MAX_WAITING", 0)
    with pytest.raises(DomainError) as e:
        db.query("RETURN 1 AS x")
    assert e.value.kind == "busy" and db.waiting() == 0


def test_liveness_is_cheap_and_readiness_is_false_when_a_set_model_server_does_not_answer(clients, monkeypatch):  # noqa: F811
    import app.main as main
    tech = clients["tech1"]
    assert tech.get("/api/alive").json() == {"view": {"alive": True}}
    main._model_seen.clear()
    monkeypatch.setenv("PORTLENS_VLM_URL", "http://model.invalid")
    monkeypatch.setattr(main.urllib.request, "urlopen", lambda req, timeout: (_ for _ in ()).throw(OSError("down")))
    assert tech.get("/api/health").json()["view"]["ready"] is False


def test_every_line_of_the_call_log_names_its_turn(clients, monkeypatch, tmp_path):  # noqa: F811
    import json
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("PORTLENS_TRACE_FILE", str(log))
    monkeypatch.setattr(vlm, "chat_model", lambda: None)
    call(clients["tech1"], "POST", "/api/triage", json={"asset_id": "CR-01", "text": "cabinet is hot"})
    rows = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    events = [r.get("event") for r in rows]
    assert events[0] == "turn start" and "turn result" in events and events[-1] == "turn end"
    assert len({r["turn"] for r in rows}) == 1 and rows[0]["turn"]


def test_production_mode_refuses_plain_http_and_an_off_site_model(monkeypatch):
    from core import deploy
    monkeypatch.setenv("PORTLENS_PRODUCTION", "1")
    monkeypatch.delenv("PORTLENS_HTTPS", raising=False)
    monkeypatch.setenv("PORTLENS_VLM_URL", "http://8.8.8.8:8000")
    said = " ".join(deploy.problems())
    assert "https" in said and "PORTLENS_VLM_URL points outside the site network" in said
    monkeypatch.setenv("PORTLENS_HTTPS", "1")
    monkeypatch.setenv("PORTLENS_VLM_URL", "http://127.0.0.1:8000")
    assert deploy.problems() == []
    monkeypatch.setenv("PORTLENS_PRODUCTION", "0")
    monkeypatch.setenv("PORTLENS_VLM_URL", "http://8.8.8.8:8000")
    assert deploy.problems() == []                                   # the demo may use a hosted model


def test_a_turned_off_account_cannot_sign_in(db):
    import pytest
    from core import auth
    from core.common import DomainError
    auth.create_user(db, "gone", "longpassword", "technician")
    auth.Sessions().login(db, "gone", "longpassword")
    auth.disable_user(db, "gone")
    with pytest.raises(DomainError):
        auth.Sessions().login(db, "gone", "longpassword")


def test_a_full_backup_is_versioned_restores_and_keeps_photos_once(db, tmp_path):
    from core.graph import repository as repo
    from core.storage import store as storage
    photo = tmp_path / "evidence" / "ab" / "abc.jpg"
    photo.parent.mkdir(parents=True)
    photo.write_bytes(b"jpeg")
    first = storage.backup_bundle(db, tmp_path, keep=1)
    nodes, rels, manifest = storage.read_jsonl(first / "site")
    restored = repo.GraphDB(tmp_path / "restored.rl")
    try:
        storage.load(restored, nodes, rels)
        assert repo.counts(restored) == repo.counts(db) and manifest["nodes"] == len(nodes)
    finally:
        restored.close()
    assert (tmp_path / "backup" / "evidence" / "ab" / "abc.jpg").read_bytes() == b"jpeg"
    import time
    time.sleep(1.1)   # backup folders are named by the second
    second = storage.backup_bundle(db, tmp_path, keep=1)
    assert second.exists() and not first.exists()                    # only the newest `keep` versions stay


def test_production_never_merges_the_synthetic_manuals(tmp_path, monkeypatch):
    import app.main as main
    from core.graph import repository as repo
    monkeypatch.setenv("PORTLENS_PRODUCTION", "1")
    monkeypatch.setenv("PORTLENS_HTTPS", "1")
    monkeypatch.delenv("PORTLENS_VLM_URL", raising=False)
    monkeypatch.delenv("PORTLENS_SEED", raising=False)
    monkeypatch.setenv("PORTLENS_BACKUP_HOURS", "0")
    app = main.create_app(tmp_path / "site.rl")
    db = app.state.db
    assert not db.query("MATCH (e:Equipment) RETURN e.id AS id")
    db.close()


def test_accepting_the_cause_is_recorded_on_the_server_for_that_turn_only_and_then_gives_the_steps(clients, monkeypatch):  # noqa: F811
    import json
    from core import conversation
    from test_agent import Scripted, results
    tech = clients["tech1"]
    db = tech.app.state.db
    cid_cause = db.query("MATCH (c:Cause {title: 'Cooling fan failure'}) RETURN c.id AS id")[0]["id"]
    n = {}

    def policy(m):
        if not results(m):
            return [("look_up", {"what": "all causes"})]
        listed = results(m)[0]
        n["fan"] = next(int(line.split(".")[0]) for line in listed.splitlines() if "Cooling fan failure" in line)
        return [("conclude", {"cause_number": n["fan"], "reason": "the fan is stopped"})]
    monkeypatch.setattr(vlm, "chat_model", lambda: Scripted(policy=policy))
    body = {"asset_id": "CR-01", "text": "cabinet is hot", "keep": True,
            "readings": [{"key": "cooling_fan_status", "value": "stopped"}]}
    _, b = call(tech, "POST", "/api/triage", json=body)
    refs = b["refs"]
    assert refs["stage"] == "ready" and refs["cause_id"] == cid_cause and "steps" not in refs["procedure"]
    code, wrong = call(tech, "POST", "/api/triage/accept", json={"conversation_id": refs["conversation_id"],
                                                                  "seq": refs["seq"], "cause_id": "cause:other"})
    assert code == 409
    code, ok = call(tech, "POST", "/api/triage/accept", json={"conversation_id": refs["conversation_id"],
                                                               "seq": refs["seq"], "cause_id": cid_cause})
    assert code == 200 and ok["refs"]["procedure"]["steps"] and "does not authorise" in ok["view"]["message"]
    kept = conversation.get(db, refs["conversation_id"])
    done = json.loads(kept["accepted"]) if isinstance(kept["accepted"], str) else kept["accepted"]
    assert done["by"] == "tech1" and done["procedure_id"] == ok["refs"]["procedure"]["id"] and done["seq"] == refs["seq"]
    assert db.query("MATCH (e:AuditEvent {event_type: 'diagnosis_accepted'}) RETURN count(e) AS n")[0]["n"] == 1
    code, _ = call(tech, "POST", "/api/triage/accept", json={"conversation_id": refs["conversation_id"],
                                                              "seq": refs["seq"] - 1, "cause_id": cid_cause})
    assert code == 409                                                # an older turn cannot be accepted


def test_the_repair_shown_is_the_most_recently_approved_not_the_last_by_id(db):
    from core.graph import repository as repo
    cause = db.query("MATCH (c:Cause {title: 'Cooling fan failure'}) RETURN c.id AS id")[0]["id"]
    manual = repo.current_procedure(db, cause)
    assert manual and manual["id"].endswith("@v1")

    def add(pid, at, title):
        db.write(lambda c: (repo.create(c, "Procedure", pid, title=title, steps=["x"], preconditions=[],
                                        approval_status="approved", origin="manual", approved_at=at),
                            repo.link(c, "Cause", cause, "HAS_PROCEDURE", "Procedure", pid)))
    add("proc:test:fan@v10", "2027-03-01", "tenth edition")     # sorts before "@v2" as text, but is newer
    add("proc:test:fan@v2", "2027-01-01", "second edition")
    assert repo.current_procedure(db, cause)["title"] == "tenth edition"
    add("proc:zz:old", "2026-01-01", "an old site repair")      # last by id, but approved earliest: not chosen
    assert repo.current_procedure(db, cause)["title"] == "tenth edition"
