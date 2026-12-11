# PortLens

**Learns only what was verified. Uses it only where it fits. Unlearns what proves wrong.**

A closed-network, graph-gated fault-finding assistant for industrial equipment maintenance — built on embedded single-file **Relate**.

**Demo Video (1:55):** [Watch PortLens — Connected Context Demo on YouTube](https://youtu.be/R3dWSN_Jyps)

### In one picture: a manager fixes the graph while the technician waits

| 1. The technician uses site slang | 2. A manager stops the assistant and links the word | 3. The same turn is made again on the changed graph |
|---|---|---|
| ![Technician says 'the lift won't leave the bottom'; the assistant asks which lift](docs/screens/technician-before.png) | ![Manager links 'lift' to the Elevator part in the Live view](docs/screens/manager-linking.png) | ![The technician's question is replaced by an elevator question](docs/screens/technician-after.png) |

![Manager's Live view after the link: 'lift' means Elevator, only elevator causes remain, and the path through the graph](docs/screens/manager-live-after.png)

Captured from the running app with the Meta Model API (`QC-02`, synthetic data).

> **Note:** The company (*Homil Inc.*), equipment models (`PL-CR01`, `PL-ST01`, `PL-STS40`, `PL-RTG16`), fault manuals, and incident examples in this repository are fictional synthetic data created for this demonstration.

---

## Use Case

Port and industrial equipment makers have to support field maintenance remotely, while port terminals increasingly run on **closed networks** where outbound internet access and external cloud AI services are restricted.

PortLens runs entirely inside the site network on a local server (with an open-weights OpenAI-compatible model hosted on-site, so nothing leaves the site). PortLens was built and tested against self-hosted **Qwen3-VL 8B** on vLLM; for reproducibility, the demo runs on the hosted **Meta Model API** through the same OpenAI-compatible interface, standing in for the on-site model:

- **Technicians** describe faults in plain, informal words (or upload a photo of a drive fault screen, with a vision-capable model) in a clean role-specific chat UI.
- **The model decides** what to look up, ask, record, and propose through four tools (`look_up`, `ask`, `record`, `conclude`), while **the Relate knowledge graph deterministically verifies every step** (fail-closed): manual causes only, confirmed readings rule out causes, checkable readings cannot be bypassed, live-equipment/bypass instructions are refused, and approved manual repair procedures are shown **word for word** (never rewritten by an LLM). Code checks facts only; the order of steps is the model's. When the technician's words do not point clearly to one part, the graph tells the model which parts they could mean, and the model decides whether to ask.
- **A value heard in the technician's words never rules a cause out on its own:** it sets causes aside until they tap **I measured this**. A repair that did not fix the fault sets its cause aside instead of ruling it out. Accepting the cause is a server record (who, which turn, which repair version, which readings) in the audit chain, and the repair steps come with it.
- **Technicians see each step in plain words while a turn runs** ("Looked at the causes for: elevator…"), streamed live over SSE, never internal codes.
- **Records managers** watch live conversations, pause the assistant mid-turn, link site slang to real equipment parts or manual signs in real time, and let the turn re-run on the updated graph.
- **Verified repairs become reusable knowledge** only after before/after readings are recorded and a records manager *who did not perform the repair* approves promotion (two-person rule). Past experience is reused only when equipment model and conditions match, with bounded influence, automatic recurrence decay/quarantine, revocation, and a tamper-evident SHA-256 audit chain.

---

## How It Uses Relate

- **Mode:** **Single-file persistent store** (`data/synthetic/portlens.rl` committed in the repo as a pre-built Relate store with 1,591 nodes and 2,576 relationships; at runtime the server persists to `storage/portlens.rl` plus per-technician single-file stores `storage/layers/<username>.rl`).
- **Why single-file mode:** An embedded single file requires zero external database server to deploy or maintain on an edge PC inside a closed port network, runs Cypher graph traversals and vector similarity search in-process with zero network hops, and can be backed up, compacted, or synced to technician devices cleanly.
- **What the graph models:**
  - **Equipment & Manual Knowledge:** `Equipment` -[:INSTANCE_OF]-> `EquipmentModel` -[:HAS_FAULT]-> `FaultCode` -[:POSSIBLE_CAUSE]-> `Cause` -[:AFFECTS]-> `Component`, `Cause` -[:SHOWS]-> `Sign` -[:ON_KEY]-> `ObservationKey`, `Cause` -[:NEEDS_NORMAL]-> `ObservationKey`, `Cause` -[:CAN_LEAD_TO]-> `Cause`, `EvidenceType` -[:PROVIDES]-> `ObservationKey`, `Cause` -[:HAS_PROCEDURE]-> `Procedure` -[:SUPPORTED_BY]-> `SourceSection` -[:PART_OF]-> `ManualVersion`.
  - **In-Database Vector Search:** `Cause`, `Sign`, and `Symptom` nodes store 384-dim local embeddings (`fastembed`) indexed with Relate vector indexes (`cause_text`, `sign_text`, `symptom_text`) combined with BM25 rank fusion.
  - **Runtime & Verified Experience Lineage:** `Incident` -> `Observation` (`before`/`after`), `Evidence`, `Hypothesis`, `Recommendation`, `ExecutedAction` -> `Outcome`, `Report` (SHA-256 tamper-checked), `Experience` -[:DERIVED_FROM]-> `Incident` (with `VERIFIED_BY`, `CONFLICTS_WITH`, `RECURRENCE_OF`), `Conversation`, `Wording` -[:MEANS]-> `Component|Sign`, and a global append-only `AuditEvent` hash chain.
  - **Per-Technician Word Layer & Sync:** Each technician has their own `.rl` file (`OwnWord` nodes) merged word-by-word with the server (`/api/sync`) using validated last-write-wins + removal tombstones; managers see aggregated usage across technicians and promote common terms into the site graph.

### The actual graph in the committed store

Drawn from `data/synthetic/portlens.rl` with plain Cypher (`python scripts/draw_graph.py`); the queries are printed under each image.

![Every node and relationship in the committed Relate store](docs/relate-graph-full.png)

![One crane model in the actual Relate store: fault codes, causes, and the signs, parts, readings and repair steps each cause links to](docs/relate-graph-PL-CR01.png)

---

## Setup and Run

### Requirements
- Python `>= 3.11` (`relate-db==1.5.0`, `fastapi`, `uvicorn`, `langgraph`, `langchain-openai`, `fastembed`)
- The first run downloads a small local embedding model (`fastembed`, 384-dim); after that everything runs offline.

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -e ".[dev]"
```

### Option 1: Explore Without an LLM API Key (Graph-Only Mode)

PortLens works out of the box with **no external model or API key** — judges can verify live real-time Relate graph mapping, per-technician `.rl` layers, two-person verified knowledge promotion, and the reuse-safety benchmark in seconds:

```bash
# 1. One-command Relate walkthrough (live manager graph mapping + per-user .rl layer + audit chain)
python scripts/judge_demo.py

# 2. Verify Relate smoke test & 10-case reuse-safety benchmark
python scripts/smoke_relate.py
python benchmarks/run_eval.py

# 3. Run the automated test suite
pytest -q

# 4. Create one technician account and one records manager account
python scripts/create_user.py tech1 technician
python scripts/create_user.py mgr1 manager

# 5. Start the local server (single worker — Relate allows one writer process)
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in two browser windows (normal + incognito):

- **Scenario A — Real-Time Relate Graph Mapping (Live Manager Intervention):**
  1. Sign in as `tech1` -> pick `QC-01` -> send `"lift won't leave the bottom"` -> "lift" could be the hoist, the boom or the elevator; the assistant asks which one, or starts on the part it reads as most likely.
  2. Sign in as `mgr1` -> open the **Live** tab -> see `tech1`'s active conversation & graph path -> click **Stop the assistant to step in**.
  3. Enter word `"lift"`, choose `Parts -> Elevator`, select **For everyone** (site Relate graph) or **For tech1 only** (`tech1.rl`), click **Save what the word means**, then **Let it go on with my changes**.
  4. Watch `tech1`'s open screen update automatically via SSE to an **Elevator** question, with `'lift' means Elevator` highlighted in **Where the diagnosis stands -> The path it followed in the knowledge graph**.
- **Scenario B — Verified Repair -> Two-Person Knowledge Promotion:**
  1. As `tech1`, start a new conversation on `CR-01` -> describe `"cabinet is hot"` -> answer `stopped` for the cooling fan -> follow the manual repair steps -> record after-repair reading (`running`) -> issue the tamper-checked report (`PL-2026-00001`).
  2. As `mgr1`, open **Repairs to check** -> open the incident -> click **Save for reuse** -> inspect **Work records** and the intact SHA-256 audit timeline.

### Option 2: Run With Any OpenAI-Compatible Model Server

Point PortLens at any OpenAI-compatible `/v1` endpoint (PortLens was built against self-hosted **Qwen3-VL 8B** on vLLM; for reproducibility the demo uses the **Meta Model API**; any other OpenAI-compatible API works via the same env vars):

```bash
# Create .env (never commit real keys) or export in your shell:
PORTLENS_VLM_URL=https://your-openai-compatible-host
PORTLENS_VLM_KEY=your-api-key
PORTLENS_VLM_MODEL=your-model-name
# A hosted API is slower than a local server: turns took 28-44 s on the Meta Model API
# (one 5-turn run, 2026-12-11; each call to a reasoning model thinks for several seconds).
# The default limit is 45 s per turn; past it the technician gets the graph's next question without the model.
PORTLENS_AGENT_DEADLINE_SECONDS=240
PORTLENS_VLM_TIMEOUT=30   # one model call; a stalled call is cut and sent again instead of waiting
PORTLENS_TRACE_FILE=calls.jsonl   # optional: one line per model call (seconds, tokens, tool chosen), kept on this machine
```

Then start the server with the same `uvicorn` command above.

### Running at a site (production mode)

```bash
PORTLENS_PRODUCTION=1        # refuses to start over plain http, with a model or Langfuse host off the site network,
PORTLENS_HTTPS=1             #   and never merges the synthetic manuals
PORTLENS_SEED=path/to/the-site-manuals.json   # the site's own approved manuals
PORTLENS_TURNS_AT_ONCE=4     # turns running at once (every model call of a turn is inside one); more wait,
PORTLENS_QUEUE_SECONDS=20    #   then are told the assistant is busy
PORTLENS_BACKUP_HOURS=6      # versioned backups of the graph, every technician's word file and the photos
PORTLENS_BACKUP_KEEP=14
```

`/api/alive` answers without touching the store or the model; `/api/health` is ready only when the records are intact, storage is not full and the model server answers. Turn an account off with `python scripts/create_user.py <name> disable` (server stopped; the restart ends its sessions). Measure a model before it goes live with `python scripts/eval_agent.py --model PL-STS40 --script data/synthetic/eval/technician-PL-STS40.json --min-accuracy 0.9 --max-wrong-confident 0.01 --max-p95-turn-seconds 30 --json results.json`, which exits non-zero when a threshold is missed.

---

## Where the Data Lives

| Path | Purpose |
|---|---|
| `data/synthetic/seed.json` | Synthetic crane models, fault codes, causes, shared/own signs, readings, and approved repair procedures (merged idempotently on startup) |
| `data/synthetic/portlens.rl` | Pre-built single-file Relate store committed in the repo (1,591 nodes, 2,576 relationships, 384-dim vector indexes — inspect directly, or copy it to `storage/portlens.rl` before starting the server, which writes to its store) |
| `storage/portlens.rl` | Runtime single-file Relate store for the live site graph, incidents, verified experiences, and audit hash chain (git-ignored) |
| `storage/layers/<user>.rl` | Per-technician single-file Relate store for personal site-word mappings (runtime, git-ignored) |
| `storage/reports/<year>/PL-*.html` | Immutable issued HTML fault/repair reports with SHA-256 integrity checks |
| `storage/evidence/` | Content-addressed uploaded inspection photos |
| `benchmarks/scenarios.json` | 10-case reuse-safety trap benchmark (naive memory vs. PortLens) |

---

## Architecture & Flow

![PortLens Connected Context: Manual ↔ AI Agent ↔ Technician ↔ Manager](docs/connected-context.png)

![PortLens Architecture](docs/architecture.png)

```mermaid
flowchart LR
    T[Technician Chat UI] -->|POST /api/triage| API[FastAPI App]
    M[Manager Live UI] -->|SSE + stop/word/look/go| API
    API --> AG[4-Tool Agent + Fail-Closed Graph Gates]
    AG <-->|Cypher + Vector Search| RL[(Relate Site Graph .rl)]
    AG <-->|Personal Wordings| LY[(Technician Layer .rl)]
    AG <-->|OpenAI-compatible /v1| LLM[On-Site Open Model]
    API -->|Two-Person Gate + Audit Chain| EXP[Verified Experience Loop]
    EXP --> RL
```

---

## Measured Results

### Reuse-Safety Benchmark (`benchmarks/run_eval.py`, 10 synthetic trap scenarios)

| Method | Correct Reuse | Harmful Reuse | Abstained Safely |
|---|---:|---:|---:|
| Naive memory (most recent repair for same fault code) | 3 | 7 | 0 |
| **PortLens** (verified + matching model/conditions + active) | **7** | **0** | **3** |

See [benchmarks/results.md](benchmarks/results.md) for the per-scenario breakdown (cross-model traps, condition mismatches, unverified/failed records, recurring fixes, and withdrawn knowledge).

### Live Run on the Meta Model API (one scripted conversation, not a benchmark)

`QC-01`, no fault code, the technician says only `"lift won't leave the bottom"` (true cause: elevator safety gear tripped):

| Turn | Seconds | What happened |
|---:|---:|---|
| 1 | 44 | The graph showed "lift" fits several parts; the model asked: hoist, elevator, boom or cabin lift? |
| 2 | 44 | "Personnel elevator" -> the model recorded the part; only elevator causes stay open; asked for the landing doors |
| 3 | 32 | Doors closed and locked -> asked for the trailing cable |
| 4 | 28 | Cable free -> asked for the safety gear |
| 5 | 28 | Safety gear tripped -> **Elevator safety gear tripped**, confirmed by a reading (correct) |

---

## Limits & Next Steps

- **Single-writer store:** `uvicorn` runs with 1 worker process because embedded Relate allows one writer process per `.rl` file.
- **Synthetic data:** All manuals, equipment models, and calibration benchmarks are synthetic; real terminal deployments require importing the OEM's approved manuals and tuning site thresholds.
- **Before a site goes live (not done here):** run the evaluator against the site's own on-site model with independently labelled cases, load-test the server at the expected number of technicians, set the queue and slot limits from that test, and restore a backup once on a spare machine. The limits above are starting values, not measured ones.
- **Planned next:** Offline voice input on the edge server (Whisper), site-level photo enable/disable policy, and DOCX/PDF report exports alongside tamper-checked HTML.

---

## Deployment & Target Customers

- **First customers:** Port equipment OEMs and maintenance contractors supporting cranes inside closed terminal networks.
- **Next:** Terminal operators standardizing troubleshooting records and shift handovers across mixed fleets.
- **Deployment model:** On-premise edge PC inside the site wireless network — zero cloud dependency, zero data leaving the terminal.

---

## Disclosures

- **Relate capabilities used:** Embedded single-file persistence, Cypher pattern traversal, uniqueness constraints, in-database vector indexes (`db.index.vector.queryNodes`), atomic multi-statement transactions, and JSONL snapshot/compaction.
- **Third-party libraries & datasets:** See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- **Prior work:** None. The project was started during the Contest Period; open-source libraries are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- **AI-assisted development:** Parts of the codebase, synthetic manuals, and tests were developed with AI coding assistants (Claude Code, Codex, and Antigravity).
