"""Fault and repair report: generated from the graph, issued once per incident, never edited (audit record).

The record tables are filled from recorded data only. A short summary in plain words may lead it: the model drafts
it from the same recorded data (draft()), the technician reads and corrects it, and the report says who checked it.
The file hash goes into the graph and the audit chain, so any later change to the file is detectable. Reports are
never archived or deleted.
"""
import hashlib
import html
import re
import os
from pathlib import Path

from core.audit import chain
from core.common import DomainError, new_id, now_iso, parse_iso
from core.graph import repository as repo
from core.incident import observations as obsmod

ISSUABLE = {"OUTCOME_VERIFIED", "CLOSED"}
RESULT = {"success": "Fixed — the fault is gone", "failure": "Not fixed — the repair did not help",
          "inconclusive": "Not clear yet"}
LIKELIHOOD = {"ACTIVE": "possible", "DEPRIORITIZED": "unlikely", "ELIMINATED": "ruled out"}
NUMBER = re.compile(r"\d+(?:\.\d+)?")
# a number with the measurement unit written after it, if any (a unit makes it a measurement, not a count)
MEASURE = re.compile(r"(\d+(?:\.\d+)?)\s*(°\s*[cf]\b|%|(?:mm|cm|m|c|f|a|amps|v|volts|bar|psi|kw|hz|rpm|mins?|h|hrs?|"
                     r"hours|degrees|ohms?|ms|s|sec|kg|t|tons)\b)?", re.I)


class _Q:
    def __init__(self, conn):
        self.conn = conn

    def query(self, q, p=None):
        return self.conn.execute(q, p).fetchall()


def _when(ts):
    return ts[:16].replace("T", " ") + " UTC" if ts else "-"


def _one(q, cypher, p):
    rows = q.query(cypher, p)
    return rows[0] if rows else None


