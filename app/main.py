"""HTTP layer. Responses carry `view` (plain English, shown to people) and `refs` (opaque ids for buttons, never shown).

Run: PORTLENS_STORE=storage/portlens.rl uvicorn app.main:app --host 0.0.0.0 --port 8000
Single worker only: the Relate store allows one writer process.
"""
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from core import auth, conversation, presenter, wording
from core.audit import chain
from core.common import DomainError, require_role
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
STATUS = {"not_found": 404, "forbidden": 403, "conflict": 409, "invalid": 422}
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


class Answer(BaseModel):
    q: str
    a: str


class TriageIn(BaseModel):
    asset_id: str
    text: str = ""
    readings: list[Reading] = []
    answers: list[Answer] = []  # follow-up questions the model asked and what the technician said
    fault_code: str | None = None  # a starting point for the assistant, never proof
    keep: bool = False  # save this as the technician's conversation, so it can be put on hold and resumed
    conversation_id: str | None = None


class WordingIn(BaseModel):  # a manager says what a site wording stands for, or leaves a waiting one out
    word: str = ""
    kind: str = ""
    target: str = ""
    wording_id: str | None = None
    asset_id: str | None = None
    reject: str | None = None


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


def create_app(store_path=None, seed_path=None):
    store = Path(store_path or os.environ.get("PORTLENS_STORE", "storage/portlens.rl"))
    store.parent.mkdir(parents=True, exist_ok=True)
    if storage.needs_compaction(store):  # spec §13.3: rebuild before opening when the file has bloated
        log.info("compacting store: %s", storage.compact(store))
    db = repo.GraphDB(store)
    repo.ensure_schema(db)
    repo.load_seed(db, json.loads(Path(seed_path or ROOT / "data/synthetic/seed.json").read_text(encoding="utf-8")))
    sessions = auth.Sessions()

    @asynccontextmanager
    async def lifespan(_):
        yield
        try:  # spec §13.5: JSONL backup on every clean shutdown
            storage.backup(db, store.parent / "backup" / "latest")
        except Exception:
            log.exception("backup on shutdown failed")
        db.close()

    app = FastAPI(title="PortLens", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.db, app.state.sessions = db, sessions

    @app.exception_handler(DomainError)
    async def domain_error(_, e: DomainError):
        return JSONResponse({"message": e.message}, status_code=STATUS[e.kind])

    @app.exception_handler(Exception)
    async def unexpected(request: Request, e: Exception):
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"message": "Something went wrong. The change was not saved."}, status_code=500)

    def actor(request: Request):
        return sessions.actor(request.cookies.get(COOKIE))

    @app.get("/")
    def index():
        return FileResponse(ROOT / "app/static/index.html")

    @app.post("/api/login")
    def login(body: Login, response: Response):
        token = sessions.login(db, body.username, body.password)
        response.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=auth.SESSION_SECONDS)
        return {"view": {"message": "Signed in."}}

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        sessions.logout(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE)
        return {"view": {"message": "Signed out."}}

    @app.get("/api/me")
    def me(a=Depends(actor)):
        return {"view": {"name": a["username"], "role": ROLE_NAME[a["role"]]}}

    @app.get("/api/health")
    def health():
        n, r = repo.counts(db)
        return {"view": {"ready": True, "knowledge_items": n, "links": r, "vlm": vlm.enabled(),
                         "records": presenter.chain_status(chain.verify(db)),
                         "storage": presenter.storage_status(storage.capacity(store))}}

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
    def get_incident(iid: str, a=Depends(actor)):
        return incident_view(iid)

    @app.post("/api/incidents/{iid}/observations")
    def add_reading(iid: str, body: Reading, a=Depends(actor)):
        svc.add_observation(db, a, iid, body.key, body.value, evidence_type=body.evidence_type,
                            **({"status": "EXTRACTED", "source": "triage"} if body.needs_check else {}))
        return incident_view(iid)

    @app.post("/api/incidents/{iid}/observations/{oid}/confirm")
    def confirm(iid: str, oid: str, body: Confirm, a=Depends(actor)):
        svc.confirm_observation(db, a, iid, oid, body.value)
        return incident_view(iid)

    @app.post("/api/incidents/{iid}/photo")
    async def photo(iid: str, file: UploadFile = File(...), a=Depends(actor)):
        data = await file.read()
        eid = svc.add_evidence(db, a, iid, data, file.content_type, store.parent)
        notes = ["Photo saved."]
        if vlm.enabled():
            codes = [r["c"] for r in db.query("MATCH (f:FaultCode) RETURN f.code AS c")]
            read = vlm.normalize(vlm.extract(data, file.content_type), obsmod.key_registry(db), codes)
            for o in read["observations"]:
                svc.add_observation(db, a, iid, o["key"], o["value"], status="EXTRACTED", source="vlm", evidence_id=eid)
            notes.append(f"{len(read['observations'])} reading(s) found. Please check them before they are used to "
                         "rule anything out.")
            if read["unreadable"]:
                notes.append("Could not read: " + ", ".join(read["unreadable"]) + ".")
        return {**incident_view(iid), "notes": notes}

    def triage_view(asset_id, typed, read, note=None, text="", answers=(), fault_code=None, memory=None):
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
            obs[r.key] = {"value": obsmod.normalize_value(registry[r.key], r.value), "status": "CONFIRMED"}
        history = [{"q": x.q, "a": x.a} for x in answers]
        # the agent chooses its own steps; without a model the fixed steps answer
        t = triage_agent.run(db, model[0]["m"], obs, text, history, callbacks=vlm.tracing(), fault_code=fault_code,
                             memory=memory)
        view = presenter.triage(t, obs, presenter.labels(db), note)
        # where the guidance comes from: the technician can open the manual page and read it themselves
        src = manual_source(t["cause"]["cause_id"]) if t["stage"] in ("ready", "likely") else None
        view["source"] = f"Manual page {src['page']}" if src else None
        view["needs"] = presenter.needs(db.query(
            "MATCH (:Cause {id: $c})-[:HAS_PROCEDURE]->(p:Procedure) WHERE p.approval_status = 'approved' "
            "OPTIONAL MATCH (p)-[:NEEDS_PART]->(x:Part) OPTIONAL MATCH (p)-[:NEEDS_TOOL]->(y:Tool) "
            "RETURN p.minutes AS minutes, p.verify AS verify, collect(DISTINCT x.name) AS parts, "
            "collect(DISTINCT y.name) AS tools LIMIT 1", {"c": t["cause"]["cause_id"]})) \
            if t["stage"] in ("ready", "likely") else []
        return {"view": view, "memory": t.get("memory"), "unsure": t.get("unsure") or [], "model": model[0]["m"],
                "refs": {"stage": t["stage"], "source": src and {"asset_id": asset_id, "page": src["page"]},
                         "fault_code": t["cause"]["fault_code"] if t["stage"] in ("ready", "likely") else None,
                         "question": None if not t.get("question") else
                         {"follow_up": t["question"]["text"]} if t["question"].get("model") else
                         {"key": t["question"]["key"], "values": t["question"]["values"]},
                         "readings": [{"key": k, **v} for k, v in obs.items()]}}

    def manual_source(cause_id):
        """The manual page a cause's procedure is documented on, when the manual's text is on file."""
        rows = db.query("MATCH (:Cause {id: $c})-[:HAS_PROCEDURE]->(:Procedure)-[:SUPPORTED_BY]->(s:SourceSection)"
                        "-[:PART_OF]->(m:ManualVersion) WHERE m.source IS NOT NULL AND s.page IS NOT NULL "
                        "RETURN s.page AS page, m.source AS source LIMIT 1", {"c": cause_id})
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

    def map_wordings(out, body, a):
        """Real-time graph mapping: words the assistant was not sure about go to the managers at once, with the
        technician's own explanation when they give one. Nothing is linked until a manager approves."""
        last = body.answers[-1] if body.answers else None
        for w in out["unsure"]:
            wording.note(db, out["model"], w, last.a if last else body.text, a["username"])
        if last:  # the model refines their explanation into a part or sign; the manager confirms or changes it
            near = (embed.search(db, last.a, out["model"]) or {}).get("nearest_signs", [])
            wording.explained(db, out["model"], last.q, last.a, nearest=near,
                              ask=(lambda p: vlm.ask_text(p, max_tokens=6)) if vlm.chat_model() else None)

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
    def wording_stream(a=Depends(actor)):
        """Push to the manager's open screen (server-sent events): one line whenever the waiting list changes.
        shortcut: each open screen holds one worker thread while it waits; fine for a handful of managers on a
        site server, move to an async queue if many screens stay open."""
        def events():  # managers hear of new words, technicians of a manager's answer
            seen = -1
            while True:
                now = wording.wait(seen)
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

    @app.post("/api/triage")
    def triage(body: TriageIn, a=Depends(actor)):
        read = symptoms.extract(body.text, obsmod.key_registry(db)) if body.text.strip() else {"observations": []}
        if not body.keep:
            out = triage_view(body.asset_id, body.readings, read["observations"], text=body.text, answers=body.answers,
                              fault_code=body.fault_code)
            map_wordings(out, body, a)
            return {"view": out["view"], "refs": out["refs"]}
        cid = body.conversation_id
        if not cid and conversation.mine(db, a["username"], "active"):  # refuse before the model is asked anything
            raise DomainError("conflict", "You already have a conversation in progress. Continue it, or put it on "
                                          "hold before you start another.")
        before = next((c for c in conversation.mine(db, a["username"], "active") if c["id"] == cid), None) if cid else None
        out = triage_view(body.asset_id, body.readings, read["observations"], text=body.text, answers=body.answers,
                          fault_code=body.fault_code, memory=before and before["memory"])
        map_wordings(out, body, a)
        request = body.model_dump(exclude={"keep", "conversation_id"})
        cid = conversation.keep(db, a["username"], cid, request, {"view": out["view"], "refs": out["refs"]}, out["memory"])
        return {"view": out["view"], "refs": {**out["refs"], "conversation_id": cid}}

    @app.get("/api/conversations")
    def conversations(a=Depends(actor)):
        now = conversation.mine(db, a["username"], "active")
        held = conversation.mine(db, a["username"], "on_hold")
        label = lambda c: f"{c['asset_id']}: {c['text'] or 'no description'}"  # noqa: E731
        return {"view": {"active": label(now[0]) if now else None, "on_hold": [label(c) for c in held]},
                "refs": {"active": now[0] and {"id": now[0]["id"], "request": now[0]["request"], "last": now[0]["last"]}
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
    async def triage_photo(asset_id: str, file: UploadFile = File(...), a=Depends(actor)):
        if not vlm.enabled():
            raise DomainError("invalid", "Photo reading is not available. Please describe what you see.")
        data = await file.read()
        if file.content_type not in ("image/jpeg", "image/png") or len(data) > 10 * 1024 * 1024:
            raise DomainError("invalid", "Please use a JPEG or PNG photo under 10 MB.")
        codes = [r["c"] for r in db.query("MATCH (f:FaultCode) RETURN f.code AS c")]
        read = vlm.normalize(vlm.extract(data, file.content_type), obsmod.key_registry(db), codes)
        note = f"Fault code on the screen: {read['fault_code_candidates'][0]}." if read["fault_code_candidates"] else None
        # one clear code on the screen becomes the assistant's starting point; an ambiguous read does not
        code = read["fault_code_candidates"][0] if len(read["fault_code_candidates"]) == 1 else None
        out = triage_view(asset_id, [], read["observations"], note, fault_code=code)
        return {"view": out["view"], "refs": out["refs"]}

    @app.post("/api/incidents/{iid}/notes")
    def note(iid: str, body: NoteIn, a=Depends(actor)):
        after = svc.add_note(db, a, iid, body.text, body.seen_after_repair)
        return {"view": {"message": "Noted. It will be in the report as something seen after the repair." if after
                         else "Noted. It will be in the report."}}

    @app.post("/api/incidents/{iid}/diagnose")
    def run(iid: str, a=Depends(actor)):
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
    def action(iid: str, body: ActionIn, a=Depends(actor)):
        svc.record_action(db, a, iid, body.action_text, procedure_id=body.procedure_id, checked=body.checked)
        return {"view": {"message": "Repair recorded. Now check the equipment and record the result."}}

    @app.post("/api/incidents/{iid}/outcome")
    def outcome(iid: str, body: OutcomeIn, a=Depends(actor)):
        svc.record_outcome(db, a, iid, body.result, root_cause_confirmed=body.root_cause_confirmed,
                           confirmed_cause_id=body.confirmed_cause_id, reported_cause_text=body.reported_cause_text,
                           after=[x.model_dump() for x in body.after])
        svc.record_symptoms(db, iid)  # the technician's words, refined, go into the graph and the report
        number = report.issue(db, a, iid, store.parent)
        return {"view": {"message": f"Result verified. Report {number} was issued and stored. A records manager who "
                                    "did not do the repair can now save it as knowledge."},
                "refs": {"report": number}}

    @app.get("/api/incidents/{iid}/report")
    def incident_report(iid: str, a=Depends(actor)):
        number = report.issue(db, a, iid, store.parent)  # idempotent; also repairs a missed issue after a crash
        r, state = report.check(db, number, store.parent)
        return {"view": {"number": number, "issued": r["issued_at"][:16].replace("T", " ") + " UTC",
                         "integrity": presenter.report_status(state)},
                "refs": {"url": f"/api/reports/{number}"}}

    @app.get("/api/reports")
    def reports(a=Depends(actor)):
        rows = db.query("MATCH (i:Incident)-[:HAS_REPORT]->(r:Report) RETURN r.number AS n, r.issued_at AS t, "
                        "i.asset_id AS asset, i.fault_key AS fk ORDER BY n DESC")
        return {"view": {"items": [{"number": r["n"], "issued": r["t"][:10], "equipment": r["asset"],
                                    "fault_code": r["fk"].split(":")[1]} for r in rows]},
                "refs": {"urls": [f"/api/reports/{r['n']}" for r in rows]}}

    @app.get("/api/reports/{number}")
    def report_file(number: str, a=Depends(actor)):
        r, state = report.check(db, number, store.parent)
        if state == "missing":
            raise DomainError("not_found", "The report file is missing. Restore it from backup.")
        return FileResponse(store.parent / r["relative_path"], media_type="text/html",
                            headers={"X-Report-Integrity": state})

    @app.get("/api/incidents/{iid}/novelty")
    def novelty_check(iid: str, a=Depends(actor)):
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
    def audit(iid: str, a=Depends(actor)):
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
