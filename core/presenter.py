"""Turns internal results into plain English for the field UI (spec §10). No IDs, codes or raw scores leave here."""


def labels(db):
    q = db.query
    return {
        "cause": {r["id"]: r["t"] for r in q("MATCH (c:Cause) RETURN c.id AS id, c.title AS t")},
        "evidence": {r["id"]: r["t"] for r in q("MATCH (e:EvidenceType) RETURN e.id AS id, e.name AS t")},
        "key": {r["k"]: (r["l"], r["u"]) for r in q("MATCH (k:ObservationKey) RETURN k.key AS k, k.label AS l, k.unit AS u")},
    }


def _value(lab, key, value):
    name, unit = lab["key"].get(key, (key.replace("_", " "), None))
    if isinstance(value, float):
        value = f"{value:g}"
    shown = f"{value} {unit}".strip() if unit and unit not in ("%",) else f"{value}{unit or ''}"
    return name, str(shown).replace("_", " ")


HEADLINES = {
    "REQUEST_IDENTITY": "Please confirm the equipment and the fault code first.",
    "REQUEST_RECONFIRM": "Two readings disagree. Please confirm which one is correct.",
    "ESCALATED": "There is not enough evidence to decide. Choose a documented procedure or describe your own repair.",
}


def diagnosis(d, observations, lab):
    r = d["result"]
    action = r["action"]
    if action == "REQUEST_EVIDENCE":
        headline = f"Next, please check: {lab['evidence'][r['evidence']]}."
        detail = "This check best separates the remaining possible causes."
    elif action == "REQUEST_CONFIRMATION":
        headline = f"Please confirm the reading that points to: {lab['cause'][r['cause']]}."
        detail = "A conclusion needs at least one reading checked by a person."
    elif action == "RECOMMENDED":
        headline = f"Most likely cause: {lab['cause'][r['cause']]}."
        detail = "Based on the readings below and the approved documentation."
    else:
        headline, detail = HEADLINES.get(action, "The diagnosis could not continue."), ""

    fixed = {}
    for c in d["experience"]["cases"]:
        x = c["experience"]
        if c["verdict"] == "APPLICABLE" and x["outcome_type"] == "success" and x.get("cause_id"):
            fixed[x["cause_id"]] = fixed.get(x["cause_id"], 0) + x["support_count"]
    order = sorted(r["scored"].items(), key=lambda kv: -kv[1]["score"])
    top = order[0][0] if order else None
    candidates = []
    for cause, s in order:
        if s["state"] == "ELIMINATED":
            likelihood = "ruled out"
        elif s["state"] == "DEPRIORITIZED":
            likelihood = "unlikely"
        else:
            likelihood = "most likely" if action == "RECOMMENDED" and cause == top else "possible"
        conds = {c["cond"]: c["key"] for c in r["matrix"][cause]["conditions"]}
        reasons = []
        for verdict, ids in (("fits", s["support"]), ("does not fit", s["contradict"])):
            for cid in ids:
                key = conds[cid]
                name, shown = _value(lab, key, observations[key]["value"])
                reasons.append(f"{name}: {shown} ({verdict} this cause)")
        n = fixed.get(cause, 0)
        track = "" if not n else f"Confirmed and fixed {'once' if n == 1 else f'{n} times'} under matching conditions."
        candidates.append({"label": lab["cause"][cause], "likelihood": likelihood, "reasons": reasons,
                           "track_record": track})

    procedure = None
    if d.get("procedures"):
        p = d["procedures"][0]
        procedure = {"title": p["title"], "steps": p["steps"], "safety_checks": p["preconditions"]}
    return {"headline": headline, "detail": detail, "candidates": candidates,
            "past_cases": past_cases(d["experience"]["cases"], lab), "procedure": procedure}


