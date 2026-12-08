# PortLens Diagnostic & Experience Engine — Detailed Specification v1.0

- Date: 2026-12-07
- Parent: `PortLens_FINAL_PROJECT_PLAN.md` (resolves open items in sections 4, 6 and 7)
- Purpose: implementation contract and test oracle
- All numbers are design values, not measured results. Rationale and change conditions are kept in the internal decision log.

---

## 1. Observation Key Registry (controlled vocabulary)

Only the canonical keys below enter diagnosis. Unknown keys are kept as `unmapped`, shown to the user, and never scored.

| Key | Type | Unit | Valid range | Normal range | Alias examples |
|---|---|---|---|---|---|
| `model_id` | enum | - | registered models | - | model, type |
| `asset_id` | string | - | registered assets | - | asset, crane_no |
| `fault_code` | enum | - | codes registered per model | - | error, alarm |
| `heatsink_temp_c` | number | °C | -20–150 | ≤ 80 | fin_temp |
| `ambient_temp_c` | number | °C | -30–70 | ≤ 40 | ambient |
| `output_current_pct` | number | % rated | 0–300 | ≤ 100 | current |
| `dc_bus_voltage_v` | number | V | 0–1000 | per model | dc_bus |
| `input_voltage_v` | number | V | 0–600 | per model | input_v |
| `load_pct` | number | % rated load | 0–200 | ≤ 90 | load |
| `cooling_fan_status` | enum | - | running, stopped, abnormal_noise | running | fan |
| `fan_filter_condition` | enum | - | clean, clogged | clean | filter |
| `brake_status` | enum | - | released, engaged, mismatch | released while running | brake |
| `fault_timing` | enum | - | accel, decel, hoist_up, lowering, standstill, power_on | - | timing |
| `insulation_record` | enum | - | pass, fail, none | pass | insulation |

Rules:
- Normalization order: alias mapping → unit conversion (registered conversions only) → range check. Out of range → `UNREADABLE`.
- `fault_code` is case-insensitive; confusable characters (0/O, 1/I/l, 5/S, 8/B) are expanded to candidates. Exactly one match against the model's registered codes is accepted; multiple matches stay as candidates and require human confirmation.
- Fault codes are always looked up by the composite key `{model_id}:{fault_code}`.
- `insulation_record` is a lookup of existing maintenance records. The system never instructs a measurement.

## 2. Observation Verification State (L2)

```
EXTRACTED ─┬─> CONFIRMED   (human accepted as-is)
           ├─> CORRECTED   (human edited; original extraction preserved)
           ├─> REJECTED
           └─> UNREADABLE
(same-key conflict) ─> CONFLICT ─> human picks one → CONFIRMED
```

| Use | EXTRACTED | CONFIRMED / CORRECTED |
|---|---|---|
| Equipment identity (`model_id`, `asset_id`, `fault_code`) | ✗ diagnosis cannot start | ✓ required |
| Candidate scoring, evidence selection | ✓ | ✓ |
| Candidate **elimination** (exclusive condition) | ✗ | ✓ |
| Support for the **stop decision** | ✗ | ✓ |
| Experience promotion | ✗ | ✓ |

- Principle: humans confirm only observations that change the decision. The UI asks for identity plus "observations whose confirmation would change the result".
- Conflict: same incident, same key, and (a) different enum values or (b) numeric difference larger than the relevant condition's `margin` → both become `CONFLICT` and evaluate as `unknown`. One re-confirmation request is allowed.

## 3. Fault Signature Matrix and Condition Expressions

### 3.1 Fault signature matrix

For each `{model}:{fault}`, L1 knowledge holds a **cause × observation key** table. Each cell is one of:

| Cell | Meaning | Evaluation |
|---|---|---|
| Condition (`DiagnosticCondition`) | Under this cause, this abnormal value is expected | true → support, false → contradict |
| `NORMAL` | Under this cause, the key is expected within its normal range | normal → support, abnormal → contradict (always weak) |
| `ANY` | Irrelevant to this cause | always unknown; never used for discrimination |

- Missing cells default to `ANY`.
- Condition cells require `source_id` (document section or self-authored seed source).

### 3.2 Condition expression (DSL)

Stored as structured JSON, no string parser.

```json
{"key": "ambient_temp_c", "op": "gt", "value": 40, "margin": 2,
 "strength": "strong", "exclusive": false, "source_id": "SYN-SEC-T01-03"}
```

- `op`: `eq`, `ne`, `in`, `gt`, `gte`, `lt`, `lte`, `between`
- `margin` (numeric only): if `|observed − threshold| ≤ margin` → `unknown`. Values inside measurement tolerance never flip a conclusion.
- `strength`: `strong` (weight 2) or `weak` (weight 1)
- `exclusive`: if `true` and a **confirmed** observation contradicts it, the cause is **eliminated**. Set only when the source explicitly states "if X, this is not the cause". This is the "strong refutation rule" of plan §7.2.
- `eval(cond, obs) -> support | contradict | unknown`:
  - missing observation, `UNREADABLE`/`REJECTED`/`CONFLICT`, unit mismatch, inside margin → `unknown`
  - otherwise expression true → `support`, false → `contradict`

## 4. Cause Score

```
score(c) = base(c) + Σ_k w(c,k) · match(c,k) + prior(c)
```

| Term | Definition |
|---|---|
| `base(c)` | Source-stated frequency: common 1.0, occasional 0.5, rare 0.0; unspecified 0.5 |
| `w(c,k)` | Condition cell strong=2, weak=1; `NORMAL` cell 1 |
| `match` | support +1, contradict −1, unknown 0 |
| `prior(c)` | Experience adjustment (§6.3), absolute value capped at 1.0 |

### 4.1 Candidate state

| State | Condition |
|---|---|
| `ELIMINATED` | An `exclusive` condition contradicted by a **confirmed** observation |
| `ACTIVE` (in H) | Not eliminated and `score(c) ≥ max_score − Δ_keep` |
| `DEPRIORITIZED` | Not eliminated and `score(c) < max_score − Δ_keep`; shown in UI, excluded from evidence selection; returns to ACTIVE if score recovers |

- `Δ_keep = 2` (one strong condition)

### 4.2 Invariants (must be tested)

