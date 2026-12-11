"""HTTP layer. Responses carry `view` (plain English, shown to people) and `refs` (opaque ids for buttons, never shown).

Run: PORTLENS_STORE=storage/portlens.rl uvicorn app.main:app --host 0.0.0.0 --port 8000
Single worker only: the Relate store allows one writer process.
"""
import asyncio
import json
import logging
import os
import threading
import time
import urllib.request
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, File, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from core import auth, conversation, deploy, layer, presenter, sync, wording
from core.audit import chain
from core.common import DomainError, new_id, require_role
from core.agent import triage_agent
from core.experience import novelty
from core.experience import service as exp
from core.graph import repository as repo
from core.incident import observations as obsmod
from core.incident import service as svc
from core.perception import embed, symptoms, vlm
from core.report import service as report
from core.storage import store as storage

ROOT = Path(__file__).resolve().parents[1]
log = logging.getLogger("portlens")
COOKIE = "portlens_session"
STATUS = {"not_found": 404, "forbidden": 403, "conflict": 409, "invalid": 422, "too_many": 429, "busy": 503}
# turns (text or photo) running at once on this server, and how long a new one may wait for a free slot before the
# technician is told it is busy: every model call of a turn (reading the description, the agent, its checks, a photo)
# happens inside one slot, so model traffic stays bounded however many technicians write at once
TURNS_AT_ONCE = int(os.environ.get("PORTLENS_TURNS_AT_ONCE", "4"))
QUEUE_SECONDS = float(os.environ.get("PORTLENS_QUEUE_SECONDS", "20"))
PHOTO_LIMIT = 10 * 1024 * 1024
STAGE = {
    "OPEN": "New — add readings, then run the diagnosis.",
    "AWAITING_EVIDENCE": "Waiting for the requested check.",
    "RECOMMENDED": "A likely cause and a documented procedure are ready.",
    "ESCALATED": "Not enough evidence — choose a repair yourself.",
    "ACTION_RECORDED": "Repair recorded — verify the result.",
    "OUTCOME_VERIFIED": "Result verified — a records manager can save it as knowledge.",
    "CLOSED": "Closed.",
    "CANCELLED": "Cancelled.",
}
ROLE_NAME = {"technician": "Technician", "manager": "Records manager"}
KNOWLEDGE_STATUS = {"VERIFIED_ACTIVE": "In use", "PENDING_REVIEW": "Waiting for review", "QUARANTINED": "On hold",
                    "REVOKED": "Withdrawn", "REJECTED": "Rejected"}


class Login(BaseModel):
    username: str
    password: str


class NewIncident(BaseModel):
    asset_id: str
    fault_code: str
    idempotency_key: str | None = None
    symptom: str = ""
    answers: list[dict[str, str]] = []


class Reading(BaseModel):
    key: str
    value: str | float
    evidence_type: str | None = None
    needs_check: bool = False  # read automatically (description or photo): a person must still confirm it
    heard: bool = False  # understood from the technician's words, not measured: it never rules a cause out


class Answer(BaseModel):
    q: str = Field(max_length=2000)
    a: str = Field(max_length=2000)


class TriageIn(BaseModel):   # bounded: what a browser sends cannot grow a prompt without limit
    asset_id: str
    text: str = Field("", max_length=4000)
    readings: list[Reading] = Field([], max_length=200)
    answers: list[Answer] = Field([], max_length=100)  # follow-up questions the model asked and what the technician said
    fault_code: str | None = None  # a starting point for the assistant, never proof
    keep: bool = False  # save this as the technician's conversation, so it can be put on hold and resumed
    conversation_id: str | None = None
    excluded_causes: list[str] = Field([], max_length=200)  # causes whose repair already failed: set aside (not ruled out) in this conversation
    seq: int | None = None  # the conversation's turn count this screen last saw: a stale window cannot overwrite it


class AcceptIn(BaseModel):
    conversation_id: str
    seq: int
    cause_id: str


class OwnWordIn(BaseModel):  # a word in a technician's own list
    word: str
    model: str = ""      # for remove and promote: as the list gave it
    asset_id: str = ""   # for add: the equipment chosen on the screen
    kind: str = ""
    target: str = ""


class SyncIn(BaseModel):  # from a technician's device
    words: list[dict] = []
    unsure: list[dict] = []
    version: str | None = None


class CommonIn(BaseModel):
    model: str
    word: str
    kind: str
    target: str


class SummaryIn(BaseModel):  # the report summary as the technician checked it
    summary: str = ""


class LookIn(BaseModel):  # a manager watching asks the assistant to look at a part first
    part: str


class WordingIn(BaseModel):  # a manager says what a site wording stands for, or leaves a waiting one out
    word: str = ""
    kind: str = ""
    target: str = ""
    wording_id: str | None = None
    asset_id: str | None = None
    reject: str | None = None
    scope: str = "everyone"  # while stepping in: "everyone" (the site's graph) or "technician" (their own file only)


class Confirm(BaseModel):
    value: str | float | None = None


class ActionIn(BaseModel):
    action_text: str
    procedure_id: str | None = None
    checked: list[str] = []


class AfterReading(BaseModel):
    key: str
    value: str | float


class OutcomeIn(BaseModel):
    result: str
    root_cause_confirmed: bool
    confirmed_cause_id: str | None = None
    reported_cause_text: str | None = None
    after: list[AfterReading] = []


class PromoteIn(BaseModel):
    same_as_cause: str | None = None
    same_as_procedure: str | None = None


class RevokeIn(BaseModel):
    reason: str


class ReviewIn(BaseModel):
    decision: str


class NoteIn(BaseModel):
    text: str
    seen_after_repair: bool | None = None


class ManualIn(BaseModel):
    decision: str
    part: str = ""
    signs: str = ""
    steps: list[str] = []
    safety_checks: list[str] = []
    same_as: str | None = None


_model_seen = {}  # model server address -> (when asked, whether it answered)


def model_answers():
    """Whether the model server answers right now (False when none is set). A short request, remembered for a
    while so health calls do not hammer the server."""
    if not vlm.enabled():
        return False
    url = os.environ["PORTLENS_VLM_URL"].rstrip("/")
    at, ok = _model_seen.get(url, (None, False))
    if at is not None and time.monotonic() - at < float(os.environ.get("PORTLENS_HEALTH_CACHE_SECONDS", "30")):
        return ok
    try:  # /v1/models is part of every OpenAI-compatible server (llama.cpp, vLLM) and costs no generation
        req = urllib.request.Request(url + "/v1/models", headers=vlm._headers())
        with urllib.request.urlopen(req, timeout=float(os.environ.get("PORTLENS_HEALTH_TIMEOUT_SECONDS", "2"))) as r:
            ok = 200 <= r.status < 300
    except Exception:  # refused, timed out or an error answer: all mean it does not answer
        ok = False
    _model_seen[url] = (time.monotonic(), ok)
    return ok


async def read_photo(file):
    """Read an upload piece by piece and stop as soon as it passes the limit, so a huge file never sits in memory."""
    data = bytearray()
    while chunk := await file.read(1024 * 1024):
        data += chunk
        if len(data) > PHOTO_LIMIT:
            raise DomainError("invalid", "Please use a JPEG or PNG photo under 10 MB.")
    return bytes(data)


