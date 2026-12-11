"""Perception adapter (spec §1, §7.1). The model only reads; everything it returns is untrusted until validated.

The model runs in a local llama.cpp server (OpenAI-compatible /v1/chat/completions). Set PORTLENS_VLM_URL to enable.
"""
import base64
import contextvars
import itertools
import json
import os
import threading
import time
import urllib.request

from core.common import DomainError
from core.incident import observations as obsmod

PROMPT = (
    "You read photos of crane and drive fault screens and nameplates. Return only one JSON object:\n"
    '{"model": string|null, "asset_id": string|null, "fault_code": string|null, '
    '"readings": [{"name": string, "value": string|number, "unit": string|null}], "unreadable": [string]}\n'
    "Copy text exactly as shown. Use null when unsure. Do not guess causes or repairs.\n"
    "If the photo shows equipment parts instead of a screen, report only clearly visible conditions as readings, "
    'for example {"name": "Intake filter", "value": "clogged"} or {"name": "Cooling fan", "value": "stopped"}.'
)
CONFUSABLE = {"0": "0O", "O": "O0", "1": "1IL", "I": "I1L", "L": "L1I", "5": "5S", "S": "S5", "8": "8B", "B": "B8"}
SHAPE = {"model": (str, type(None)), "asset_id": (str, type(None)), "fault_code": (str, type(None)),
         "readings": list, "unreadable": list}


def _headers():
    key = os.environ.get("PORTLENS_VLM_KEY")  # a rented or shared model server must not be open to everyone
    return {"Content-Type": "application/json", "User-Agent": "PortLens",  # some proxies refuse the default name
            **({"Authorization": f"Bearer {key}"} if key else {})}


def _timeout():
    return int(os.environ.get("PORTLENS_VLM_TIMEOUT", "30"))


_CLIENTS = {}   # (url, key, model, timeout) -> ChatOpenAI: one client and connection pool per setting
_AUTO_TOOL_CHOICE = set()   # (server, model) that accept only tool_choice "auto": not asked the forced way again


def chat_model():
    """Tool-calling chat client for the agent (any OpenAI-compatible server, e.g. vLLM). None when not configured."""
    if not enabled():
        return None
    key = (os.environ["PORTLENS_VLM_URL"].rstrip("/") + "/v1", os.environ.get("PORTLENS_VLM_KEY") or "not-needed",
           os.environ.get("PORTLENS_VLM_MODEL", "local"), _timeout(),
           # an answer (with a reasoning model's thinking) is capped, so one call cannot run on and on
           int(os.environ.get("PORTLENS_VLM_MAX_TOKENS", "8192")))
    if key not in _CLIENTS:
        from langchain_openai import ChatOpenAI
        _CLIENTS.clear()   # a changed setting replaces the old client
        # one retry: a stalled call is cut at the timeout and sent once more, not waited out three times
        _CLIENTS[key] = ChatOpenAI(base_url=key[0], api_key=key[1], model=key[2], temperature=0, timeout=key[3],
                                   max_tokens=key[4], max_retries=1, callbacks=_call_log())
    return _CLIENTS[key]