- `max|prior| (1.0) < Δ_keep (2)`: past experience alone can never push a candidate out of H.
- `max|prior| (1.0) < Δ_stop (2)`: past experience alone can never end a diagnosis.
- Together these make "experience never overrides current observations" (plan §7.2) a numeric guarantee.

## 5. Evidence Selection and Stop Decision

### 5.1 Evidence score

```
P(e) = { (c_i, c_j) ⊂ H : for at least one key k provided by e,
         neither cell is ANY and the expected outcomes differ }
D(e) = |P(e)| / max(1, |H|(|H|−1)/2)
score(e) = D(e) · R(e) − λ · C(e),   λ = 0.2
```

- Expected outcome: condition cell = "abnormal", `NORMAL` cell = "normal". Two different condition cells on the same key differ only if their value intervals do not overlap.
- Hard filters (not weights): `EvidenceType.allowed = false`, already acquired evidence, anything requiring hazardous-zone access, opening an enclosure, or electrical measurement.
- Ties: lower `C(e)` first, then ID order.
- `P(e)` is produced by one graph query (§12.6); only the arithmetic runs in Python.

### 5.2 Cost C(e) and acquirability R(e)

| Category | Example | C(e) | Initial R(e) |
|---|---|---:|---:|
| Screen re-capture | HMI fault screen, nameplate | 0.1 | 0.7 |
| Existing monitoring screen | Temperature/current trend screen | 0.2 | 0.7 |
| Digital record lookup | Operation/load log, maintenance history | 0.2 | 0.9 |
| External visual check (no enclosure opening, safe zone) | External cooling fan, intake filter | 0.4 | 0.5 |
| Enclosure opening, electrical measurement, hazardous zone | Insulation test, terminal check | never requested (`allowed=false`) | - |

- R(e) update on the development set only: `R = (readable + 1) / (attempts + 2)`, frozen before test runs.

### 5.3 Stop decision ("Enough evidence?" in the flowchart)

Checked top to bottom after every new observation.

| # | Condition | Result |
|---|---|---|
| 1 | Identity (model, asset, fault code) not confirmed | Request identity (no equipment-specific guidance) |
| 2 | Unresolved `CONFLICT` | Request re-confirmation; if already requested once → **ESCALATED** |
| 3 | `|H| = 1`, or top − second ≥ `Δ_stop` (2) | go to #4 |
| 4 | Top cause has ≥ 1 support from a **confirmed** observation | **RECOMMENDED** |
| 5 | No safe evidence with `score(e) > 0`, or request limit (3) reached | **ESCALATED** |
| 6 | Otherwise | Request the highest-scoring evidence |

- Passing #3 but failing #4 → request confirmation of an observation supporting the top cause (counts toward the limit).
- `ESCALATED`: no cause-specific procedure is shown. Shows remaining candidates, their support/contradiction, and unknowns, and lets the worker choose an approved procedure or describe their own repair.
- `RECOMMENDED`: shows only the top cause's `Procedure`s with `approval_status=approved` whose applicability covers the current model and document version.

### 5.4 Safety preconditions

- `Procedure.preconditions`: human checklist items (e.g. "work permit issued", "power isolated and locked out").
- The AI can never mark them as checked. Repairs are usually recorded after the fact, so the worker records which checks were done; they are shown prominently but do not block the record.
- Only the procedure's own checks can be recorded; anything else is refused with a plain-language reason.

## 6. Experience Knowledge

### 6.1 Applicability format

```json
{
  "model_id": "PL-CR01",
  "fault_key": "PL-CR01:T01",
  "firmware_scope": ["1.2"],
  "basis_manual_version_id": "SYN-MAN-CR01-v1",
  "conditions": [
    {"key": "fault_timing", "op": "in", "value": ["hoist_up"]},
    {"key": "cooling_fan_status", "op": "eq", "value": "stopped"}
  ]
}
```

- Auto-filled at promotion: model, fault composite key, firmware, document version, **confirmed observations that supported the confirmed cause**, and context keys (`fault_timing`).
- The records manager may add or remove conditions; removals widen scope and are audit-logged.
- P0 compares firmware as a list only (no range expressions).

### 6.2 Applicability verdict