def past_cases(cases, lab):
    out = []
    for c in cases:
        x, a = c["experience"], f"'{c['experience']['action_label']}'"
        key_name = lab["key"].get(c["key"], (str(c["key"]).replace("_", " "), None))[0] if c["key"] else ""
        n = x["support_count"]
        times = "once" if n == 1 else f"{n} times"
        text = {
            ("APPLICABLE", None): (f"Verified before under the same conditions: {a} fixed it ({times})."
                                   if x["outcome_type"] == "success"
                                   else f"Tried before under the same conditions: {a} did not help."),
            ("REFERENCE_ONLY", "condition_unknown"): f"For reference only: {a} worked before, but "
                                                     f"{key_name.lower()} has not been confirmed for this case.",
            ("REFERENCE_ONLY", "conflicting_outcomes"): f"For reference only: past results for {a} disagree.",
            ("NOT_APPLICABLE", "other_model"): f"Not used: a past repair ({a}) was on a different equipment model.",
            ("NOT_APPLICABLE", "condition_mismatch"): f"Not used: a past repair ({a}) happened under different "
                                                      f"conditions ({key_name.lower()}).",
            ("EXCLUDED", "revoked"): f"Not used: a past repair ({a}) was withdrawn by a records manager.",
            ("EXCLUDED", "quarantined"): f"Not used: a past repair ({a}) is on hold for review.",
            ("EXCLUDED", "pending_review"): f"Not used yet: a past repair ({a}) is waiting for review.",
        }.get((c["verdict"], c["reason"]))
        if text:
            out.append(text)
    return out


EVENTS = {
    "incident_opened": "Incident opened",
    "evidence_added": "Photo added",
    "observation_added": "Reading recorded",
    "observation_confirmed": "Reading confirmed",
    "diagnosis": "Diagnosis updated",
    "action_recorded": "Repair recorded",
    "outcome_verified": "Repair result verified",
    "experience_promoted": "Saved as reusable knowledge",
    "experience_support_added": "Added as another confirming case",
    "experience_recurrence": "The fault came back after this repair",
    "experience_reviewed": "Knowledge reviewed",
    "experience_revoked": "Knowledge withdrawn",
    "incidents_archived": "Old incidents moved to the archive",
    "report_issued": "Report issued",
}


def timeline(events):
    return [{"when": e["timestamp"][:16].replace("T", " ") + " UTC", "what": EVENTS.get(e["event_type"], "Update"),
             "who": e["actor"]} for e in events]


def promotion(p):
    status = p.get("status")
    if not p["created"]:
        return "Saved. This repair matched existing knowledge, so it was added as another confirming case."
    return {
        "VERIFIED_ACTIVE": "Saved as reusable knowledge. It will be offered only when conditions match.",
        "PENDING_REVIEW": "Saved, but it needs another review before it can be reused.",
        "QUARANTINED": "Saved on hold: this record contradicts the documentation and needs review.",
    }[status]


def frequency(freq, lab):
    out = []
    for fk, f in freq.items():
        model, code = fk.split(":")
        out.append({"fault": f"{model} {code}", "times_seen": f["occurrences"],
                    "proven_fixes": [f"{x['action']} — fixed {x['count']} time{'s' if x['count'] != 1 else ''}"
                                     + (f" ({lab['cause'][x['cause']]})" if x["cause"] in lab["cause"] else "")
                                     for x in f["fixes"]]})
    return out


def novelty(kind, text, items, s):
    noun = "repair" if kind == "action" else "cause"
    if s["status"] == "match":
        hint = f"Looks the same as \"{items[s['index']]['label']}\". Please confirm, or choose another."
    elif s["status"] == "none":
        hint = f"Looks like a new {noun}. Please confirm."
    else:
        hint = "No suggestion is available. Please choose yourself."
    return {"written": text, "hint": hint, "choices": [i["label"] for i in items],
            }


def report_status(state):
    return {"intact": "The stored report matches the record of when it was issued.",
            "changed": "Warning: the stored report file was changed after it was issued.",
            "missing": "The report file is missing. Restore it from backup."}[state]


def storage_status(c):
    used = f"Storage use: {c['bytes'] / 1024 ** 2:.0f} MB of {c['budget'] / 1024 ** 3:.0f} GB."
    return {"ok": used,
            "warn": used + " It is filling up; plan an archive of old incidents.",
            "propose_archive": used + " Almost full: archive old incidents now."}[c["level"]]


def chain_status(first_bad):
    return "All records are intact." if first_bad is None else f"Possible tampering found at record {first_bad}."


def needs(rows):
    """What the manual says the repair takes, as short lines for the screen."""
    r = rows[0] if rows else {}
    return [line for line in (
        r.get("parts") and "Parts: " + "; ".join(sorted(r["parts"])) + ".",
        r.get("tools") and "Tools: " + "; ".join(sorted(r["tools"])) + ".",
        r.get("minutes") and f"Typical time: about {r['minutes']} minutes.",
        r.get("verify") and "After the repair, confirm: " + "; ".join(r["verify"]) + ".") if line]


