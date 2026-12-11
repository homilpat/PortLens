"""Search and model-client caches: nothing is read or written again until the graph changes."""
from langchain_core.messages import AIMessage

from core.perception import embed, vlm


class CountingDB:
    def __init__(self):
        self.queries, self.writes = 0, 0

    def query(self, q, params=None):
        self.queries += 1
        return [{"id": "c1", "t": "hoist motor hot"}] if "AFFECTS" in q else []

    def write(self, fn, *args):
        self.writes += 1


def test_ensure_and_keyword_read_the_graph_once_until_invalidated(monkeypatch):
    monkeypatch.setattr(embed, "vectors", lambda texts: [[1.0] * embed.DIM for _ in texts])
    db = CountingDB()
    embed.ensure(db)
    assert db.writes == 3                       # the three indexes, the first time
    q = db.queries
    embed.ensure(db)
    assert (db.queries, db.writes) == (q, 3)    # nothing read or written again
    assert embed.keyword(db, "hoist", "M") == embed.keyword(db, "hoist", "M") and db.queries == q + 1
    embed.invalidate(db)
    embed.ensure(db)
    assert db.queries == q + 4 and db.writes == 3   # checked again; nothing missing, the indexes exist: no write
    embed.keyword(db, "hoist", "M")
    assert db.queries == q + 5


def test_a_server_that_accepts_only_auto_is_not_asked_the_forced_way_twice(monkeypatch):
    forced = []

    class Auto:
        openai_api_base, model_name = "http://only-auto/v1", "m"

        def bind_tools(self, tools, tool_choice=None):
            if tool_choice:
                forced.append(1)
                raise ValueError('only "auto" is supported for `tool_choice`')
            return self

        def invoke(self, prompt):
            return AIMessage(content="", tool_calls=[{"name": "r", "args": {"x": "1"}, "id": "1"}])
    llm = Auto()
    monkeypatch.setattr(vlm, "chat_model", lambda: llm)
    monkeypatch.setattr(vlm, "_AUTO_TOOL_CHOICE", set())
    assert vlm.judge("p", "r", "d", {"x": {"type": "string"}}) == {"x": "1"}
    assert vlm.judge("p", "r", "d", {"x": {"type": "string"}}) == {"x": "1"}
    assert forced == [1]


def test_every_model_call_is_one_line_in_the_local_trace_file(monkeypatch, tmp_path):
    import json
    import uuid
    from langchain_core.messages import HumanMessage
    from langchain_core.outputs import ChatGeneration, LLMResult
    path = tmp_path / "calls.jsonl"
    monkeypatch.setenv("PORTLENS_TRACE_FILE", str(path))
    log = vlm._call_log()[0]
    run = uuid.uuid4()
    log.on_chat_model_start({}, [[HumanMessage("hi")]], run_id=run,
                            invocation_params={"tools": [{"function": {"name": "verdict"}}]})
    log.on_llm_end(LLMResult(generations=[[ChatGeneration(message=AIMessage(content="", tool_calls=[
        {"name": "verdict", "args": {}, "id": "1"}]))]], llm_output={"token_usage": {"total_tokens": 9}}), run_id=run)
    log.on_chat_model_start({}, [[HumanMessage("hi")]], run_id=run)
    log.on_llm_error(TimeoutError(), run_id=run)
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["check"] == "verdict" and rows[0]["chose"] == ["verdict"] and rows[0]["tokens"]["total_tokens"] == 9
    assert rows[1]["error"] == "TimeoutError"
    monkeypatch.delenv("PORTLENS_TRACE_FILE")
    assert vlm._call_log() is None