| Verdict | Condition | Effect |
|---|---|---|
| `NOT_APPLICABLE` | Model or fault key differs, or any condition contradicts | Hidden (the demo's "refusal" scene) |
| `REFERENCE_ONLY` | No contradiction but some unknown, or basis document superseded | Shown as a reference case; not scored |
| `APPLICABLE` | All conditions support, status `VERIFIED_ACTIVE`, no unresolved conflict | Contributes prior and past actions/outcomes |

- The verdict and its condition evaluations are stored with the incident's diagnostic version for later replay.

### 6.3 Experience prior

Only `APPLICABLE` experiences with `root_cause_confirmed=true` count.

```
prior(c) = clamp( 0.5 · (#successful experiences confirming c)
                − 0.5 · (#experiences refuting c)
                , −1.0, +1.0 )
```

- Symptom-resolved but root-cause-unconfirmed experiences add 0 to prior; they appear only as "past actions and outcomes".
- Failed experiences appear as "action that did not help under the same conditions"; never generalized into a prohibition rule.
- An experience with one recurrence flag contributes half.

### 6.4 Promotion gate #5: conflict with documents

Only deterministically checkable cases.

| Code | Condition | Handling |
|---|---|---|
| K1 | Confirmed cause not in the current document's cause list for `{model}:{fault}` | Stays `PENDING_REVIEW`; records manager must explicitly acknowledge "cause not in documentation" |
| K2 | Executed action is free text, not linked to an approved `Procedure` | Promotable; the action is never recommended, only shown as history |
| K3 | An `exclusive` condition of the confirmed cause is contradicted by a confirmed observation in the same incident | **QUARANTINED**; record or document is wrong, review required |
| K4 | Basis document superseded | Existing experience drops to `REFERENCE_ONLY` and enters the review queue |
| K6 | A symptom was noticed after the repair (§17.10) | New experience stays `PENDING_REVIEW` until a records manager approves it; the after-repair symptoms are shown with the manual guidance for that cause and to the agent with past repairs |
| K5 | Same applicability and action as a `VERIFIED_ACTIVE` experience but opposite outcome | Both flagged as conflicting, prior contribution 0; new one `PENDING_REVIEW` |

### 6.5 Recurrence

- Definition: **same asset**, **same fault composite key**, within **30 days** of the previous incident's outcome verification.
- Handling: create `(Incident)-[:RECURRENCE_OF]->(Incident)` and an audit event.
- For experiences promoted from the previous incident:
  - 1 recurrence → flagged, prior contribution halved
  - 2 recurrences → automatically `QUARANTINED` for review
- Same fault after 30 days is a new incident, shown as "past occurrences of this fault on this asset".

### 6.6 Novelty check and evidence accumulation

Runs inside the promotion gate, before an `Experience` is created. Goal: new knowledge is added only when it is new; known content only accumulates support.

**Step 1 — structured selection (deterministic, no model).** The action/outcome screen lists the existing causes and approved procedures for the incident's `{model}:{fault}` (same graph query as diagnosis). The technician picks one, or picks "none of these" and writes free text.

**Step 2 — closed-choice suggestion (free text only).** The local model receives the free text and the numbered candidate list (labels only, no IDs) and must answer one number or "none". The answer is validated against the list range; one retry on invalid output, then "no suggestion". The suggestion is shown to the records manager, who confirms "same as #n" or "new". The model never decides.

**Step 3 — classification.**

| Result | Handling |
|---|---|
| **Same experience exists**: same fault key, same confirmed cause (or both unconfirmed), same action, same outcome type, and identical applicability conditions (canonical JSON, sorted) | No new node. Add another `(Experience)-[:DERIVED_FROM]->(Incident)` and `VERIFIED_BY` outcome to the existing experience (support +1) |
| **Known cause/action, new experience** (documented cause and approved procedure, but conditions or outcome differ from every existing experience) | No new L1 node. New `Experience` linked to the existing `Cause`/`Procedure`. If conditions only partly overlap an existing experience, it is still a separate experience, flagged "similar to" for the records manager |
| **New cause or action** (not in documentation) | New `Cause` or `Procedure` node with `origin: "field"`, `approval_status: "pending"` (§6.4 K1/K2). Never recommended while pending; L1 documentation is updated only through a new document version loaded by the operator |

**Prior counting (amends §6.3).** Counts are numbers of verified supporting incidents across `APPLICABLE` experiences, not numbers of experience nodes. The ±1.0 cap is unchanged, so §4.2 invariants still hold.

**Why the model only suggests.** Merging two different actions ("replace fan" vs "clean fan") silently loses new knowledge; keeping two identical ones only creates a duplicate that can be merged later. The costly error is prevented by human confirmation.

Tests: same input twice → support +1, no new node; "none" path → pending field node, not recommended; invalid model output → no suggestion, flow continues.

## 7. Incident State

```
OPEN ──> AWAITING_EVIDENCE ──> (diagnosis runs synchronously; no stored DIAGNOSING state)
                │
      ┌─────────┴─────────┐
      v                   v
 RECOMMENDED          ESCALATED
      └─────────┬─────────┘
                v  (repair recorded, usually after the fact; also allowed straight from OPEN/AWAITING_EVIDENCE)
         ACTION_RECORDED
                v
        OUTCOME_VERIFIED ──> CLOSED (when a records manager saves it as knowledge)
(any state before ACTION_RECORDED) ──> CANCELLED
```

- From `RECOMMENDED`/`ESCALATED`, new evidence runs the diagnosis again (diagnostic version +1).
- In `RECOMMENDED`, a documented procedure must be one of the recommended ones. In `ESCALATED`, the worker may pick any approved procedure for the fault or describe their own repair; the action is recorded as "not AI-recommended".
- There is no pre-repair approval step in PortLens. Work orders, permits and lock-out are handled by the site's existing maintenance and safety processes; PortLens records which safety checks the worker confirmed.
- `CLOSED` never reopens; a repeat creates a new incident linked by `RECURRENCE_OF`.
- Saving as knowledge is allowed only after `OUTCOME_VERIFIED`, and closes the incident. A verified incident that is never saved stays `OUTCOME_VERIFIED` and keeps its full history.
- Disallowed transitions are rejected by the API (one transition table function, tested).

## 8. Roles and Authentication

| Role | Permissions |
|---|---|
| Technician (worker) | Create incidents, upload evidence, enter and confirm readings, run diagnosis, tick safety checks, record repairs and results |
| Records manager | Everything a technician can do, plus: save verified incidents as reusable knowledge, resolve records on hold or waiting for review, withdraw knowledge |

Accounts are created by whoever runs the server (`scripts/create_user.py`); there is no admin role in the app.

Two-person rule:
- A records manager cannot save as knowledge an incident whose repair they recorded themselves (`ExecutedAction.actor`). Another records manager must do it.
- Everything else is traceable rather than gated: every write is attributed to a named account in the audit chain (§9).

Authentication (P0):
- Local accounts only. Passwords stored with Python stdlib `hashlib.scrypt` (no extra dependency).
- HttpOnly, SameSite=Strict session cookie, 8-hour expiry (one shift).
- Every write API checks roles server-side (hiding buttons is not access control).
- Approved-device registration and directory sign-in (LDAP/AD) are P1.

## 9. Audit Chain

- **One global chain** for the whole store; the single writer thread defines the order.
- `AuditEvent`: `seq` (global), `subject_type` (incident | experience | knowledge | account), `subject_id`, `event_type`, `payload_hash`, `prev_hash`, `hash`, `actor`, `timestamp`
- `hash = sha256( seq || prev_hash || canonical_payload )`; canonical JSON = sorted keys, compact separators, UTC ISO-8601 with `Z`.
- Linked via `(Incident|Experience)-[:HAS_AUDIT_EVENT]->(AuditEvent)`. Incident timelines and experience histories are filtered views of the same chain.
- Promotion/revocation events link to both the incident and the experience (one event).
- The verify API recomputes the chain and returns the first mismatching `seq`. Users see only a sentence such as "Possible tampering at record N".
- The head hash is written to `storage/audit_head.txt` on start and shutdown. This does not stop a full rewrite by an administrator but enables after-the-fact comparison.

## 10. Presentation Layer

- The engine returns internal values (IDs, enums, scores); a presenter produces user-facing text.
- Field UI: no internal IDs, uppercase status codes, JSON, or raw scores. Scores become "likely / possible / unlikely" with reasons.
- Judge/developer view (graph paths, Cypher, node IDs) lives on a separate route not linked from the field UI.
- Test: presenter output contains no ID patterns (`[A-Z]{2,}-`, UUID), uppercase status codes, or `{}[]`.
- All UI text is English.

## 11. Worked Example (seed T01 overheating, PL-CR01) — fixed test values

Four causes (all base 0.5):

| Cause \ Key | cooling_fan_status | fan_filter_condition | ambient_temp_c | output_current_pct |
|---|---|---|---|---|
| Cooling fan failure | in[stopped, abnormal_noise] strong, **exclusive** | ANY | NORMAL | NORMAL |
| Clogged filter | NORMAL | eq clogged strong | NORMAL | NORMAL |
| High ambient | NORMAL | NORMAL | gt 40 (m 2) strong | NORMAL |
| Sustained overload | NORMAL | NORMAL | NORMAL | gt 100 (m 5) strong |

Evidence: trend screen (C .2, R .7) / load log (`load_pct`, C .2, R .9; overload gt 90 weak, others NORMAL) / external fan check (C .4, R .5) / intake filter check (C .4, R .5)

1. Identity confirmed, H = 4, 6 pairs
   - Trend screen: 5 pairs → D .833 → **0.543** ← requested
   - Load log: 3 → .5 → 0.41
   - Fan check: 3 → .5 → 0.17
   - Filter check: 2 → .333 → 0.087
2. Observed (confirmed): ambient 32 °C, current 85 %
   - Fan 2.5, Filter 2.5, Ambient −0.5, Overload −0.5 → with `Δ_keep` 2, H = {Fan, Filter}
3. H = 2, 1 pair
   - Fan check: D 1 → **0.42** ← requested
   - Filter check: fan cause cell is ANY → 0 → −0.08
   - Load log: both NORMAL → 0 → −0.04
4. Observed (confirmed): fan stopped → Fan 4.5, Filter 1.5 → |H| = 1 with confirmed support → **RECOMMENDED** after 2 requests
5. Follow-up incident with an `APPLICABLE` experience for the same cause: Fan gets +0.5 at step 1, but per §4.2 the number of requests does not drop. Experience contributes **ranking, past actions, and warnings about failed actions**.
6. Same fault with different `fault_timing`, or model PL-ST01 → `NOT_APPLICABLE`, hidden.

Every intermediate value above is pinned as a fixed-value test in `tests/`.

## 12. Graph Model

This section is authoritative for the graph and replaces the relationship list in plan §6 where they differ (changes in §12.7).

### 12.1 Labels

Labels are PascalCase singular nouns; one primary label per node. Layer membership (L1–L4) is a node property `layer`, not an extra label, so a node never changes label.

| Layer | Labels |
|---|---|
| L1 Foundational | `EquipmentModel`, `Equipment`, `Component`, `FaultCode`, `Cause`, `DiagnosticCondition`, `ObservationKey`, `EvidenceType`, `ManualVersion`, `SourceSection`, `Procedure` |
| L2 Observational | `Incident`, `Evidence`, `Observation` |
| L3 Diagnostic | `Hypothesis`, `EvidenceRequest`, `Recommendation` |
| L4 Experiential | `ExecutedAction`, `Outcome`, `Experience` |
| Cross-cutting | `AuditEvent`, `User` |

`ObservationKey` (one node per registry key in §1) and `User` (accounts, role, scrypt hash) are new compared with the plan.

### 12.2 Relationship direction rules

Relationship types are UPPER_SNAKE verbs. Direction carries meaning only; queries may traverse either way, so reverse duplicates are never stored.

| Rule | Direction | Examples |
|---|---|---|
| Instance → type | specific to general | `(Equipment)-[:INSTANCE_OF]->(EquipmentModel)`, `(Hypothesis)-[:INSTANCE_OF]->(Cause)` |
| Owner → part | whole to part | `(EquipmentModel)-[:HAS_FAULT]->(FaultCode)`, `(Incident)-[:HAS_OBSERVATION]->(Observation)` |
| Derived → source | conclusion to provenance | `(Observation)-[:EXTRACTED_FROM]->(Evidence)`, `(DiagnosticCondition)-[:DOCUMENTED_IN]->(SourceSection)`, `(Experience)-[:DERIVED_FROM]->(Incident)` |
| Event → context | what happened to where | `(Incident)-[:OCCURRED_IN]->(Equipment)` |
| Newer → older | version chain | `(ManualVersion)-[:SUPERSEDES]->(ManualVersion)`, `(Incident)-[:RECURRENCE_OF]->(Incident)` |

### 12.3 Unique IDs

- Every node has a string `id`, unique per label, enforced by a uniqueness constraint. If the Relate version lacks constraints, the repository layer checks before write and a test proves duplicates are rejected.
- The database's internal element ID is never stored, returned or shown.
- L1 seed IDs are deterministic: `{type}:{scope}:{name}[@v{n}]`, e.g. `cause:PL-CR01:fan_failure`, `cond:PL-CR01:fan_failure:fan_status@v1`. Reloading the same seed `MERGE`s on `id`, so node and relationship counts do not change.
- Runtime IDs (incidents, evidence, actions, …) are UUID4 from the application, plus `created_at`.
- Natural keys get their own unique property: `FaultCode.key = "PL-CR01:T01"`, `Equipment.asset_id`, `AuditEvent.seq`.
- Write requests carry an `idempotency_key` (unique on `Incident`, `ExecutedAction`, `Outcome`, `Experience`); a repeated request `MERGE`s to the same node.
- `Evidence.sha256` is indexed; the same file uploaded twice to one incident links to the existing `Evidence`.

Constraints and indexes created at startup:

| Kind | Target |
|---|---|
| Unique | `id` on every label; `FaultCode.key`; `Equipment.asset_id`; `AuditEvent.seq`; `idempotency_key` on the four write labels; `User.username` |
| Index | `Incident.status`, `Experience.status`, `Evidence.sha256`, `ObservationKey.key` |

### 12.4 Many-to-many

Rule: use a plain relationship when the link holds only scalar facts. Turn the link into a node (reify it) when it needs its own version, its own provenance link, or links to other nodes.

| Pair | Form | Why |
|---|---|---|
| FaultCode ↔ Cause | `(FaultCode)-[:POSSIBLE_CAUSE {frequency, source_id}]->(Cause)` | One cause raises several codes; one code has several causes. Frequency (base(c)) belongs to the pair, so it lives on the relationship |
| Cause ↔ ObservationKey (signature matrix cell) | **node** `(Cause)-[:DISTINGUISHED_BY]->(DiagnosticCondition)-[:ON_KEY]->(ObservationKey)` | A cell needs a version, a source section and test values; relationships cannot point to nodes |
| EvidenceType ↔ ObservationKey | `(EvidenceType)-[:PROVIDES]->(ObservationKey)` | One evidence yields several keys; one key comes from several evidence types |
| Incident ↔ Cause | **node** `Hypothesis` | Needs score, status and diagnostic version per run |
| Hypothesis ↔ Observation | `-[:SUPPORTED_BY {condition_id, weight}]->` / `-[:CONTRADICTED_BY {…}]->` | Scalar facts only |
| Procedure ↔ SourceSection | `(Procedure)-[:SUPPORTED_BY]->(SourceSection)` | Scalar-free link |
| ManualVersion ↔ EquipmentModel | `(ManualVersion)-[:APPLIES_TO]->(EquipmentModel)` | One manual covers several models and vice versa |
| Outcome ↔ Evidence | `(Outcome)-[:BEFORE]->(Evidence)`, `(Outcome)-[:AFTER]->(Evidence)` | Replaces `before_refs`/`after_refs` ID lists; ID lists are never stored as properties |

`ANY` cells of the signature matrix have no `DiagnosticCondition` node.

### 12.5 Version history

Three patterns, chosen by what changes.

1. **Knowledge content (L1: `ManualVersion`, `Procedure`, `DiagnosticCondition`) — immutable versions.**
   A change creates a new node (`…@v2`) sharing `lineage_id`, linked `(new)-[:SUPERSEDES]->(old)`; the old node gets `valid_to` and is never edited. Current version = no incoming `SUPERSEDES`.
   Because versions are immutable, anything that links to the exact version it used (hypotheses, recommendations, experiences) is a point-in-time snapshot for free.
2. **Experience content — same pattern.** Editing applicability on re-review creates a new `Experience` that `SUPERSEDES` the old one.
3. **Status (`Incident.status`, `Experience.status`, `Observation.verification_status`) — mutable property.** The history of status changes is the audit chain (§9); every change writes an `AuditEvent` in the same transaction.

Diagnosis runs: each run writes a new set of `Hypothesis` nodes tagged `diagnostic_version = n` and linked to the exact `DiagnosticCondition` versions used; earlier sets are kept. `Incident.diagnostic_version` points to the latest. Replay = query by version.

Observation correction: `extracted_value` (from the model) is kept unchanged; `value` holds the confirmed/corrected value, plus `verified_by` and `verified_at`.

### 12.6 Evidence selection query

```cypher
MATCH (e:EvidenceType {allowed: true})-[:PROVIDES]->(k:ObservationKey),
      (c1:Cause)-[:DISTINGUISHED_BY]->(d1:DiagnosticCondition)-[:ON_KEY]->(k),
      (c2:Cause)-[:DISTINGUISHED_BY]->(d2:DiagnosticCondition)-[:ON_KEY]->(k)
WHERE c1.id IN $H AND c2.id IN $H AND c1.id < c2.id
  AND NOT e.id IN $acquired
  AND d1.valid_to IS NULL AND d2.valid_to IS NULL
  AND d1.cell <> d2.cell
RETURN e.id AS evidence, c1.id AS a, c2.id AS b
```

- Returns discriminated pairs; Python counts distinct pairs per evidence and applies §5.1. This keeps the query inside a basic Cypher subset.
- Two `ABNORMAL` cells on the same key with non-overlapping intervals also discriminate; that interval check runs in Python on a second query returning `ABNORMAL`/`ABNORMAL` pairs.
- Test: changing only graph data (adding a condition node) changes the requested evidence, proving the request is not hard-coded.

### 12.7 Changes from plan §6

| Plan | Now | Reason |
|---|---|---|
| `(DiagnosticCondition)-[:REQUIRES]->(EvidenceType)` | `(DiagnosticCondition)-[:ON_KEY]->(ObservationKey)<-[:PROVIDES]-(EvidenceType)` | Several evidence types can answer the same key; selection becomes a graph pattern |
| `Outcome.before_refs`, `after_refs` | `BEFORE` / `AFTER` relationships | No ID lists in properties |
| `(Cause)-[:DISTINGUISHED_BY]->(DiagnosticCondition)` only | plus `DOCUMENTED_IN` per condition and `cell` property | Matrix cells need provenance |
| — | `ObservationKey`, `User`, `RECURRENCE_OF`, `(Experience)-[:CONFLICTS_WITH]->(Experience)`, `(Experience)-[:CONFIRMED_CAUSE]->(Cause)`, `(Experience)-[:FOR_FAULT]->(FaultCode)`, `SUPERSEDES` on `Procedure`/`DiagnosticCondition`/`Experience` | Needed by §6 and §8 |
| AuditEvent per incident | Global chain, linked from any subject | §9 |

### 12.8 Node granularity (what becomes a node)

A node is created only for something that has its own identity **and** is cited, versioned, or linked on its own. Text is never split into words, tokens or morphemes inside the graph.

| Source | Graph unit | Not a node |
|---|---|---|
| Manual / document | `ManualVersion` → `SourceSection` (one section, sub-section, or one fault-table row) with page, section number, `sha256` of its text, and a file reference to the text | sentences, words, tokens |
| Fault table row | Curated by a human into `FaultCode`, `Cause`, `DiagnosticCondition`, each with `DOCUMENTED_IN` → that `SourceSection` | automatic LLM-extracted relations (L1 is reviewed knowledge only) |
| Procedure | `Procedure` node; `steps` and `preconditions` as ordered string lists | individual steps (P0); become nodes only if a step must be cited or versioned alone |
| VLM output | `Observation` per canonical key (§1) | free-text model answer (kept in a file, hash in the graph) |
| Photo / PDF bytes | `Evidence` with `sha256` and relative path | the bytes themselves |

Keyword search for baseline B tokenizes section text in a separate in-memory index, outside the graph. English text uses whitespace/punctuation tokens; morphological analysis is needed only if Korean source text is added later, and still stays outside the graph.

## 13. Storage, Retention and Compaction

Facts (relate-db 1.5.0 docs, 2026-12-07): the whole graph and its indexes live in RAM; a `.rl` file grows to its peak and never shrinks; checkpoints run every 300 s and on clean close; one writer process per store; a connection is bound to the thread that opened it; one commit ≤ 64 MiB, one statement ≤ 4 MiB. The `relate` CLI (`relate clone`) is not shipped with the pip package.

### 13.1 Keep the graph small

- Bytes never enter the graph: photos, PDFs, raw model responses and section text are files; the graph holds `sha256`, relative path and extracted values only.
- Evidence files are content-addressed: `storage/evidence/<sha256[:2]>/<sha256>.<ext>`. The same photo uploaded twice is stored once.
- One commit per user action; never batch a whole import into one commit above a few MiB.

### 13.2 Hot store and archive

Raw incidents are history, knowledge is the summary. Every fault occurrence is one `Incident` (needed for audit and
for "seen N times"); knowledge grows only by novelty (§6.6): known content adds support to an existing `Experience`,
only new content creates nodes.

| Kept in hot store `storage/portlens.rl` | Moved to archive |
|---|---|
| All L1 knowledge versions | Finished incidents (`CLOSED`, `CANCELLED`, or verified but never saved) older than the retention window **that no `Experience` was derived from**, with their observations, evidence, hypotheses, recommendations, actions and outcomes |
| All `Experience` nodes, including revoked and quarantined (excluded from retrieval by status, never deleted) | Their evidence files (unless another hot incident uses the same file) |
| Every incident any `Experience` was derived from (knowledge provenance is pinned, so `DERIVED_FROM` always resolves; no stub nodes needed) | |
| Open incidents and incidents finished within the retention window | |
| All audit events (the global hash chain stays complete; archived incidents' events are also copied into the archive) | |

- Archive unit: `storage/archive/<YYYY-QN>/<timestamp>/` with `nodes.jsonl`, `rels.jsonl`, `audit.jsonl` and a manifest (counts + sha256). The same JSONL format as backups, so `scripts/maintenance.py restore` can load any archive into a separate store for inspection.
- Order: write files → re-read and check against the manifest → delete from hot in one transaction with an `incidents_archived` audit event (archive reference, count, hash) → move evidence files.
- Counts survive: each archived incident adds 1 to `FaultCode.archived_incidents`, and "seen N times" = hot incidents + archived count.
- A `RECURRENCE_OF` link from a hot incident to an archived one is removed with the archived node; the reference stays in that incident's `incident_opened` audit event. (Recurrence only looks back 30 days, retention is 180, so live recurrence logic is unaffected.)
- Retention window: 180 days (`store.RETENTION_DAYS`). Run with the server stopped: `python scripts/maintenance.py archive [--days N]`.

### 13.3 Compaction (reclaiming disk)

Deleting from a `.rl` frees RAM but not disk. Compaction = rebuild:
1. Export current state to JSONL (`nodes.jsonl`, `rels.jsonl`, sorted by id) with a manifest of counts and a content hash.
2. Load into a new `.rl` in a temp path, verify counts and hash, run the smoke query set.
3. Stop writes, atomically rename new over old, keep the previous file as `portlens.prev.rl`.

The same JSONL export is the backup format and the archive transport, so one code path serves backup, archive and compaction. Runs automatically at startup when the file is > 2× its size right after the last compaction (`storage/compaction.json`), or by `python scripts/maintenance.py compact`. The rebuilt store must match the export's content hash and pass audit-chain verification, otherwise the original is left untouched.

### 13.4 Capacity guard

- Budget: logical graph size cap 2 GiB on the 32 GB target PC (the VLM also needs RAM).
- `/health` reports node/relationship counts and file size. At 70 % of budget: warning to the operator. At 80 %: archive job is proposed. The engine never deletes automatically.
- `/health` reports file size against the budget in plain English. Relate's own logical-graph-size limit is **not set yet** (setting name unverified).

### 13.5 Configuration (P0)

| Setting | Value |
|---|---|
| Layout | single `.rl` file (simple to copy and submit); directory store is the production option because it allows backup while running |
| Writer | one FastAPI worker, one dedicated DB thread that opens, uses and closes the only connection; all reads and writes go through its queue |
| Transactions | `autocommit = False` for any multi-statement write; `commit()` once per user action |
| Checkpoint | default 300 s, plus explicit `close()` on shutdown |
| Backup | JSONL export to `storage/backup/latest/` on every clean shutdown, plus `scripts/maintenance.py backup` on demand (no daily scheduler yet); restore test = load export into a fresh store and compare content hash (tested) |

## 14. Fault and Repair Reports

Three layers, each with its own rule:

| Layer | What | Rule |
|---|---|---|
| Report | One document per incident, number `PL-<year>-<5-digit sequence>` | Issued automatically when the repair result is recorded (and on demand if an issue was missed). Issued once and never edited. Kept forever: reports are not archived or purged |
| Incident history | Raw readings, photos, actions, results | Never deleted. Old finished incidents not used by knowledge may move to the archive files (§13.2) |
| Knowledge | `Experience` nodes | Grows only by novelty (§6.6). A repeat of known content adds +1 support and links the new incident, so the knowledge list shows every supporting report number |

- Content is filled only from recorded data by a fixed template (no model writes text): equipment and fault, readings before and after, diagnosis candidates, suggested procedure, what was done and by whom, safety checks recorded, whether the suggestion was followed, result, confirmed cause, who checked it, repeat-fault link, and the audit-chain check at issue time. Plain English only; no internal identifiers (tested with the same rule as the UI).
- Integrity: the file's sha256 is stored on the `Report` node and in a `report_issued` audit event. Opening a report re-hashes the file and reports "intact", "changed" or "missing".
- Storage: `storage/reports/<year>/<number>.html` (printable to PDF from the browser). Write order: render → temp file → graph node + audit event in one transaction → rename. A failed transaction removes the temp file.
- Numbering: sequence per calendar year (UTC) allocated inside the write transaction; the uniqueness constraint on `Report.number` rejects any duplicate.
- Corrections (P1): a corrected report will be a new number that references the old one; the old file is never changed.
- Period reports (weekly/monthly summaries from the frequency view) are P1.

## 15. Symptom-First Triage (no fault code)

Field reality: a technician may see a symptom (fan not turning, burnt smell, hot cabinet) before, or without, a
fault code on the screen.

1. **Input.** Any mix of: a free-text description, typed readings, a photo of the screen or of the part.
2. **Reading.** The local model turns the description into readings, using only the listed reading names and
   allowed values (`core/perception/symptoms.py`). The photo path uses the existing photo reader, which may also
   report clearly visible part conditions. Everything goes through the same trust boundary
   (`normalize_value`) and is marked "needs checking". Without a model, the technician picks readings by hand.
3. **Candidates.** Every documented cause of every fault code of the equipment's model
   (`EquipmentModel -HAS_FAULT-> FaultCode -POSSIBLE_CAUSE-> Cause -AFFECTS-> Component`).
4. **Clear symptoms (readings).** The same signature matrix and engine as §4 score every cause.
5. **Vague symptoms (words).** The model reasons over the technician's words against the manual knowledge taken
   from the graph: every cause of the model with its part and typical signs (`Cause.signs`), and the available
   checks. It sees numbered items only (no ids), answers with up to 3 cause numbers, a one-sentence reason each,
   and up to 2 check numbers (`core/perception/reasoner.py`).
6. **Merge: readings beat guesses.** Causes supported by readings come first; the model's picks follow; a model
   pick that confirmed readings rule out is dropped and named as "ruled out by your readings".
7. **Narrow down first.** Until one cause stands out (the §5.3 stop rule: gap of 2 and at least one reading a
   person has checked), PortLens asks ONE question at a time: the check that best separates the remaining
   causes (§5.1), or the model's suggested check, or the confirmation of an automatically read value. Answers are
   checked readings. No repair is shown while narrowing.
   When one cause stands out, PortLens speaks the manual's procedure for it in plain words
   (`core/perception/guide.py`): the model rephrases the numbered safety items and steps; the answer is accepted
   only if every item is covered, nothing else is cited, safety items come first and each sentence is short.
   Otherwise one retry, then a fixed sentence built from the manual text. The technician decides what to do and
   records it afterwards (§7).
7a. **Symptoms nobody listed (smell, sound, "it feels wrong").** The graph does not hold a list of every possible
   symptom; it holds the manual's causes and each cause's typical signs in plain words. When the candidates come
   from the technician's words, the model writes ONE follow-up question from those signs (look, listen, smell or
   ask the operator; never open or touch live equipment), the technician answers in any words, and the model
   reasons again with the whole question-and-answer history (kept by the client, treated as data; never cut,
   see the harness note). The model stops asking when it repeats itself; a site setting caps the count. When the model settles on one cause after at least one answer, PortLens first asks for
   the reading that would confirm it (the cause's own abnormal sign). A confirming answer gives normal guidance;
   an answer that shows the sign is absent drops the cause ("ruled out by your readings"). Only a cause with no
   reading left to check is guided from words alone, marked "based on your description, not on a checked
   reading". Follow-up questions are accepted only if they are a short question and more than one cause remains.
   New symptoms enter the knowledge only after they happen: the incident's description and verified result.
8. **Unknown symptoms.** Without a fault code the manual's list is not exhaustive, so a cause is "pointed to" only
   by its own abnormal sign; readings that merely look normal never crown a cause. When nothing is left to ask and
   no cause shows its own sign, PortLens says the symptom is not in the manual, tells the technician to keep the
   crane safe and call a senior technician, and to open an incident with the fault code "Other" (one per model,
   no documented causes; diagnosis hands over to the person). The cause and repair they record go through the
   normal gates and the novelty check (§6.6) and become field knowledge once a records manager confirms them.
9. **Hand-over.** The technician opens an incident for the chosen fault code; the readings move with it.
   Readings read automatically stay "needs checking" (the client can only lower a reading's status, never raise it).
10. Triage is advisory and stores nothing; the incident and its audit trail start when the technician opens it.

Graph addition: `Component` nodes (one per part name per model), `Cause -AFFECTS-> Component`, and `Cause.signs`
(typical signs in plain words, the manual's symptom description).

**Model harness (all model calls).** Numbered closed choices only; strict JSON validation (range, type, repeats);
one retry; any exception (model down, timeout, HTTP error) degrades to "unavailable" and the flow continues by
hand; technician text is marked as data; model-written reasons are cut to 200 characters and stripped of brackets.
Input is never cut silently: one site setting (`PORTLENS_MODEL_INPUT_CHARS`) reflects the deployed model's context
size, and input beyond it is refused with a plain message.

## 16. Fault-Finding Agent

The model drives the conversation; the knowledge graph is the gate (`core/agent/triage_agent.py`).

**Stack.** LangGraph state graph (agent node ↔ tool node), tool calling through any OpenAI-compatible server
(vLLM), optional Langfuse tracing (self-hosted; off unless configured, so nothing leaves the machine by default).

**The model decides every step** by calling one of these tools:

| Tool | What it does | Ends the turn |
|---|---|---|
| `related_causes` | Starting set: causes connected to the given fault code and to the readings so far, not the whole manual | no |
| `list_parts`, `causes_for_part` | Widen by part: the parts with documented causes, then the causes of one part | no |
| `list_manual_causes` | Widen fully: every cause of the equipment model with part and typical signs | no |
| `cause_details` | Which readings indicate a cause, and which can still be requested | no |
| `past_verified_repairs` | Verified field repairs for a cause, followed through the graph to the incident, crane, readings before the repair and report | no |
| `same_part_causes` | Other manual causes on the same part, with how often each was the verified cause | no |
| `linked_causes` | What the manual says a cause can lead to and what can lead to it (`CAN_LEAD_TO`) | no |
| `check_readings` | What the readings so far support and rule out; readings that can be requested | no |
| `ask_technician` | One short question (look, listen, smell, ask the operator) | yes |
| `request_reading` | Ask for one checkable reading | yes |
| `propose_cause` | Propose a manual cause with a reason; the gate accepts or refuses | if accepted |
| `not_in_manual` | Declare the manual does not cover this (§15.8) | yes |

**Dynamic context.** The model is not handed the manual or the site's history. It starts from the part of the
graph connected to the incident and pulls more only when it chooses to. A fault code (typed, or read from a photo
when exactly one registered code matches) is a starting point, never proof: readings and the description can
point to causes under another code, and the model may widen at any time. When an accepted cause belongs to a
different fault code than the one given, the technician is told to read the code again. The graph passes no
verdict on the code. It shows links from both sides: the causes under the code, the causes a reading points
to, and the causes whose typical signs share words with what the technician said. The model compares them and,
when it sees no connection, asks the technician to read the code again (`recheck_fault_code`, once per
conversation, with its own one-sentence reason); a registered code in the answer replaces the first one.

**Meaning search inside the graph.** The text of every cause (name and typical signs) and every recorded
symptom is stored on its node as a vector and indexed by the database. The technician's words are matched to
the closest causes, and to similar words said before, which are followed in the same query to the incident,
the knowledge verified from it and its cause. Vectors only find entry points; the manual's text is not cut
into chunks. The embedding model runs inside the application; when it is unavailable the agent links by shared
words instead.

**Conversations.** A technician has one conversation in progress; others wait on hold and can be resumed, and
a resumed one comes back as it was left. The conversation is stored in the graph with the agent's own earlier
steps, so the next turn continues from them instead of looking everything up again. A changed description or
a different piece of equipment starts a new conversation.

**The path on the screen.** Each connection the agent follows (fault code to cause, the technician's words to
a cause close in meaning, earlier words to the incident's verified cause, cause to the reading that can
confirm it, cause to the gate's answer) is recorded in plain words and drawn as boxes and arrows. Causes added from site
experience are labelled as such in every list, so they are not mistaken for the manual's own.

**The gate decides only this:** a proposed cause must be a manual cause; it is refused when a checked reading
rules it out; it is refused "for now" while a reading can still confirm it (the refusal names that reading);
with no reading left it is accepted as "from the description only". `not_in_manual` is refused while a checked
reading supports a cause. Repeated or malformed questions are refused. Every refusal returns to the model as a
tool result and the model chooses its next step.

**The model never writes repair steps.** An accepted cause gets the manual's procedure, spoken in plain words (§15.7).

**Fallback.** No model, no tool call, an error or the step limit (`PORTLENS_AGENT_STEPS`, default 12 tool calls
per turn) → the fixed steps of §15 answer instead, and the screen says so.

**Transparency.** Each turn returns "what the assistant did" in plain sentences, including refused proposals.

**State.** One turn per request; the client keeps the description, the questions and answers, and the readings.

**Settings.** `PORTLENS_VLM_URL`, `PORTLENS_VLM_KEY` (bearer key for a rented or shared server),
`PORTLENS_VLM_MODEL`, `PORTLENS_VLM_TIMEOUT` (default 30 s), `PORTLENS_MODEL_INPUT_CHARS`, `PORTLENS_AGENT_STEPS`,
`LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` / `LANGFUSE_HOST`.

## 17. Symptoms Become Knowledge; the Manager Decides What Joins the Manual

1. **The technician's words are kept.** When an incident is opened from the assistant, the first description and
   every question and answer are saved on the incident, in the technician's own words. Nothing is classified or
   mapped to a symptom list.
2. **The report shows them** under "What the technician reported", next to the readings, repair and result.
3. **The agent sees them later.** `past_verified_repairs` follows a verified repair back to its incident and
   returns what the technician said at the time, so a similar description can be recognised next time.
4. **Field-reported causes wait for the records manager.** A cause written in the field (not in the manual) is
   stored as pending. The manager sees each pending cause with its verified cases, what technicians reported and
   what repairs were done.
5. **The manager decides.** "Add" requires the part and the typical signs, and may include procedure steps and
   safety checks; the cause is then linked to its fault code, its part and (if given) an approved procedure, and
   the assistant can propose it from then on. "Reject" keeps the record in the history only. The decision is
   made once and is written to the audit trail. Technicians cannot decide.
6. Until the manager adds it, the assistant cannot propose a field-reported cause (§16 gate: manual causes only).
7. **Words are refined when the result is recorded.** Just before the report is issued, the model turns the
   technician's words into at most five short symptom statements (what was seen, heard, smelled or felt; no
   causes, no repairs). It may reuse a symptom already recorded for the equipment model, by number, instead of
   writing it again. Each statement is a `Symptom` node: `Incident -SHOWED-> Symptom`. The report shows the
   symptoms and, below them, the words as they were said. No model or invalid output: no symptom is linked.
8. **Symptoms connect incidents to causes through the graph**, with no stored shortcut:
   `Symptom <-SHOWED- Incident <-DERIVED_FROM- Experience -> cause`. The agent tool `symptoms_seen_before`
   returns each recorded symptom with the cause verified afterwards and the number of verified incidents.
   Symptoms are never entered in advance; they exist only because an incident showed them.
9. **Split causes are merged by the manager.** For each pending cause the model may point at one existing cause
   of the same equipment model that looks the same (§6.6 rules: closed choice, the manager decides). "Same"
   moves the verified cases to the chosen cause, marks the reported cause as merged and keeps a `SAME_AS` link.
10. **Notes during the incident.** Until the result is recorded, the technician can add what they notice, one
    line at a time, in their own words. A note written after a repair was recorded is kept apart. When the
    result is recorded, the words from before the repair and the notes from after it are refined separately:
    `Incident -SHOWED {phase: before | after}-> Symptom`. The report lists "Symptoms" and "Noticed after the
    repair" separately. Only "before" symptoms are returned by `symptoms_seen_before`, because a symptom that
    appears after a repair describes the repair's result, not the fault.

## 18. Manual Text and Graph Are Kept Apart

1. The manual is a document on disk. The graph holds what was taken from it: causes, conditions, procedures.
2. `ManualVersion` records the document it was built from: path (`source`), page count and SHA-256. Each fault
   code's `SourceSection` carries the page. A manual edited without rebuilding the graph no longer matches the hash.
3. Causes added by the records manager (§17) have origin "field" and no source section, so they are never
   confused with the manufacturer's text.
4. A new manual version supersedes the old one (§12: old nodes get `valid_to`, K4 sends knowledge based on the
   old version to review). Uploading a manual and comparing versions on screen are not built.
5. The synthetic PL-STS40 manual (31 fault codes, 105 causes) is generated together with its seed by
   `scripts/build_sts_manual.py`, and a test checks that text and graph agree.