def path(edges):
    """The connections the assistant followed, as boxes and arrows for the screen. Labels are plain words."""
    nodes, links = [], []
    for a_kind, a, b_kind, b, how in edges or []:
        for kind, label in ((a_kind, a), (b_kind, b)):
            if {"label": label, "kind": kind} not in nodes:
                nodes.append({"label": label, "kind": kind})
        links.append({"from": nodes.index({"label": a, "kind": a_kind}), "to": nodes.index({"label": b, "kind": b_kind}),
                      "label": how})
    return {"nodes": nodes, "links": links} if links else None


def understood(t, lab):
    """What the assistant took from the technician's own words this turn: readings first, then signs."""
    return [": ".join(_value(lab, h["key"], h["value"])) for h in t.get("heard") or []] + \
        [f'{n["q"].split(chr(34), 1)[1][:-1]}: {n["a"]}' for n in t.get("noted") or [] if n["a"] in ("seen", "not seen")]


def reading_question(label, unit=""):
    """A label that is itself a question ("When the fault comes") is asked as it is, not as "What is the when ..."."""
    low = label[:1].lower() + label[1:]
    if low.split(" ", 1)[0] in ("when", "where", "how", "which", "whether", "who", "what"):
        return f"{label}{unit}?"
    return f"What is the {low}{unit}?"


def triage(t, observations, lab, read_note=None):
    """Plain-language triage: narrow down with one question at a time; guide only when one cause stands out."""
    def because(c):
        conds = {x["cond"]: x["key"] for x in c["conditions"]}
        out = []
        for cid in c["support"]:
            key = conds.get(cid)
            if key in observations:
                name, shown = _value(lab, key, observations[key]["value"])
                out.append(f"{name}: {shown}")
        return out

    possible = [{"component": c["component"], "cause": c["title"],
                 "reason": "; ".join(filter(None, [", ".join(because(c)), c["why"] or ""]))}
                for c in t["suggestions"]]
    q = t.get("question")
    question = None
    if q and q.get("model"):  # the model's own follow-up about signs: answer in any words
        question = {"text": q["text"], "choices": q.get("choices") or ["Yes", "No", "Not sure"], "free_answer": True}
    elif q:
        unit = f" ({q['unit']})" if q.get("unit") and q["unit"] != "%" else (" (%)" if q.get("unit") == "%" else "")
        question = {"text": q.get("ask") or f"Please look at the {q['check'][:1].lower() + q['check'][1:]}. "
                                            f"{reading_question(q['label'], unit)}",
                    "choices": [v.replace("_", " ") for v in q["values"]] if q.get("values") else []}
    guidance = ""
    if t["stage"] == "likely" and t.get("one_of"):  # the technician chose between causes that cannot be told apart
        c = t["cause"]
        headline = (f"Starting with {c['title'].lower()} (fault {c['fault_code']}), as you chose. "
                    f"Still possible: {', '.join(x.lower() for x in t['one_of'])}.")
        guidance = (t["guidance"]["text"] if t.get("guidance") else
                    "There is no approved procedure for this in the manual. Ask a senior technician.") + \
            " What is known so far fits each of them, so stop if what you find does not match, and tell me: you will get " \
            "the steps for another one."
    elif t["stage"] == "likely":
        c = t["cause"]
        headline = f"From what you told me, it is probably {c['title'].lower()} (fault {c['fault_code']})."
        guidance = (t["guidance"]["text"] if t.get("guidance") else
                    "There is no approved procedure for this in the manual. Ask a senior technician.") + \
            " This is based on your description, not on a checked reading, so stop if what you find does not match."
    elif t["stage"] == "ready":
        c = t["cause"]
        where = "" if c["component"].lower() in c["title"].lower() else f" at the {c['component'].lower()}"
        headline = f"It looks like {c['title'].lower()}{where} (fault {c['fault_code']})."
        guidance = t["guidance"]["text"] if t.get("guidance") else             "There is no approved procedure for this in the manual. Ask a senior technician."
    elif t["stage"] == "narrowing":
        headline = "Let's narrow it down." if (observations or possible) else             "Tell me what you noticed, or answer the question below."
    elif t["stage"] == "open":  # the questions are used up and nothing settles it: say so, do not guess
        headline = "The cause is not pinned down yet." + (" These fit best with what is known:" if possible else "")
        guidance = ("Keep the crane stopped and safe, and call a senior technician. Open an incident, record what you "
                    "find and what you did; once the result is checked, the next person gets help with it.")
    else:
        headline = "This does not match anything in the manual for this equipment."
        guidance = ("Keep the crane stopped and safe, and call a senior technician. Open an incident with the fault code "
                    "\"Other\", record what you find and what you did. Once a records manager checks the result, it is "
                    "saved as new knowledge, so the next person gets help with it.")
    for x in t.get("also") or []:  # a second problem at the same time, and how the manual links the two
        guidance += (f" The readings also confirm a second problem: {x['title'].lower()} (fault {x['fault_code']})." +
                     (f" The manual says it can lead to this one ({x['why']}), so deal with it first."
                      if x["leads"] == "to_this" else
                      f" The manual says this one can lead to it ({x['why']})." if x["leads"] == "from_this" else
                      " The manual does not link the two, so treat them as separate problems."))
    if t.get("unexplained"):
        guidance += (" Not explained by this cause: " + "; ".join(t["unexplained"]) +
                     ". Something else may be wrong as well; keep looking after this repair.")
    if t.get("hypothesis"):  # the assistant's own reasoning where the manual has nothing: a lead, never an instruction
        guidance += (" The assistant's own reasoning, not from the manual: " + t["hypothesis"] +
                     " Pass it to the senior technician as a lead; do not repair on it.")
    if t.get("code_given") and t["stage"] in ("ready", "likely"):
        guidance += (f" The fault code you gave ({t['code_given']}) does not usually go with this cause. Read the code "
                     "on the display again before you start; there may be a second problem.")
    if t.get("after_effects") and t["stage"] in ("ready", "likely"):
        guidance += (" After this repair, technicians have noticed: " + "; ".join(x.lower() for x in t["after_effects"])
                     + ". Check for it when you are done and note what you see.")
    notes = [read_note] if read_note else []
    if t["model"] == "unavailable":
        notes.append("Automatic reading of your words is not available right now; the questions still work.")
    if t["ruled_out"]:
        notes.append("Ruled out by your readings: " + ", ".join(x.lower() for x in t["ruled_out"]) + ".")
    readings = []
    for key, o in observations.items():
        name, shown = _value(lab, key, o["value"])
        readings.append(f"{name}: {shown}" + (" (read automatically, please check)" if o["status"] == "EXTRACTED" else ""))
    return {"headline": headline, "possible": possible if t["stage"] not in ("ready", "likely") else [],
            "question": question,
            "guidance": guidance, "because": because(t["cause"]) if t["stage"] in ("ready", "likely") else [],
            "answer": t.get("said") or "", "readings": readings, "note": " ".join(notes), "steps": t.get("trace") or [], "path": path(t.get("path"))}