def gather(q, incident_id):
    """Everything the report shows, as plain values (labels, not ids)."""
    inc = repo.get(q.conn, "Incident", incident_id)
    keys = {r["k"]: (r["l"], r["u"]) for r in q.query("MATCH (k:ObservationKey) RETURN k.key AS k, k.label AS l, "
                                                         "k.unit AS u")}

    def readings(phase):
        cur, _ = obsmod.current(q.conn, incident_id, phase)
        out = []
        for key, o in sorted(cur.items(), key=lambda kv: keys.get(kv[0], (kv[0],))[0]):
            if o["status"] == "CONFLICT":
                continue
            label, unit = keys.get(key, (key, None))
            v = f"{o['value']:g}" if isinstance(o["value"], float) else str(o["value"]).replace("_", " ")
            out.append((label, f"{v} {unit}".strip() if unit and unit != "%" else f"{v}{unit or ''}",
                        "read from photo, not confirmed" if o["status"] == "EXTRACTED" else ""))
        return out

    hyps = q.query("MATCH (:Incident {id: $id})-[:HAS_HYPOTHESIS]->(h:Hypothesis)-[:INSTANCE_OF]->(c:Cause) "
                   "WHERE h.diagnostic_version = $v RETURN c.title AS t, h.state AS s, h.score AS sc ORDER BY sc DESC",
                   {"id": incident_id, "v": inc["diagnostic_version"]})
    rec = _one(q, "MATCH (:Incident {id: $id})-[:RECOMMENDED]->(r:Recommendation {diagnostic_version: $v})"
                  "-[:REFERS_TO]->(p:Procedure) RETURN p.title AS t", {"id": incident_id, "v": inc["diagnostic_version"]})
    act = _one(q, "MATCH (:Incident {id: $id})-[:HAS_ACTION]->(a:ExecutedAction) RETURN properties(a) AS a "
                  "ORDER BY a.timestamp DESC LIMIT 1", {"id": incident_id})
    act = act["a"] if act else None
    out = _one(q, "MATCH (:ExecutedAction {id: $id})-[:HAS_OUTCOME]->(o:Outcome) RETURN properties(o) AS o",
               {"id": act["id"]}) if act else None
    out = out["o"] if out else None
    cause = None
    if out and out.get("confirmed_cause_id"):
        cause = repo.get(q.conn, "Cause", out["confirmed_cause_id"])["title"]
    elif out and out.get("reported_cause_text"):
        cause = out["reported_cause_text"] + " (reported in the field, not in the documentation)"
    photos = q.query("MATCH (:Incident {id: $id})-[:HAS_EVIDENCE]->(e:Evidence) RETURN count(e) AS n",
                     {"id": incident_id})[0]["n"]
    prev = _one(q, "MATCH (:Incident {id: $id})-[:RECURRENCE_OF]->(p:Incident) "
                   "OPTIONAL MATCH (p)-[:HAS_REPORT]->(r:Report) RETURN r.number AS n, p.opened_at AS t",
                {"id": incident_id})
    candidates = []
    for i, h in enumerate(hyps):
        word = "most likely" if rec and i == 0 and h["s"] == "ACTIVE" else LIKELIHOOD.get(h["s"], "possible")
        candidates.append((h["t"], word))
    return {
        "equipment": inc["asset_id"], "model": inc["model_id"], "fault_code": inc["fault_key"].split(":")[1],
        "opened": _when(inc["opened_at"]), "opened_by": inc.get("opened_by", "-"),
        # from the report of the fault to the checked result, as on a usual maintenance work order
        "out_of_service": None if not out else "{}h {:02d}min".format(*divmod(int(
            (parse_iso(out["timestamp"]) - parse_iso(inc["opened_at"])).total_seconds() // 60), 60)),
        "symptom": inc.get("symptom") or "", "talk": inc.get("symptom_talk") or [],
        "symptoms": [r["t"] for r in q.query("MATCH (:Incident {id: $id})-[r:SHOWED]->(s:Symptom) WHERE r.phase = "
                                             "'before' RETURN s.text AS t ORDER BY t", {"id": incident_id})],
        "symptoms_after": [r["t"] for r in q.query("MATCH (:Incident {id: $id})-[r:SHOWED]->(s:Symptom) WHERE "
                                                   "r.phase = 'after' RETURN s.text AS t ORDER BY t",
                                                   {"id": incident_id})],
        "notes": (inc.get("notes_before") or []) + (inc.get("notes_after") or []),
        "before": readings("before"), "after": readings("after"), "photos": photos,
        "candidates": candidates, "recommended": rec["t"] if rec else None,
        "action": None if not act else {
            "text": act["action_text"], "by": act["actor"], "when": _when(act["timestamp"]),
            "checks": act.get("checked") or [], "suggested": bool(act.get("ai_recommended"))},
        "outcome": None if not out else {
            "result": RESULT[out["result"]], "cause": cause or "Not confirmed",
            "by": out["verified_by"], "when": _when(out["timestamp"])},
        "recurrence": None if not prev else (f"Same fault on this equipment within 30 days"
                                             + (f" (report {prev['n']})" if prev["n"] else "")),
    }


# Homil Inc. is a fictional terminal operator used for the demonstration (logo: docs/homil-logo.svg, self-made).
COMPANY = "Homil Inc."
LOGO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48" role="img" aria-label="Homil Inc. logo"><rect width="48" height="48" rx="10" fill="#0b6e6e"/><path d="M13 38V12M27 38V12M9 20h32M13 30h14" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/><path d="M37 20v7" fill="none" stroke="#fff" stroke-width="2"/><rect x="32.5" y="27" width="9" height="6" rx="1" fill="#f0b765"/></svg>'


SUMMARY = ("Write the summary of a fault and repair report for a port crane, in plain English for a maintenance "
           "supervisor: 4 to 6 sentences, past tense, no headings, no lists, no guessing beyond the facts given. Name people by their user name only and never write he, she, him or her. Say what "
           "was reported, what was checked and found, the cause, what was done, and whether it worked.\n\nFacts:\n{facts}")


def _facts(data):
    a, o = data["action"], data["outcome"]
    lines = [f"Equipment: {data['equipment']} ({data['model']}), fault code {data['fault_code']}.",
             f"Reported by {data['opened_by']}: {data['symptom'] or 'no description'}."]
    lines += [f"Readings before: " + "; ".join(f"{k} {v}" for k, v, _ in data["before"])] if data["before"] else []
    lines += [f"Possible causes: " + "; ".join(f"{t} ({w})" for t, w in data["candidates"])] if data["candidates"] else []
    lines += [f"Repair: {a['text']} by {a['by']}."] if a else []
    lines += [f"Readings after: " + "; ".join(f"{k} {v}" for k, v, _ in data["after"])] if data["after"] else []
    lines += [f"Result: {o['result']}; cause: {o['cause']}."] if o else []
    return "\n".join(lines)


def draft(db, incident_id, ask=None):
    """A summary in plain words from the recorded data, for the technician to check. ask(prompt) -> text is the
    model; without it (or if it fails) the same facts are joined into sentences."""
    data = db.write(lambda conn: gather(_Q(conn), incident_id))   # read only; write() is the one way to a connection
    facts = _facts(data)
    gendered = re.compile(r"\b(he|she|him|her|his|hers)\b", re.I)   # the record never guesses a person's gender
    # every number in the summary must be in the facts; only a whole count from one to ten with no unit after it
    # ("checked 2 readings") reads as plain prose. shortcut: fixed unit list, extend it when a draft slips a unit past
    allowed = {float(n) for n in NUMBER.findall(facts)}

    def count(n, unit):
        return not unit and "." not in n and 1 <= int(n) <= 10
    note = ""
    for _ in range(2 if ask else 0):
        try:
            text = " ".join(str(ask(SUMMARY.format(facts=facts) + note)).split())
        except Exception:  # the summary is a help; the technician can always write it
            break
        made_up = [n for n, unit in MEASURE.findall(text) if float(n) not in allowed and not count(n, unit)]
        if text and not gendered.search(text) and not made_up:
            return text
        note = ("\nYour last draft used he, she, him, her or his. Use the user name instead." if gendered.search(text)
                else f"\nYour last draft gave numbers that are not in the facts ({', '.join(made_up)}). Use only the "
                     "numbers in the facts." if made_up else "")
    return " ".join(facts.splitlines())


def render(number, issued, data, integrity):
    e = html.escape

    def rows(items):
        return "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td><td class=m>{e(c)}</td></tr>" for a, b, c in items) \
            or "<tr><td colspan=3 class=m>None recorded</td></tr>"

    a, o = data["action"], data["outcome"]
    cands = "".join(f"<li>{e(t)} — {e(w)}</li>" for t, w in data["candidates"]) or "<li>No diagnosis was run.</li>"
    checks = ", ".join(a["checks"]) if a and a["checks"] else "None recorded"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Fault and repair report {e(number)}</title>
<style>body{{font:14px/1.5 system-ui,sans-serif;max-width:800px;margin:24px auto;color:#1d2329}}
h1{{font-size:20px;margin:0}}h2{{font-size:15px;margin:22px 0 6px;border-bottom:1px solid #ccc}}
table{{border-collapse:collapse;width:100%;table-layout:fixed}}td:first-child{{width:26%}}td:nth-child(3){{width:32%}}td{{padding:4px 6px;border-bottom:1px solid #eee;vertical-align:top}}
.m{{color:#5b6670}}@media print{{body{{margin:0}}}}</style></head><body>
<div style="display:flex;align-items:center;gap:12px;margin-bottom:10px">{LOGO}<div><b style="font-size:16px">{COMPANY}</b><br><span class=m>Terminal maintenance</span></div></div>
<h1>Fault and repair report</h1>
<p class=m>Report {e(number)} · issued {e(issued)} · generated from recorded data; not edited after issue</p>
{f"<h2>Summary</h2><p>{e(data['summary'])}</p><p class=m>Drafted by the assistant from the recorded data; read and corrected by {e(data['summary_by'])}.</p>" if data.get("summary") else ""}
<h2>Equipment and fault</h2>
<table>{rows([("Equipment", f"{data['equipment']} ({data['model']})", ""), ("Fault code", data["fault_code"], ""),
              ("Reported", data["opened"], f"by {data['opened_by']}"),
              ("Out of service", data["out_of_service"] or "Not finished", "from report to checked result"),
              ("Repeat", data["recurrence"] or "No", ""), ("Photos on file", str(data["photos"]), "")])}</table>
<h2>What the technician reported</h2>
<p>Symptoms: {e("; ".join(data["symptoms"]) or "not summarised")}</p>
<p>Noticed after the repair: {e("; ".join(data["symptoms_after"]) or "nothing reported")}</p>
<p class=m>In their words: {e(data["symptom"] or "No description was given.")}</p>
<ul>{"".join(f"<li>{e(t)}</li>" for t in data["talk"] + data["notes"])}</ul>
<h2>Readings before the repair</h2><table>{rows(data["before"])}</table>
<h2>Diagnosis</h2><ul>{cands}</ul>
<p>Suggested procedure: {e(data["recommended"] or "None")}</p>
<h2>Repair</h2>
<table>{rows([] if not a else [("What was done", a["text"], ""), ("Done by", a["by"], a["when"]),
                                ("Followed the suggestion", "Yes" if a["suggested"] else "No", ""),
                                ("Safety checks recorded", checks, "")])}</table>
<h2>Readings after the repair</h2><table>{rows(data["after"])}</table>
<h2>Result</h2>
<table>{rows([] if not o else [("Result", o["result"], ""), ("Cause", o["cause"], ""),
                                ("Checked by", o["by"], o["when"])])}</table>
<h2>Sign-off</h2>
<table>{rows([("Repaired by", a["by"] if a else "", "signature:"), ("Result checked by", o["by"] if o else "", "signature:"),
              ("Reviewed by (records manager)", "", "signature:")])}</table>
<h2>Record integrity</h2><p>{e(integrity)}</p>
<p class=m>{COMPANY} is a fictional company created for this demonstration. Equipment, people and events in this report are not real.</p>
</body></html>
"""


def issue(db, actor, incident_id, reports_root, now=None, summary=None):
    """Issue the report once. Idempotent: returns the existing number if already issued. summary: the text the
    technician checked, shown first."""
    inc = repo.get(db, "Incident", incident_id)
    if not inc:
        raise DomainError("not_found", "This incident does not exist.")
    if inc["status"] not in ISSUABLE:
        raise DomainError("conflict", "A report is issued once the repair result has been recorded.")
    ts = now_iso(now)
    year = ts[:4]
    integrity = "All records were intact when this report was issued." if chain.verify(db) is None else \
        "Warning: the record check found a problem when this report was issued."
    staged = {}

    def tx(conn):
        q = _Q(conn)
        done = _one(q, "MATCH (:Incident {id: $id})-[:HAS_REPORT]->(r:Report) RETURN r.number AS n", {"id": incident_id})
        if done:
            return done["n"]
        seq = q.query("MATCH (r:Report {year: $y}) RETURN count(r) AS n", {"y": year})[0]["n"] + 1
        number = f"PL-{year}-{seq:05d}"
        data = gather(q, incident_id)
        if summary and summary.strip():
            data.update(summary=" ".join(summary.split()), summary_by=actor["username"])
        body = render(number, _when(ts), data, integrity).encode("utf-8")
        sha = hashlib.sha256(body).hexdigest()
        rel = Path("reports") / year / f"{number}.html"
        tmp = Path(reports_root) / rel.with_suffix(".tmp")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(body)
        staged.update(tmp=tmp, final=Path(reports_root) / rel)
        rid = repo.create(conn, "Report", new_id(), number=number, year=year, sha256=sha,
                          relative_path=rel.as_posix(), issued_at=ts, issued_by=actor["username"],
                          incident_id=incident_id)
        repo.link(conn, "Incident", incident_id, "HAS_REPORT", "Report", rid)
        chain.append(conn, "report_issued", actor["username"], ts, {"number": number, "sha256": sha},
                     [("incident", incident_id)])
        return number

    try:
        number = db.write(tx)
    except BaseException:
        if staged.get("tmp") and staged["tmp"].exists():
            staged["tmp"].unlink()
        raise
    if staged:
        os.replace(staged["tmp"], staged["final"])
    return number


def check(db, number, reports_root):
    """-> (report props, "intact" | "changed" | "missing")."""
    rows = db.query("MATCH (r:Report {number: $n}) RETURN properties(r) AS r", {"n": number})
    if not rows:
        raise DomainError("not_found", "This report does not exist.")
    r = rows[0]["r"]
    path = Path(reports_root) / r["relative_path"]
    if not path.exists():
        return r, "missing"
    return r, "intact" if hashlib.sha256(path.read_bytes()).hexdigest() == r["sha256"] else "changed"