def judge(prompt, name, description, properties):
    """A separate model call that must answer by filling in one tool's fields, so there is no free text to parse.
    -> the fields, or None when no model is configured or it did not answer with that tool."""
    llm = chat_model()
    if llm is None:
        return None
    tool = {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": list(properties)}}}
    base = getattr(llm, "openai_api_base", None)
    server = (base, getattr(llm, "model_name", None)) if isinstance(base, str) and base else None  # real clients only
    auto = server in _AUTO_TOOL_CHOICE
    if not auto:
        try:
            msg = llm.bind_tools([tool], tool_choice={"type": "function", "function": {"name": name}}).invoke(prompt)
        except Exception as e:  # some servers (the Meta Model API) accept only "auto": the prompt asks for the tool
            if "tool_choice" not in str(e):
                raise
            auto = True
            if server:
                _AUTO_TOOL_CHOICE.add(server)
    if auto:
        msg = llm.bind_tools([tool]).invoke(f"{prompt}\nAnswer only by calling the tool {name}.")
    calls = [c for c in (getattr(msg, "tool_calls", None) or []) if c.get("name") == name]
    return calls[0]["args"] if calls else None


# the turn a model call belongs to (set by the server per request), so every line of the call log can be grouped into
# one diagnosis turn; None outside a turn
TURN = contextvars.ContextVar("portlens_turn", default=None)
_trace_lock = threading.Lock()


def trace(row):
    """One line in PORTLENS_TRACE_FILE (nothing when it is not set): the turn, the model, then the row."""
    path = os.environ.get("PORTLENS_TRACE_FILE")
    if not path:
        return
    row = {"at": time.strftime("%H:%M:%S"), "turn": TURN.get(), "model": os.environ.get("PORTLENS_VLM_MODEL", "local"),
           **row}
    with _trace_lock, open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, default=str) + "\n")


def _call_log():
    """PORTLENS_TRACE_FILE: every model call (the agent's steps and every check) as one JSON line on this machine:
    when, how long, tokens, the tools offered and chosen, or the error; retries of the client are logged there too."""
    path = os.environ.get("PORTLENS_TRACE_FILE")
    if not path:
        return None
    import logging
    from langchain_core.callbacks import BaseCallbackHandler
    log = logging.getLogger("openai._base_client")   # the client's own "Retrying request" lines
    if not any(getattr(h, "baseFilename", None) == os.path.abspath(path) for h in log.handlers):
        h = logging.FileHandler(path, encoding="utf-8")
        h.setFormatter(logging.Formatter('{"at": "%(asctime)s", "client": "%(message)s"}'))
        log.addHandler(h)
        log.setLevel(logging.INFO)
    started, write = {}, trace

    class CallLog(BaseCallbackHandler):
        def on_chat_model_start(self, serialized, messages, *, run_id, invocation_params=None, **kw):
            tools = [x.get("function", {}).get("name") for x in (invocation_params or {}).get("tools") or []]
            started[run_id] = (time.time(), tools, sum(len(str(m.content)) for ms in messages for m in ms))

        def on_llm_end(self, response, *, run_id, **kw):
            t0, tools, chars = started.pop(run_id, (time.time(), [], 0))
            msg = getattr(response.generations[0][0], "message", None)
            write({"seconds": round(time.time() - t0, 1), "prompt_chars": chars,
                   "tools_offered": len(tools), "check": tools[0] if len(tools) == 1 else None,
                   "chose": [c["name"] for c in getattr(msg, "tool_calls", None) or []],
                   "tokens": (response.llm_output or {}).get("token_usage")})

        def on_llm_error(self, error, *, run_id, **kw):
            t0, tools, _ = started.pop(run_id, (time.time(), [], 0))
            write({"seconds": round(time.time() - t0, 1),
                   "check": tools[0] if len(tools) == 1 else None, "error": type(error).__name__})
    return [CallLog()]


def tracing():
    """Langfuse callbacks when a (self-hosted) Langfuse is configured; otherwise no tracing leaves the machine."""
    if not os.environ.get("LANGFUSE_PUBLIC_KEY"):
        return []
    from langfuse.langchain import CallbackHandler
    return [CallbackHandler()]


def input_budget():
    """How many characters one prompt may hold. A deployment setting tied to the model's context size."""
    # shortcut: the fixed steps put every cause of the equipment in one prompt (about 23,000 characters for 105
    # causes); the default suits a model with a 32,000-token context. Pre-filter by the graph when manuals grow.
    return int(os.environ.get("PORTLENS_MODEL_INPUT_CHARS", "60000"))


def fit(prompt):
    """Refuse instead of silently cutting what the technician wrote."""
    if len(prompt) > input_budget():
        raise DomainError("invalid", "That is too long to read at once. Please shorten the description.")
    return prompt


def enabled():
    return bool(os.environ.get("PORTLENS_VLM_URL"))