LIVE_PARTS = 8  # parts shown at once on the watching screen; the rest are counted and can be searched (a site setting)
STANDING = {"settled": "the readings point to it alone", "backed": "a reading supports it",
            "owed": "waiting for a reading", "planned": "the assistant suspects it", "looked": "looked at"}


def live(c, lists):
    """One conversation in progress, for a manager watching: what was said, the question now, and where the
    diagnosis stands (causes still possible grouped by part, the closest first; causes ruled out and why)."""
    from core.agent.triage_agent import ASKS, NOTED
    board = (c.get("memory") or {}).get("board") or {}
    req, last = c.get("request") or {}, (c.get("last") or {}).get("view") or {}
    talk = [f"Technician asked: {x['a']}" if x["q"] == ASKS else f"Assistant: {x['q']} / Technician: {x['a']}"
            for x in req.get("answers", []) if not x["q"].startswith(NOTED)]
    parts = {}
    for r in board.get("remaining", []):
        parts.setdefault(r["part"] or "Part not recorded", []).append(f"{r['title']} ({STANDING[r['status']]})")
    shown = list(parts.items())
    return {"technician": c.get("owner"), "equipment": c.get("asset_id"), "said": req.get("text") or "",
            "talk": talk, "question": (last.get("question") or {}).get("text"),
            "parts": [{"part": p, "causes": cs} for p, cs in shown[:LIVE_PARTS]],
            "more": [{"part": p, "causes": cs} for p, cs in shown[LIVE_PARTS:]],
            "ruled_out": [f"{r['part'] or 'Part not recorded'}: {r['title']} ({r['reading']} was {r['was']}; "
                          f"this cause needs {r['needs']})" for r in board.get("ruled_out", [])],
            "pointed": (c.get("before") or {}).get("state", {}).get("pointed") or board.get("pointed"),
            "path": path(board.get("path")), "stopped": bool(c.get("paused_by")),
            "all_parts": lists["part"], "all_signs": lists["sign"]}