def create_app(store_path=None, seed_path=None):
    if deploy.problems():   # production mode refuses to start until the site settings are right
        raise RuntimeError("PortLens will not start in production mode: " + " ".join(deploy.problems()))
    store = Path(store_path or os.environ.get("PORTLENS_STORE", "storage/portlens.rl"))
    store.parent.mkdir(parents=True, exist_ok=True)
    if storage.needs_compaction(store):  # spec §13.3: rebuild before opening when the file has bloated
        log.info("compacting store: %s", storage.compact(store))
    db = repo.GraphDB(store)
    layer.ROOT = store.parent / "layers"  # each technician's own Relate file, next to the site's
    repo.ensure_schema(db)
    # the demo merges the synthetic manuals on every start; a production site imports its own (PORTLENS_SEED) and
    # never gets the synthetic data mixed in
    seed = seed_path or os.environ.get("PORTLENS_SEED") or (None if deploy.production() else ROOT / "data/synthetic/seed.json")
    if seed:
        repo.load_seed(db, json.loads(Path(seed).read_text(encoding="utf-8")))
    sessions = auth.Sessions()
    every = float(os.environ.get("PORTLENS_BACKUP_HOURS", "6")) * 3600   # 0: only on shutdown
    keep = int(os.environ.get("PORTLENS_BACKUP_KEEP", "14"))

    def back_up():
        try:
            log.info("backup written: %s", storage.backup_bundle(db, store.parent, layer.all_files(), keep))
        except Exception:
            log.exception("backup failed")

    stop_backups = threading.Event()

    def backups():   # a power cut loses at most `every` of work, not everything since the last clean shutdown
        while not stop_backups.wait(every):
            back_up()

    @asynccontextmanager
    async def lifespan(_):
        if every > 0:
            threading.Thread(target=backups, name="backups", daemon=True).start()
        yield
        stop_backups.set()
        back_up()   # spec §13.5: and on every clean shutdown
        layer.close_all()
        db.close()

    app = FastAPI(title="PortLens", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.db, app.state.sessions = db, sessions

    @app.exception_handler(DomainError)
    async def domain_error(_, e: DomainError):
        return JSONResponse({"message": e.message}, status_code=STATUS[e.kind])

    @app.exception_handler(RequestValidationError)
    async def bad_request(_, e: RequestValidationError):   # never the field names and rules: one plain sentence
        return JSONResponse({"message": "Some of what was sent could not be used (too long, or missing). Please shorten "
                                        "it or start the conversation again."}, status_code=422)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, e: Exception):
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"message": "Something went wrong. The change was not saved."}, status_code=500)

    def actor(request: Request):
        return sessions.actor(request.cookies.get(COOKIE))

    slots, running, running_lock = threading.BoundedSemaphore(TURNS_AT_ONCE), set(), threading.Lock()

    @contextmanager
    def turn_slot(user):
        """One turn at a time per technician (a second window waits its turn instead of mixing in), and at most
        TURNS_AT_ONCE on the server; past QUEUE_SECONDS of waiting the technician is told it is busy."""
        with running_lock:
            if user in running:
                raise DomainError("conflict", "Your last message is still being answered. Please wait for it.")
            running.add(user)
        # every model call of this turn is logged under one id (PORTLENS_TRACE_FILE), with the wait for a slot
        mark, t0 = vlm.TURN.set(new_id()), time.monotonic()
        try:
            if not slots.acquire(timeout=QUEUE_SECONDS):
                vlm.trace({"event": "turn refused: busy", "waited": round(time.monotonic() - t0, 1)})
                raise DomainError("busy", "Many people are using the assistant right now. Please try again in a minute.")
            vlm.trace({"event": "turn start", "user": user, "waited": round(time.monotonic() - t0, 1),
                       "turns_in_progress": len(running), "waiting_for_store": db.waiting()})
            try:
                yield
            finally:
                slots.release()
                vlm.trace({"event": "turn end", "seconds": round(time.monotonic() - t0, 1)})
        finally:
            vlm.TURN.reset(mark)
            with running_lock:
                running.discard(user)

    async def still_open(request: Request):
        """A stream goes on only while the screen is open and its sign-in is still valid (not signed out or expired)."""
        try:
            sessions.actor(request.cookies.get(COOKIE))
        except DomainError:
            return False
        return not await request.is_disconnected()

    def _check_incident_access(inc, a):
        if a["role"] != "manager" and inc.get("opened_by") != a["username"]:
            raise DomainError("forbidden", "You can only access your own incidents.")

    def owner_or_manager(iid: str, a=Depends(actor)):
        """The signed-in person, when the incident is theirs or they are a manager."""
        inc = repo.get(db, "Incident", iid)
        if not inc:
            raise DomainError("not_found", "This incident does not exist.")
        _check_incident_access(inc, a)
        return a

    @app.get("/")
    def index():
        return FileResponse(ROOT / "app/static/index.html")

    # shortcut: failed sign-ins are counted in this process only and forgotten on restart; fine for the single
    # worker this app runs as, move to the store if it ever runs as several processes
    fails, fails_lock = {}, threading.Lock()

    @app.post("/api/login")
    def login(body: Login, request: Request, response: Response):
        limits = {("name", body.username): int(os.environ.get("PORTLENS_LOGIN_MAX_FAILS", "5")),
                  ("address", request.client.host if request.client else ""):
                      int(os.environ.get("PORTLENS_LOGIN_MAX_FAILS_PER_ADDRESS", "20"))}
        with fails_lock:
            cut = time.time() - float(os.environ.get("PORTLENS_LOGIN_WINDOW_SECONDS", "300"))
            for k in list(fails):  # forget failures older than the window
                fails[k] = [t for t in fails[k] if t > cut]
                if not fails[k]:
                    del fails[k]
            if any(len(fails.get(k, [])) >= n for k, n in limits.items()):
                raise DomainError("too_many", "Too many sign-in attempts. Please wait a few minutes and try again.")
        try:
            token = sessions.login(db, body.username, body.password)
        except DomainError:
            with fails_lock:
                for k in limits:
                    fails.setdefault(k, []).append(time.time())
            raise
        with fails_lock:
            fails.pop(("name", body.username), None)
        # Secure only over https (directly, or behind an https proxy that PORTLENS_HTTPS=1 declares): plain http
        # on a developer's machine would otherwise never get its cookie back
        secure = request.url.scheme == "https" or os.environ.get("PORTLENS_HTTPS") == "1"
        response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=secure,
                            max_age=auth.SESSION_SECONDS)
        return {"view": {"message": "Signed in."}}

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        sessions.logout(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE)
        return {"view": {"message": "Signed out."}}

    @app.get("/api/me")
    def me(a=Depends(actor)):
        return {"view": {"name": a["username"], "role": ROLE_NAME[a["role"]]}, "refs": {"role": a["role"]}}

    @app.get("/api/repairs/to-check")
    def repairs_to_check(a=Depends(actor)):
        """Repairs whose result was checked, waiting for a records manager to decide on reuse (not their own)."""
        require_role(a, "manager")
        rows = db.query("MATCH (i:Incident {status: 'OUTCOME_VERIFIED'}) WHERE i.opened_by <> $u "
                        "RETURN i.id AS id, i.asset_id AS asset, i.fault_key AS fault, i.opened_by AS by, "
                        "i.opened_at AS at ORDER BY at DESC", {"u": a["username"]})
        return {"view": {"items": [f"{r['asset']} · fault {r['fault'].split(':', 1)[-1]} · repaired by {r['by']} "
                                   f"on {r['at'][:10]}" for r in rows]},
                "refs": {"items": [r["id"] for r in rows]}}

    @app.get("/api/alive")
    def alive():
        """Liveness: the process answers. Touches neither the store nor the model, so it is cheap to poll."""
        return {"view": {"alive": True}}

    checked = {}   # the full audit-chain check, remembered for a while: it reads every record

    def chain_ok():
        at, bad = checked.get("chain", (None, None))
        if at is None or time.monotonic() - at > float(os.environ.get("PORTLENS_HEALTH_CACHE_SECONDS", "30")):
            at, bad = time.monotonic(), chain.verify(db)
            checked["chain"] = (at, bad)
        return bad

    @app.get("/api/health")
    def health():
        """Readiness: ready only when the records are intact, storage is not full, and a configured model server
        answers (with none configured, the graph's own steps answer, which is ready)."""
        n, r = repo.counts(db)
        bad, cap, answers = chain_ok(), storage.capacity(store), model_answers()
        ready = bad is None and cap["level"] != "propose_archive" and (answers or not vlm.enabled())
        # vlm: a model server is set; model_answers: it answered just now; meaning_search: search by meaning is on
        return {"view": {"ready": ready, "knowledge_items": n, "links": r, "vlm": vlm.enabled(),
                         "model_answers": answers, "meaning_search": embed.enabled(),
                         "records": presenter.chain_status(bad), "storage": presenter.storage_status(cap),
                         "waiting_for_store": db.waiting()}}

    @app.get("/api/options")
    def options(a=Depends(actor)):
        assets = db.query("MATCH (e:Equipment)-[:INSTANCE_OF]->(m:EquipmentModel)-[:HAS_FAULT]->(f:FaultCode) "
                          "RETURN e.asset_id AS asset, m.model AS model, collect(f.code) AS codes ORDER BY asset")
        reg = obsmod.key_registry(db)
        keys = [{"key": k, "label": m["label"], "unit": m.get("unit"), "type": m["type"], "values": m.get("values")}
                for k, m in sorted(reg.items(), key=lambda kv: kv[1]["label"])]
        return {"view": {"assets": assets, "readings": keys, "own_question": triage_agent.ASKS}}

    @app.post("/api/incidents")
    def new_incident(body: NewIncident, a=Depends(actor)):
        iid = svc.create_incident(db, a, body.asset_id, body.fault_code, idempotency_key=body.idempotency_key,
                                  symptom=body.symptom,
                                  talk=[x for x in body.answers if x.get("q") and x.get("a")])
        return {"view": {"message": "Incident opened."}, "refs": {"incident_id": iid}}

    def incident_view(iid):
        inc = repo.get(db, "Incident", iid)
        if not inc:
            raise DomainError("not_found", "This incident does not exist.")
        lab = presenter.labels(db)
        readings, conflicts = [], []
        for phase in ("before", "after"):
            current, _ = obsmod.current(db, iid, phase)
            for key, o in current.items():
                if o["status"] == "CONFLICT":
                    continue
                name, shown = presenter._value(lab, key, o["value"])
                readings.append({"label": name, "value": shown, "after_repair": phase == "after",
                                 "needs_check": o["status"] == "EXTRACTED"})
        for r in db.query("MATCH (:Incident {id: $id})-[:HAS_OBSERVATION]->(o:Observation) "
                          "WHERE o.verification_status IN ['CONFLICT', 'EXTRACTED'] RETURN properties(o) AS o", {"id": iid}):
            name, shown = presenter._value(lab, r["o"]["key"], r["o"]["value"])
            conflicts.append({"label": name, "value": shown, "observation_id": r["o"]["id"]})
        # §6.6 step 1: pick from what the graph already knows for this fault before typing free text
        q = lambda s, p: db.query(s, p)  # noqa: E731
        causes = [c for c in novelty.candidates(q, inc["fault_key"], "cause") if c["origin"] != "field"]
        procs = [c for c in novelty.candidates(q, inc["fault_key"], "action") if c["origin"] != "field"]
        return {"view": {"equipment": inc["asset_id"], "model": inc["model_id"],
                         "fault_code": inc["fault_key"].split(":")[1], "stage": STAGE[inc["status"]],
                         "readings": readings, "to_confirm": [{k: c[k] for k in ("label", "value")} for c in conflicts],
                         "cause_choices": [c["label"] for c in causes],
                         "repair_choices": [p["label"] for p in procs]},
                "refs": {"incident_id": iid, "status": inc["status"],
                         "to_confirm": [c["observation_id"] for c in conflicts],
                         "cause_ids": [c["id"] for c in causes], "repair_ids": [p["id"] for p in procs]}}


    @app.get("/api/incidents/{iid}")
    def get_incident(iid: str, a=Depends(owner_or_manager)):
        return incident_view(iid)

    @app.post("/api/incidents/{iid}/observations")
    def add_reading(iid: str, body: Reading, a=Depends(owner_or_manager)):
        svc.add_observation(db, a, iid, body.key, body.value, evidence_type=body.evidence_type,
                            **({"status": "EXTRACTED", "source": "triage"} if body.needs_check else {}))
        return incident_view(iid)

    @app.post("/api/incidents/{iid}/observations/{oid}/confirm")
    def confirm(iid: str, oid: str, body: Confirm, a=Depends(owner_or_manager)):
        svc.confirm_observation(db, a, iid, oid, body.value)
        return incident_view(iid)

    @app.post("/api/incidents/{iid}/photo")
    async def photo(iid: str, file: UploadFile = File(...), a=Depends(owner_or_manager)):
        data = await read_photo(file)
        return await asyncio.to_thread(photo_read, iid, data, file.content_type, a)

    def photo_read(iid, data, content_type, a):
        with turn_slot(a["username"]):
            return photo_saved(iid, data, content_type, a)

    def photo_saved(iid, data, content_type, a):
        eid = svc.add_evidence(db, a, iid, data, content_type, store.parent)
        notes = ["Photo saved."]
        if vlm.enabled():
            codes = [r["c"] for r in db.query("MATCH (f:FaultCode) RETURN f.code AS c")]
            read = vlm.normalize(vlm.extract(data, content_type), obsmod.key_registry(db), codes)
            for o in read["observations"]:
                svc.add_observation(db, a, iid, o["key"], o["value"], status="EXTRACTED", source="vlm", evidence_id=eid)
            notes.append(f"{len(read['observations'])} reading(s) found. Please check them before they are used to "
                         "rule anything out.")
            if read["unreadable"]:
                notes.append("Could not read: " + ", ".join(read["unreadable"]) + ".")
        return {**incident_view(iid), "notes": notes}

    def triage_view(asset_id, typed, read, note=None, text="", answers=(), fault_code=None, memory=None, owner=None,
                    stopped=None, excluded=(), progress=None, started=None):
        model = db.query("MATCH (e:Equipment {asset_id: $a}) RETURN e.model_id AS m", {"a": asset_id})
        if not model:
            raise DomainError("not_found", "This equipment is not registered.")
        registry = obsmod.key_registry(db)
        obs = {}
        for o in read:  # automatic readings first; anything the technician typed wins
            obs[o["key"]] = {"value": o["value"], "status": "EXTRACTED"}
        for r in typed:
            if r.key not in registry:
                raise DomainError("invalid", "This reading is not known for this equipment.")
            # read automatically and not yet checked by a person: kept, but never used to rule a cause out
            obs[r.key] = {"value": obsmod.normalize_value(registry[r.key], r.value),
                          "status": "EXTRACTED" if r.needs_check else "CONFIRMED",
                          **({"heard": True} if r.heard else {})}
        history = [{"q": x.q, "a": x.a} for x in answers]
        # the agent chooses its own steps; without a model the fixed steps answer
        t = triage_agent.run(db, model[0]["m"], obs, text, history, callbacks=vlm.tracing(), fault_code=fault_code,
                             memory=memory, owner=owner, stopped=stopped,
                             excluded=list(excluded), progress=progress, started=started)
        vlm.trace({"event": "turn result", "stage": t["stage"], "by_model": bool(t.get("agent")),
                   "steps": len(t.get("trace") or []), "manual": model[0]["m"]})
        view = presenter.triage(t, obs, presenter.labels(db), note)
        # what was taken from the technician's own words this turn, so they can say at once that it is wrong
        view["understood"] = presenter.understood(t, presenter.labels(db))
        # where the guidance comes from: the technician can open the manual page and read it themselves
        src = manual_source(t["cause"]["cause_id"]) if t["stage"] in ("ready", "likely") else None
        view["source"] = f"Manual page {src['page']}" if src else None
        proc = procedure_of(t["cause"]["cause_id"]) if t["stage"] in ("ready", "likely") else None
        view["needs"] = presenter.needs(db.query(
            "MATCH (p:Procedure {id: $p}) "
            "OPTIONAL MATCH (p)-[:NEEDS_PART]->(x:Part) OPTIONAL MATCH (p)-[:NEEDS_TOOL]->(y:Tool) "
            "RETURN p.minutes AS minutes, p.verify AS verify, collect(DISTINCT x.name) AS parts, "
            "collect(DISTINCT y.name) AS tools LIMIT 1", {"p": proc["id"]})) if proc else []
        return {"view": view, "memory": t.get("memory"), "unsure": t.get("unsure") or [], "model": model[0]["m"],
                "refs": {"stage": t["stage"], "heard": t.get("heard") or [], "noted": t.get("noted") or [], "unheard": t.get("unheard") or [], "source": src and {"asset_id": asset_id, "page": src["page"]},
                         "fault_code": t["cause"]["fault_code"] if t["stage"] in ("ready", "likely") else None,
                         "cause_id": t["cause"]["cause_id"] if t["stage"] in ("ready", "likely") else None,
                         # the repair's name only: its steps come after the technician accepts the cause
                         "procedure": proc and {"id": proc["id"], "title": proc["title"]},
                         "question": None if not t.get("question") else
                         {"follow_up": t["question"]["text"]} if t["question"].get("model") else
                         {"key": t["question"]["key"], "values": t["question"]["values"]},
                         "readings": [{"key": k, **v} for k, v in obs.items()]}}

    def procedure_of(cause_id):
        """The approved repair for a cause, step by step, for the technician to follow in the conversation."""
        return repo.current_procedure(db, cause_id)

    def manual_source(cause_id):
        """The manual page a cause's procedure is documented on, when the manual's text is on file."""
        proc = repo.current_procedure(db, cause_id)   # the same version the steps come from
        rows = proc and db.query("MATCH (:Procedure {id: $p})-[:SUPPORTED_BY]->(s:SourceSection)-[:PART_OF]->"
                                 "(m:ManualVersion) WHERE m.source IS NOT NULL AND s.page IS NOT NULL "
                                 "RETURN s.page AS page, m.source AS source LIMIT 1", {"p": proc["id"]})
        return rows[0] if rows else None

    @app.get("/api/manual/page")
    def manual_page(asset_id: str, page: int, a=Depends(actor)):
        rows = db.query("MATCH (:Equipment {asset_id: $a})-[:INSTANCE_OF]->(:EquipmentModel)<-[:APPLIES_TO]-(m:ManualVersion) "
                        "WHERE m.source IS NOT NULL RETURN m.source AS source LIMIT 1", {"a": asset_id})
        path = Path(rows[0]["source"]) if rows else None
        if not path or not path.is_file():
            raise DomainError("not_found", "The manual text for this equipment is not on file.")
        parts = path.read_text(encoding="utf-8").split("<!-- page ")
        body = next((p.split("-->", 1)[1].strip() for p in parts[1:] if p.split(" ", 1)[0] == str(page)), None)
        if body is None:
            raise DomainError("not_found", "That page is not in the manual.")
        return {"view": {"title": f"Manual page {page}", "text": body}}

    def map_wordings(out, body, a, tasks):
        """Real-time graph mapping: words the assistant was not sure about go to the managers at once, with the
        technician's own explanation when they give one. Nothing is linked until a manager approves."""
        last = body.answers[-1] if body.answers else None
        for w in out["unsure"]:
            wording.note(db, out["model"], w, last.a if last else body.text, a["username"])
        if last:  # their explanation is kept at once; the model's proposal of a part or sign follows after the reply
            wording.explained(db, out["model"], last.q, last.a)
            if vlm.chat_model():
                tasks.add_task(guess_wording, out["model"], last.q, last.a)

    def guess_wording(model, question, answer):
        """The model refines their explanation into a part or sign; the manager confirms or changes it."""
        try:
            near = (embed.search(db, answer, model) or {}).get("nearest_signs", [])
            wording.explained(db, model, question, answer, nearest=near, guess_only=True,
                              ask=lambda p: vlm.ask_text(p, max_tokens=6))
        except Exception:  # a help for the manager only: never an error after the technician has their answer
            log.warning("wording proposal failed", exc_info=log.isEnabledFor(logging.DEBUG))

    @app.get("/api/wordings")
    def wordings(asset_id: str | None = None, a=Depends(actor)):
        rows = wording.pending(db, a)
        mine = db.query("MATCH (e:Equipment {asset_id: $a}) RETURN e.model_id AS m", {"a": asset_id}) if asset_id else []
        lists = {m: wording.targets(db, m) for m in {r["model_scope"] for r in rows} | {x["m"] for x in mine}}
        return {"view": {"items": [{"word": r["text"], "said": r["said"], "explained": r.get("explained") or "",
                                    "asked": f"asked about {r['asked']} time(s)",
                                    "suggested": r.get("guess") or "", "suggested_kind": r.get("guess_kind") or "",
                                    "parts": lists[r["model_scope"]]["part"], "signs": lists[r["model_scope"]]["sign"]}
                                   for r in rows],
                         "parts": lists[mine[0]["m"]]["part"] if mine else [],
                         "signs": lists[mine[0]["m"]]["sign"] if mine else []},
                "refs": {"ids": [r["id"] for r in rows]}}

    @app.get("/api/wordings/answers")
    def wording_answers(a=Depends(actor)):
        """What a manager has just explained about words this technician used: shown to them once."""
        return {"view": {"messages": [f"A manager explained \"{x['word']}\": it stands for {x['means']}. The assistant "
                                      "knows it from your next answer." for x in wording.answered(db, a["username"])]}}

    @app.get("/api/wordings/stream")
    def wording_stream(request: Request, a=Depends(actor)):
        """Push to the manager's open screen (server-sent events): one line whenever the waiting list changes.
        The wait runs in a thread only while it waits; the stream ends when the screen closes."""
        async def events():  # managers hear of new words, technicians of a manager's answer
            seen = -1
            while await still_open(request):
                now = await asyncio.to_thread(wording.wait, seen)
                yield "data: changed\n\n" if now != seen else ": still here\n\n"   # a comment line keeps the link open
                seen = now
        return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.post("/api/wordings")
    def wording_add(body: WordingIn, a=Depends(actor)):
        if body.reject:
            wording.reject(db, a, body.reject)
            return {"view": {"message": "Left out. The assistant will ask again if it comes up."}}
        model = repo.get(db, "Wording", body.wording_id)["model_scope"] if body.wording_id and repo.get(
            db, "Wording", body.wording_id) else None
        if not model:
            found = db.query("MATCH (e:Equipment {asset_id: $a}) RETURN e.model_id AS m", {"a": body.asset_id})
            if not found:
                raise DomainError("not_found", "Choose the equipment first.")
            model = found[0]["m"]
        wording.approve(db, a, model, body.word, body.kind, body.target)
        return {"view": {"message": f"Saved. From now on the assistant knows what \"{' '.join(body.word.split())}\" means."}}

    working, working_changed = {}, threading.Condition()   # technician -> steps of the turn running now

    def told(user, line=None):
        """A step of their running turn (None: a new turn starts), for the progress stream."""
        with working_changed:
            working[user] = [] if line is None else working.get(user, []) + [line]
            working_changed.notify_all()

    def steps_since(user, seen, timeout=20):
        with working_changed:
            working_changed.wait_for(lambda: len(working.get(user, [])) != seen, timeout)
            return list(working.get(user, []))

    @app.get("/api/triage/progress")
    def triage_progress(request: Request, a=Depends(actor)):
        """While their turn runs, each step the assistant takes, in plain words, as server-sent events."""
        async def events():
            seen = len(working.get(a["username"], []))
            while await still_open(request):
                now = await asyncio.to_thread(steps_since, a["username"], seen)
                if len(now) < seen:   # a new turn started
                    seen = 0
                for line in now[seen:]:
                    yield "data: " + json.dumps({"step": line}) + "\n\n"
                if len(now) == seen:
                    yield ": still here\n\n"
                seen = len(now)
        return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.post("/api/triage")
    def triage(body: TriageIn, tasks: BackgroundTasks, a=Depends(actor)):
        with turn_slot(a["username"]):
            return triage_turn(body, tasks, a, time.monotonic())

    def triage_turn(body, tasks, a, started):
        # the description is read for readings on the first turn only; later turns carry them in body.readings
        read = symptoms.extract(body.text, obsmod.key_registry(db)) if body.text.strip() and not body.answers \
            else {"observations": []}
        if not body.keep:
            out = triage_view(body.asset_id, body.readings, read["observations"], text=body.text, answers=body.answers,
                              fault_code=body.fault_code, owner=a["username"], excluded=body.excluded_causes,
                              started=started)
            map_wordings(out, body, a, tasks)
            return {"view": out["view"], "refs": out["refs"]}
        cid = body.conversation_id
        if not cid and conversation.mine(db, a["username"], "active"):  # refuse before the model is asked anything
            raise DomainError("conflict", "You already have a conversation in progress. Continue it, or put it on "
                                          "hold before you start another.")
        before = next((c for c in conversation.mine(db, a["username"], "active") if c["id"] == cid), None) if cid else None
        if before and before["asset_id"] != body.asset_id:   # the conversation's equipment is the server's record
            raise DomainError("invalid", "This conversation is about other equipment. Start a new one for this one.")
        conversation.check_seq(before, body.seq)   # a window showing an older turn cannot overwrite a newer one
        request = body.model_dump(exclude={"keep", "conversation_id", "seq"})
        # what this turn answers is kept first: a turn a manager stops is made again from it when they are done
        stopped = conversation.start_turn(db, a["username"], cid, request, before["memory"]) if before else None
        if before and before.get("paused_by"):  # stopped by a manager: nothing is asked of the model meanwhile
            raise DomainError("conflict", conversation.PAUSED)
        told(a["username"])
        try:
            out = triage_view(body.asset_id, body.readings, read["observations"], text=body.text, answers=body.answers,
                              fault_code=body.fault_code, memory=before and before["memory"], owner=a["username"],
                              stopped=stopped, excluded=body.excluded_causes,
                              progress=lambda line: told(a["username"], line), started=started)
        except triage_agent.Stopped:   # a manager stepped in while it was running
            raise DomainError("conflict", conversation.PAUSED)
        map_wordings(out, body, a, tasks)
        cid = conversation.keep(db, a["username"], cid, request, {"view": out["view"], "refs": out["refs"]}, out["memory"],
                                before=before and before["memory"], seq=body.seq)
        return {"view": out["view"], "refs": {**out["refs"], "conversation_id": cid,
                                              "seq": conversation.get(db, cid).get("seq") or 0}}

    @app.post("/api/triage/accept")
    def accept(body: AcceptIn, a=Depends(actor)):
        """The technician accepts the cause found, recorded on the server with the repair version; then its steps."""
        proc = repo.current_procedure(db, body.cause_id)
        conversation.accept(db, a["username"], body.conversation_id, body.seq, body.cause_id, proc and proc["id"])
        return {"view": {"message": "Recorded that you accept this cause. Follow your site's permit and isolation "
                                    "rules before you start: accepting it does not authorise the work."},
                "refs": {"procedure": proc}}

    # a manager watching: every conversation in progress, where its diagnosis stands, and two ways to step in
    def rerun(cid):
        """Run the conversation's last turn again on the graph as it is now, from the memory it started from (with
        what a manager pointed at), and let the conversation go on."""
        c = conversation.get(db, cid)
        req, before = c["request"], c["before"] or {}
        read = symptoms.extract(req["text"], obsmod.key_registry(db)) if req.get("text", "").strip() else {"observations": []}
        out = triage_view(req["asset_id"], [Reading(**r) for r in req.get("readings", [])], read["observations"],
                          text=req.get("text", ""), answers=[Answer(**x) for x in req.get("answers", [])],
                          fault_code=req.get("fault_code"), memory=before or None, owner=c["owner"],
                          excluded=req.get("excluded_causes") or ())
        conversation.keep(db, c["owner"], cid, req, {"view": out["view"], "refs": out["refs"]}, out["memory"],
                          before=before or None, revised=True)

    def stopped(cid, a):
        """A manager changes the graph for a conversation only after stopping the assistant on it."""
        require_role(a, "manager")
        c = conversation.get(db, cid)
        if not c.get("paused_by"):
            raise DomainError("conflict", "Stop the assistant on this conversation first.")
        model = db.query("MATCH (e:Equipment {asset_id: $a}) RETURN e.model_id AS m", {"a": c["asset_id"]})
        if not model:
            raise DomainError("not_found", "This equipment is not registered.")
        return model[0]["m"]

    @app.get("/api/live")
    def live(a=Depends(actor)):
        require_role(a, "manager")
        rows = conversation.active(db)
        models = {r["asset_id"]: (db.query("MATCH (e:Equipment {asset_id: $a}) RETURN e.model_id AS m",
                                           {"a": r["asset_id"]}) or [{"m": None}])[0]["m"] for r in rows}
        lists = {m: wording.targets(db, m) for m in set(models.values()) if m}
        return {"view": {"items": [presenter.live(c, lists.get(models[c["asset_id"]], {"part": [], "sign": []}))
                                   for c in rows]},
                "refs": {"ids": [c["id"] for c in rows]}}

    # stepping in: stop the assistant, change the graph (any number of times), then let it go on: the last turn is
    # made again once, on the changed graph
    @app.post("/api/live/{cid}/stop")
    def live_stop(cid: str, a=Depends(actor)):
        require_role(a, "manager")
        conversation.pause(db, cid, a["username"])
        return {"view": {"message": "Stopped. The technician is asked to wait. Make your changes, then let it go on."}}

    @app.post("/api/live/{cid}/look")
    def live_look(cid: str, body: LookIn, a=Depends(actor)):
        if body.part not in wording.targets(db, stopped(cid, a))["part"]:
            raise DomainError("invalid", "Choose the part from the list.")
        conversation.point(db, cid, f'the part "{body.part}"')   # this conversation only; never rules a cause out
        return {"view": {"message": f"Noted: the assistant will look at the {body.part} first."}}

    @app.post("/api/live/{cid}/word")
    def live_word(cid: str, body: WordingIn, a=Depends(actor)):
        model, word = stopped(cid, a), " ".join(body.word.split())
        if body.scope == "technician":   # into this technician's own file only
            owner = conversation.get(db, cid)["owner"]
            layer.add(db, a, owner, model, word, body.kind, body.target)
            conversation.linked(db, cid, word, body.target if body.kind == "part" else None)
            return {"view": {"message": f"Saved for {owner} only: \"{word}\"."}}
        wording.approve(db, a, model, word, body.kind, body.target)
        conversation.linked(db, cid, word, body.target if body.kind == "part" else None)
        return {"view": {"message": f"Saved for everyone: \"{word}\"."}}

    # each technician's own words: they see and change what they added; managers see and change everyone's
    def own_view(owner):
        rows = layer.items(owner)
        return ({"items": [f"\"{w['word']}\" stands for {w['means']} (added by "
                           f"{'you' if w['added_by'] == owner else 'a manager'})" for w in rows]},
                {"items": [{"word": w["word"], "model": w["model"]} for w in rows]})

    @app.get("/api/words/mine")
    def my_words(a=Depends(actor)):
        view, refs = own_view(a["username"])
        return {"view": view, "refs": refs}

    @app.post("/api/words/mine/remove")
    def my_word_remove(body: OwnWordIn, a=Depends(actor)):
        layer.remove(db, a, a["username"], body.model, body.word)
        return {"view": {"message": "Removed from your words."}}

    @app.post("/api/sync")
    def sync_device(body: SyncIn, a=Depends(actor)):
        """A technician's device: its copy of their own words and its unsure words in; the merged words and, when
        the site's graph changed, the new copy out."""
        return sync.receive(db, a["username"], body.words, body.unsure, body.version, actor=a)

    @app.get("/api/words/common")
    def common_words(a=Depends(actor)):
        """Words in the technicians' own lists, gathered: how many people use each with each meaning, and how often."""
        require_role(a, "manager")
        people = [r["u"] for r in db.query("MATCH (u:User {role: 'technician'}) RETURN u.username AS u")]
        seen = {}
        for p in people:
            for w in layer.items(p):
                g = seen.setdefault((w["model"], w["word"].lower()), {"word": w["word"], "model": w["model"], "means": {}})
                m = g["means"].setdefault((w["kind"], w["means"]), {"people": [], "uses": 0})
                m["people"].append(p)
                m["uses"] += w.get("uses") or 0
        rows = sorted(seen.values(), key=lambda g: -sum(len(m["people"]) for m in g["means"].values()))
        view = [{"word": g["word"], "split": len(g["means"]) > 1, "means": [
            f"{t}: {len(m['people'])} {'person' if len(m['people']) == 1 else 'people'} ({', '.join(m['people'])}), "
            f"used {m['uses']} times" for (_, t), m in sorted(g["means"].items(), key=lambda x: -len(x[1]["people"]))]}
            for g in rows]
        refs = [{"model": g["model"], "word": g["word"], "means": [{"kind": k, "target": t} for (k, t), _ in sorted(
            g["means"].items(), key=lambda x: -len(x[1]["people"]))]} for g in rows]
        return {"view": {"items": view}, "refs": {"items": refs}}

    @app.post("/api/words/common/approve")
    def common_approve(body: CommonIn, a=Depends(actor)):
        """For everyone: into the site's graph, and out of every technician's own list where it means the same."""
        require_role(a, "manager")
        wording.approve(db, a, body.model, body.word, body.kind, body.target)
        for p in [r["u"] for r in db.query("MATCH (u:User {role: 'technician'}) RETURN u.username AS u")]:
            for w in layer.items(p, body.model):
                if w["word"].lower() == body.word.lower() and w["means"] == body.target:
                    layer.remove(db, a, p, body.model, w["word"])
        return {"view": {"message": f"\"{body.word}\" now holds for everyone."}}

    @app.get("/api/words/people")
    def people_words(a=Depends(actor)):
        require_role(a, "manager")
        people = [r["u"] for r in db.query("MATCH (u:User {role: 'technician'}) RETURN u.username AS u ORDER BY u")]
        views = [own_view(p) for p in people]
        return {"view": {"people": [{"technician": p, **v} for p, (v, _) in zip(people, views)]},
                "refs": {"people": [{"technician": p, **r} for p, (_, r) in zip(people, views)]}}

    def model_of(asset_id):
        found = db.query("MATCH (e:Equipment {asset_id: $a}) RETURN e.model_id AS m", {"a": asset_id})
        if not found:
            raise DomainError("not_found", "Choose the equipment first.")
        return found[0]["m"]

    @app.post("/api/words/people/{owner}/{what}")
    def people_word_change(owner: str, what: str, body: OwnWordIn, a=Depends(actor)):
        require_role(a, "manager")
        if what == "add":
            layer.add(db, a, owner, model_of(body.asset_id), body.word, body.kind, body.target)
            return {"view": {"message": f"Added to {owner}'s words."}}
        if what == "remove":
            layer.remove(db, a, owner, body.model, body.word)
            return {"view": {"message": f"Removed from {owner}'s words."}}
        if what == "promote":   # into the site's graph, for everyone
            w = next((x for x in layer.items(owner, body.model) if x["word"] == body.word), None)
            if not w:
                raise DomainError("not_found", "That word is not in the list any more.")
            wording.approve(db, a, w["model"], w["word"], w["kind"], w["means"])
            layer.remove(db, a, owner, w["model"], w["word"])
            return {"view": {"message": f"\"{w['word']}\" now holds for everyone."}}
        raise DomainError("not_found", "That is not possible.")

    @app.post("/api/live/{cid}/go")
    def live_go(cid: str, a=Depends(actor)):
        stopped(cid, a)
        rerun(cid)
        return {"view": {"message": "The assistant went on with your changes. The technician has its new answer."}}

    @app.get("/api/conversations")
    def conversations(a=Depends(actor)):
        now = conversation.mine(db, a["username"], "active")
        held = conversation.mine(db, a["username"], "on_hold")
        label = lambda c: f"{c['asset_id']}: {c['text'] or 'no description'}"  # noqa: E731
        return {"view": {"active": label(now[0]) if now else None, "on_hold": [label(c) for c in held]},
                "refs": {"active": now[0] and {"id": now[0]["id"], "request": now[0]["request"], "last": now[0]["last"],
                                              "revised": now[0].get("revised") or 0, "seq": now[0].get("seq") or 0,
                                              "paused": bool(now[0].get("paused_by"))}
                         if now else None, "on_hold": [c["id"] for c in held]}}

    @app.post("/api/conversations/{cid}/{to}")
    def conversation_move(cid: str, to: str, a=Depends(actor)):
        words = {"hold": ("on_hold", "Put on hold. You can pick it up again from the list."),
                 "resume": ("active", "Resumed."), "close": ("closed", "Closed.")}
        if to not in words:
            raise DomainError("not_found", "That is not possible.")
        conversation.move(db, a["username"], cid, words[to][0])
        return {"view": {"message": words[to][1]}}

    @app.post("/api/triage/photo")
    async def triage_photo(asset_id: str, file: UploadFile = File(...), conversation_id: str | None = None,
                           keep: bool = False, a=Depends(actor)):
        if not vlm.enabled():
            raise DomainError("invalid", "Photo reading is not available. Please describe what you see.")
        if file.content_type not in ("image/jpeg", "image/png"):
            raise DomainError("invalid", "Please use a JPEG or PNG photo under 10 MB.")
        data = await read_photo(file)
        return await asyncio.to_thread(triage_photo_turn, asset_id, data, file.content_type, conversation_id, keep, a)

    def triage_photo_turn(asset_id, data, content_type, conversation_id, keep, a):
        with turn_slot(a["username"]):
            return triage_photo_read(asset_id, data, content_type, conversation_id, keep, a, time.monotonic())

    def triage_photo_read(asset_id, data, content_type, conversation_id, keep, a, started):
        codes = [r["c"] for r in db.query("MATCH (f:FaultCode) RETURN f.code AS c")]
        read = vlm.normalize(vlm.extract(data, content_type), obsmod.key_registry(db), codes)
        note = f"Fault code on the screen: {read['fault_code_candidates'][0]}." if read["fault_code_candidates"] else None
        # one clear code on the screen becomes the assistant's starting point; an ambiguous read does not
        code = read["fault_code_candidates"][0] if len(read["fault_code_candidates"]) == 1 else None
        before = next((c for c in conversation.mine(db, a["username"], "active") if c["id"] == conversation_id),
                      None) if conversation_id else None
        if not before:
            out = triage_view(asset_id, [], read["observations"], note, fault_code=code, started=started)
            return {"view": out["view"], "refs": out["refs"]}
        if before.get("paused_by"):   # stopped by a manager: a photo waits like a message does
            raise DomainError("conflict", conversation.PAUSED)
        # the live conversation goes on with the photo's readings added to what it already had
        req = dict(before["request"])
        # the photo's readings stay in the conversation for the next turns, unchecked until a person confirms them;
        # a reading a person gave is never replaced by one read from a photo
        given = {r["key"] for r in req.get("readings", []) if not r.get("needs_check")}
        req["readings"] = [r for r in req.get("readings", []) if r["key"] not in {o["key"] for o in read["observations"]}
                           or r["key"] in given] + [{"key": o["key"], "value": o["value"], "needs_check": True}
                                                    for o in read["observations"] if o["key"] not in given]
        if code and not req.get("fault_code"):
            req["fault_code"] = code
        typed = [Reading(**r) for r in req.get("readings", [])]
        stopped = conversation.start_turn(db, a["username"], conversation_id, req, before["memory"])
        try:
            out = triage_view(asset_id, typed, read["observations"], note, text=req.get("text", ""),
                              answers=[Answer(**x) for x in req.get("answers", [])],
                              fault_code=code or req.get("fault_code"), memory=before["memory"], owner=a["username"],
                              excluded=req.get("excluded_causes") or (), stopped=stopped, started=started)
        except triage_agent.Stopped:   # a manager stepped in while it was running
            raise DomainError("conflict", conversation.PAUSED)
        if keep:
            conversation.keep(db, a["username"], conversation_id, req, {"view": out["view"], "refs": out["refs"]},
                              out["memory"], before=before["memory"])
        return {"view": out["view"], "refs": {**out["refs"], "conversation_id": conversation_id,
                                              "seq": conversation.get(db, conversation_id).get("seq") or 0}}

    @app.post("/api/incidents/{iid}/notes")
    def note(iid: str, body: NoteIn, a=Depends(owner_or_manager)):
        after = svc.add_note(db, a, iid, body.text, body.seen_after_repair)
        return {"view": {"message": "Noted. It will be in the report as something seen after the repair." if after
                         else "Noted. It will be in the report."}}

    @app.post("/api/incidents/{iid}/diagnose")
    def run(iid: str, a=Depends(owner_or_manager)):
        d = svc.run_diagnosis(db, a, iid)
        current, _ = obsmod.current(db, iid)
        lab = presenter.labels(db)
        r = d["result"]
        return {"view": presenter.diagnosis(d, current, lab),
                "refs": {"incident_id": iid, "status": d["incident"]["status"],
                         "evidence_type": r.get("evidence"),
                         "procedures": [{"id": p["id"], "title": p["title"], "safety_checks": p["preconditions"]}
                                        for p in d["procedures"]],
                         "causes": [{"id": c, "label": lab["cause"][c]} for c in r["scored"]]}}

    @app.post("/api/incidents/{iid}/actions")
    def action(iid: str, body: ActionIn, a=Depends(owner_or_manager)):
        svc.record_action(db, a, iid, body.action_text, procedure_id=body.procedure_id, checked=body.checked)
        return {"view": {"message": "Repair recorded. Now check the equipment and record the result."}}

    @app.post("/api/incidents/{iid}/reopen")
    def reopen(iid: str, a=Depends(owner_or_manager)):  # the repair did not work: diagnose again without the cause tried
        svc.reopen(db, a, iid)
        return incident_view(iid)

    @app.post("/api/incidents/{iid}/outcome")
    def outcome(iid: str, body: OutcomeIn, a=Depends(owner_or_manager)):
        svc.record_outcome(db, a, iid, body.result, root_cause_confirmed=body.root_cause_confirmed,
                           confirmed_cause_id=body.confirmed_cause_id, reported_cause_text=body.reported_cause_text,
                           after=[x.model_dump() for x in body.after])
        svc.record_symptoms(db, iid)  # the technician's words, refined, go into the graph and the report
        return {"view": {"message": "Result recorded. The report can be written now."}}

    @app.get("/api/incidents/{iid}/report/draft")
    def report_draft(iid: str, a=Depends(owner_or_manager)):
        """The summary for the report, drafted by the model from the recorded data, for the technician to check."""
        ask = (lambda prompt: vlm.chat_model().invoke(prompt).content) if vlm.enabled() else None
        return {"view": {"summary": report.draft(db, iid, ask)}}

    @app.post("/api/incidents/{iid}/report")
    def report_issue(iid: str, body: SummaryIn, a=Depends(owner_or_manager)):
        number = report.issue(db, a, iid, store.parent, summary=body.summary)
        r, state = report.check(db, number, store.parent)
        return {"view": {"message": f"Report {number} was issued and stored. A records manager who did not do the "
                                    "repair can now save it as knowledge.", "number": number,
                         "integrity": presenter.report_status(state)},
                "refs": {"url": f"/api/reports/{number}"}}

    @app.get("/api/incidents/{iid}/report")
    def incident_report(iid: str, a=Depends(owner_or_manager)):
        number = report.issue(db, a, iid, store.parent)  # idempotent; also repairs a missed issue after a crash
        r, state = report.check(db, number, store.parent)
        return {"view": {"number": number, "issued": r["issued_at"][:16].replace("T", " ") + " UTC",
                         "integrity": presenter.report_status(state)},
                "refs": {"url": f"/api/reports/{number}"}}

    @app.get("/api/reports")
    def reports(a=Depends(actor)):
        rows = db.query("MATCH (i:Incident)-[:HAS_REPORT]->(r:Report) WHERE $all OR i.opened_by = $u "
                        "RETURN r.number AS n, r.issued_at AS t, i.asset_id AS asset, i.fault_key AS fk ORDER BY n DESC",
                        {"all": a["role"] == "manager", "u": a["username"]})
        return {"view": {"items": [{"number": r["n"], "issued": r["t"][:10], "equipment": r["asset"],
                                    "fault_code": r["fk"].split(":")[1]} for r in rows]},
                "refs": {"urls": [f"/api/reports/{r['n']}" for r in rows]}}

    @app.get("/api/reports/{number}")
    def report_file(number: str, a=Depends(actor)):
        r, state = report.check(db, number, store.parent)
        _check_incident_access(repo.get(db, "Incident", r["incident_id"]) or {}, a)
        if state == "missing":
            raise DomainError("not_found", "The report file is missing. Restore it from backup.")
        if state == "changed":   # never serve a file that differs from what was issued
            raise DomainError("conflict", "Warning: the stored report file was changed after it was issued and "
                                          "cannot be displayed.")
        return FileResponse(store.parent / r["relative_path"], media_type="text/html",
                            headers={"X-Report-Integrity": state,
                                     "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"})

    @app.get("/api/incidents/{iid}/novelty")
    def novelty_check(iid: str, a=Depends(owner_or_manager)):
        """§6.6 step 2: for free text only, the model suggests a match; the records manager confirms or says new."""
        inc = repo.get(db, "Incident", iid)
        if not inc:
            raise DomainError("not_found", "This incident does not exist.")
        rows = db.query("MATCH (:Incident {id: $id})-[:HAS_ACTION]->(x:ExecutedAction) "
                        "OPTIONAL MATCH (x)-[:HAS_OUTCOME]->(o:Outcome) "
                        "RETURN properties(x) AS x, properties(o) AS o ORDER BY x.timestamp DESC LIMIT 1", {"id": iid})
        if not rows or not rows[0]["o"]:
            raise DomainError("conflict", "Record the repair and its result first.")
        act, out = rows[0]["x"], rows[0]["o"]
        q = lambda s, p: db.query(s, p)  # noqa: E731
        view, refs = {}, {}
        for kind, text in (("cause", out.get("reported_cause_text")),
                           ("action", None if act.get("procedure_id") else act["action_text"])):
            if not text:
                continue
            items = novelty.candidates(q, inc["fault_key"], kind)
            s = novelty.suggest(text, items, "repair" if kind == "action" else "cause")
            view[kind] = presenter.novelty(kind, text, items, s)
            refs[kind] = {"ids": [i["id"] for i in items], "suggested": s["index"]}
        return {"view": view, "refs": refs}

    @app.post("/api/incidents/{iid}/promote")
    def promote(iid: str, body: PromoteIn, a=Depends(actor)):
        p = exp.promote(db, a, iid, same_as_cause=body.same_as_cause, same_as_procedure=body.same_as_procedure)
        return {"view": {"message": presenter.promotion(p)}, "refs": {"experience_id": p["experience_id"]}}

    @app.get("/api/incidents/{iid}/audit")
    def audit(iid: str, a=Depends(owner_or_manager)):
        return {"view": {"timeline": presenter.timeline(chain.timeline(db, "incident", iid)),
                         "records": presenter.chain_status(chain.verify(db))}}

    @app.get("/api/stats")
    def stats(a=Depends(actor)):
        return {"view": {"faults": presenter.frequency(exp.frequency(db), presenter.labels(db))}}

    @app.get("/api/experiences")
    def experiences(a=Depends(actor)):
        # every confirming case keeps who did the repair and who checked the result
        rows = db.query("MATCH (x:Experience)-[:DERIVED_FROM]->(i:Incident)-[:HAS_ACTION]->(a:ExecutedAction) "
                        "OPTIONAL MATCH (a)-[:HAS_OUTCOME]->(o:Outcome) "
                        "OPTIONAL MATCH (i)-[:HAS_REPORT]->(rp:Report) "
                        "RETURN properties(x) AS x, collect(DISTINCT a.actor) AS done_by, "
                        "collect(DISTINCT o.verified_by) AS checked_by, max(a.timestamp) AS last, "
                        "collect(DISTINCT rp.number) AS reports "
                        "ORDER BY last DESC")
        items = [{"repair": r["x"]["action_label"], "fault_code": r["x"]["fault_code"], "model": r["x"]["model_id"],
                  "result": "Fixed it" if r["x"]["outcome_type"] == "success" else "Did not help",
                  "confirmed_cases": r["x"]["support_count"], "state": KNOWLEDGE_STATUS[r["x"]["status"]],
                  "came_back": r["x"].get("recurrence_count", 0),
                  "done_by": ", ".join(sorted(r["done_by"])),
                  "checked_by": ", ".join(sorted(x for x in r["checked_by"] if x)),
                  "last_done": r["last"][:10],
                  "reports": ", ".join(sorted(n for n in r["reports"] if n))} for r in rows]
        return {"view": {"items": items}, "refs": {"ids": [r["x"]["id"] for r in rows]}}

    @app.post("/api/experiences/{xid}/revoke")
    def revoke(xid: str, body: RevokeIn, a=Depends(actor)):
        exp.revoke(db, a, xid, body.reason)
        return {"view": {"message": "Withdrawn. It stays in the history but will not be used again."}}

    @app.get("/api/manual/pending")
    def manual_pending(a=Depends(actor)):
        rows = exp.pending_manual(db, a)
        return {"view": {"items": [{"cause": r["title"], "fault": r["fault"], "cases": f"{r['cases']} verified case(s)",
                                    "reported": r["symptoms"], "repairs": r["repairs"],
                                    "existing_causes": [o["label"] for o in r["others"]],
                                    "looks_the_same_as": None if r["similar"] is None else
                                    r["others"][r["similar"]]["label"]} for r in rows]},
                "refs": {"causes": [r["id"] for r in rows],
                         "existing": [[o["id"] for o in r["others"]] for r in rows]}}

    @app.post("/api/manual/causes/{cid}")
    def manual_decide(cid: str, body: ManualIn, a=Depends(actor)):
        done = exp.decide_manual(db, a, cid, body.decision, part=body.part, signs=body.signs, steps=body.steps,
                                 preconditions=body.safety_checks, same_as=body.same_as)
        return {"view": {"message": {
            "add": "Added to the manual. The assistant will consider it from now on.",
            "same": "Merged with the existing cause. Its verified cases now count there.",
            "reject": "Not added to the manual. The record stays in the history."}[done]}}

    @app.post("/api/experiences/{xid}/review")
    def review(xid: str, body: ReviewIn, a=Depends(actor)):
        status = exp.review(db, a, xid, body.decision)
        return {"view": {"message": "Now in use." if status == "VERIFIED_ACTIVE" else "Rejected."}}

    @app.get("/api/judge/incidents/{iid}")
    def judge_view(iid: str, a=Depends(actor)):
        """Developer/judge view (spec §10): real graph paths and ids. Not linked from the field UI."""
        require_role(a, "manager")  # internal ids and scores are not for every signed-in account
        hyps = db.query("MATCH (i:Incident {id: $id})-[:HAS_HYPOTHESIS]->(h:Hypothesis)-[:INSTANCE_OF]->(c:Cause) "
                        "WHERE h.diagnostic_version = i.diagnostic_version "
                        "OPTIONAL MATCH (h)-[s:SUPPORTED_BY]->(o:Observation) "
                        "RETURN c.id AS cause, h.score AS score, h.state AS state, "
                        "collect(s.condition_id) AS supported_by ORDER BY score DESC", {"id": iid})
        paths = db.query("MATCH p = (m:EquipmentModel)-[:HAS_FAULT]->(f:FaultCode)-[:POSSIBLE_CAUSE]->(c:Cause)"
                         "-[:HAS_PROCEDURE]->(pr:Procedure)-[:SUPPORTED_BY]->(s:SourceSection) "
                         "MATCH (i:Incident {id: $id})-[:FOR_FAULT]->(f) "
                         "RETURN [n IN nodes(p) | n.id] AS path", {"id": iid})
        experiences = db.query("MATCH (x:Experience)-[:DERIVED_FROM]->(i:Incident) "
                               "MATCH (i2:Incident {id: $id}) WHERE x.fault_code = split(i2.fault_key, ':')[1] "
                               "RETURN DISTINCT x.id AS id, x.status AS status, x.fault_key AS fault_key, "
                               "x.applicability AS applicability", {"id": iid})
        return {"hypotheses": hyps, "knowledge_paths": [r["path"] for r in paths], "experiences": experiences,
                "queries": {"evidence_selection": "see core/graph/repository.py discriminating_pairs (spec §12.6)"}}

    return app


# tests set PORTLENS_AUTOSTART=0 and build their own app on a temporary store
app = create_app() if os.environ.get("PORTLENS_AUTOSTART", "1") == "1" else None