def _call(image_bytes, media_type):
    url = os.environ["PORTLENS_VLM_URL"].rstrip("/") + "/v1/chat/completions"
    body = {"model": os.environ.get("PORTLENS_VLM_MODEL", "local"), "temperature": 0, "max_tokens": 512, "messages": [{"role": "user", "content": [
        {"type": "text", "text": PROMPT},
        {"type": "image_url", "image_url": {"url": f"data:{media_type};base64,{base64.b64encode(image_bytes).decode()}"}},
    ]}]}
    return _post(url, body, "photo")


def _post(url, body, kind):
    """One direct call to the model server (photos, short text questions), logged like the agent's calls. No retry
    here: the callers already try once more (extract) or go on without the model."""
    req, t0 = urllib.request.Request(url, json.dumps(body).encode(), _headers()), time.time()
    try:
        with urllib.request.urlopen(req, timeout=_timeout()) as resp:
            out = json.loads(resp.read())
        trace({"seconds": round(time.time() - t0, 1), "check": kind, "tokens": out.get("usage")})
        return out["choices"][0]["message"]["content"]
    except Exception as e:
        trace({"seconds": round(time.time() - t0, 1), "check": kind, "error": type(e).__name__})
        raise


def ask_text(prompt, max_tokens=8):
    """Short text-only question to the same local model (used for closed-choice suggestions)."""
    url = os.environ["PORTLENS_VLM_URL"].rstrip("/") + "/v1/chat/completions"
    body = {"model": os.environ.get("PORTLENS_VLM_MODEL", "local"), "temperature": 0, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
    return _post(url, body, "text")


def parse(text):
    """Strict shape check; returns None on any deviation."""
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(raw, dict) or any(not isinstance(raw.get(k), t) for k, t in SHAPE.items()):
        return None
    if any(not isinstance(r, dict) or "name" not in r or "value" not in r for r in raw["readings"]):
        return None
    return raw


def extract(image_bytes, media_type):
    """One call plus at most one retry on invalid output (spec §7.1); then give up without guessing."""
    for _ in range(2):
        try:
            raw = parse(_call(image_bytes, media_type))
        except Exception:  # model down or timed out: same plain message as unreadable output
            raw = None
        if raw is not None:
            return raw
    raise DomainError("invalid", "The photo could not be read. Please enter the readings by hand.")


def code_candidates(code, registered):
    if not code:
        return []
    chars = [CONFUSABLE.get(ch, ch) for ch in code.strip().upper()]
    expanded = {"".join(p) for p in itertools.product(*chars)} if len(chars) <= 8 else {code.strip().upper()}
    return sorted(expanded & set(registered))


def _to_celsius(meta, value, unit):
    if meta.get("unit") == "C" and isinstance(unit, str) and unit.strip().upper() in ("F", "°F"):
        return (float(value) - 32) * 5 / 9
    return value


def normalize(raw, registry, registered_codes):
    """Map model output onto canonical keys (alias -> unit -> range). Nothing here is trusted as fact."""
    alias = {a: k for k, m in registry.items() for a in [k, *(m.get("aliases") or []), m["label"].lower()]}
    observations, unmapped, unreadable = [], [], [str(u) for u in raw.get("unreadable") or []]
    for r in raw["readings"]:
        name = str(r["name"]).strip().lower().replace(" ", "_")
        key = alias.get(name) or alias.get(name.replace("_", " "))
        if not key:
            unmapped.append(str(r["name"]))
            continue
        try:
            value = obsmod.normalize_value(registry[key], _to_celsius(registry[key], r["value"], r.get("unit")))
        except (DomainError, ValueError):
            unreadable.append(registry[key]["label"])
            continue
        observations.append({"key": key, "value": value})
    return {"fault_code_candidates": code_candidates(raw.get("fault_code"), registered_codes),
            "model": raw.get("model"), "asset_id": raw.get("asset_id"),
            "observations": observations, "unmapped": unmapped, "unreadable": unreadable}
