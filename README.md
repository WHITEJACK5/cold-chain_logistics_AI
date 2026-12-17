# ❄️ Cold-Chain Logistics AI

**FDE Command Center** — an AI dispatch console for cold-chain fleet operations. Ask a natural-language question about shipment temperatures, live corridor weather, and cold-chain compliance rules; the agent investigates with governed tools, returns a structured incident report with SOP citations, shows every tool call it made, and records the run in an append-only audit log.

Built as an end-to-end Forward Deployed Engineer (FDE) project on top of a deliberately messy legacy SQL Server warehouse.

- **Grounded answers** — SQL telemetry, live weather, and retrieved SOP clauses instead of free-form guesses.
- **Inspectable execution** — every tool input and raw output is visible next to the answer.
- **Least-privilege data access** — the agent reads one clean view and can only append to the audit log.
- **Local-first models** — runs with free local Ollama + local embeddings by default; switch to Ollama Cloud, OpenAI, or DeepSeek via `.env`.

## 🎥 Demo

[![Watch the Cold-Chain Logistics AI demo](docs/assets/demo-poster.jpg)](docs/assets/demo.mp4)

**▶ [Watch the demo video](docs/assets/demo.mp4)** — 16.7 seconds, 1440×980, captions only, no audio.

The demo replays a real local-model run (`qwen3.5:latest`, 15m 56s) through the live Streamlit console: the grounded dispatch report, its execution trace, admin verification, and the populated audit log.

## 🏗️ Architecture

![Cold-Chain Logistics AI architecture](docs/assets/architecture.png)

The system is organised in four layers:

1. **Warehouse & policy** — the legacy MSSQL table `dbo.TBL_SC_FLEET_HIST_RAW` (32,065 rows) and the cold-chain SOP in `data/policy/`, chunked and embedded into Pinecone.
2. **Security & semantic layer** — `FDE_VIEWS.VW_ACTIVE_FLEET` exposes nine clean, business-readable columns; `USR_FDE_RO` can read that view and append to `FDE_VIEWS.AgentAuditLog`, nothing more.
3. **Agent runtime** — a LangGraph ReAct loop (`src/orchestrator.py`) calls three guarded tools (`src/agent_tools.py`): SQL telemetry, Open-Meteo corridor weather, and Pinecone SOP retrieval.
4. **FDE Command Center** — a Streamlit UI (`src/ui.py`) with a dispatch console, live execution trace, and admin-verified audit viewer.

**Request path:** dispatcher question → LangGraph `reasoner` selects tools → `ToolNode` executes them → reasoner synthesises a structured report → UI renders the report and trace and writes each step to the audit table.

## 🖥️ Console walkthrough

### Dispatch console

![Dispatch console empty state](docs/assets/dispatch-console.png)

The console opens on a clean empty state with a session-scoped thread, example prompts, and the three data sources. The sidebar holds workspace navigation (Dispatch console / Audit log), the active session ID, the configured reasoner (`OLLAMA`), and a **Purge session** action that clears the chat and rotates the thread ID.

The interface uses a custom cold-store telemetry design: a deep cold-teal rail, frosted-mist background, Space Grotesk / IBM Plex Sans / IBM Plex Mono typography, a trace-waveform brand mark, and a numbered execution timeline.

### Grounded dispatch report

![Dispatch report with telemetry table and action plan](docs/assets/dispatch-report.png)

This is the answer from the real local-model run shown in the demo, for the question:

> Which active shipments near Los Angeles are running warmest? Check the live corridor weather at their GPS coordinates, and tell me what the SOP requires if fresh perishables breach 4 C.

The agent made **7 tool calls** (1 SQL query, 5 live weather lookups, 1 SOP retrieval) and returned:

- An executive summary flagging two critical breaches at **38.2°C** and **36.5°C**, attributed to refrigeration failure rather than external heat.
- A telemetry table for the five warmest High Risk shipments near Los Angeles, with current temperature, risk class, and corridor weather.
- A required action plan — contact drivers to restart auxiliary cooling, prepare diversion if ETA delay exceeds one hour — citing `Cold_Chain_Incident_SOP_v2.md`.

The response structure is enforced by `src/prompts/system_prompt.txt` (Executive Summary → Telemetry & Environment Analysis → Required Action Plan → SOP Compliance Citation).

### Inspectable execution trace

![Expanded execution trace](docs/assets/execution-trace.png)

Every answer carries a collapsible execution trace containing the **14 trace events** from the run (7 tool inputs and 7 tool outputs). Each step is numbered and shows the tool name, arguments, and raw returned content. While the agent is running, the same timeline streams live inside a status panel.

### Audit log with admin verification

![Audit log populated with 15 rows for the real-run session](docs/assets/audit-log.png)

The audit view requires SQL administrator credentials from `.env` (`SQL_ADMIN_USER` / `SQL_ADMIN_PASSWORD`) before it opens a separate admin connection and reads `FDE_VIEWS.AgentAuditLog`. The screenshot shows the **15 rows** captured for the demo session `a1c9e4d2`: 7 tool inputs, 7 tool outputs, and the final LLM synthesis. Each row's payload can be expanded in place, and the summary bar reports row count, session count, and latest entry time.

## How it works

### Phase status

| Phase | Scope | State |
|---|---|---|
| 0 | Legacy MSSQL warehouse + ETL | Done — `scripts/ingest_legacy_data.py` → `master.dbo.TBL_SC_FLEET_HIST_RAW` (32,065 rows) |
| 1 | SOP ingestion into Pinecone | Done — `scripts/ingest_sop_pinecone.py` → 4 chunks in `fde-sop-index-local` (1024-dim, cosine) |
| 2 | Semantic layer + data security | Done — `scripts/setup_security_and_view.sql` → `FDE_VIEWS.VW_ACTIVE_FLEET` + `USR_FDE_RO` |
| 3 | Agent tools + LangGraph orchestrator | Done — `src/agent_tools.py`, `src/orchestrator.py` |
| 4 | Agent audit trail | Done — `scripts/setup_audit_log.sql` → `FDE_VIEWS.AgentAuditLog` |
| 5 | Streamlit dispatch console | Done — `src/ui.py` |
| 6 | EC2 deployment | Not started — runbook prepared in `docs/instructions.md` |

### 1. Data foundation (Phase 0)

`data/raw/dynamic_supply_chain_logistics_dataset.csv` is the Kaggle logistics dataset (26 columns, committed so the project is reproducible). The ETL keeps nine columns, maps them to deliberately awkward legacy enterprise names, adds `SYS_INGEST_FLAG = 'Y'`, and replaces `dbo.TBL_SC_FLEET_HIST_RAW` in the `master` database.

| CSV column | Legacy column | Meaning |
|---|---|---|
| `timestamp` | `TS_UTC` | Hourly record timestamp |
| `vehicle_gps_latitude` | `V_LAT` | GPS latitude |
| `vehicle_gps_longitude` | `V_LON` | GPS longitude |
| `iot_temperature` | `IOT_TEMP_VAL_C` | Cargo IoT temperature (°C) |
| `cargo_condition_status` | `CGO_COND_CD` | Cargo condition code |
| `risk_classification` | `RISK_CLS_TXT` | High / Moderate / Low Risk |
| `delay_probability` | `DELAY_PROB_DEC` | Probability of delay (0–1) |
| `port_congestion_level` | `PRT_CNG_LVL` | Port congestion severity |
| `route_risk_level` | `RT_RSK_IDX` | Route risk index |

**Data profile:** 32,065 hourly records from **2021-01-01 to 2024-08-29**, no missing values in the loaded table, temperature range **−10.0°C to 40.0°C**, and an imbalanced risk split: **High Risk 23,944 / Moderate Risk 5,011 / Low Risk 3,110**. Column names stay legacy on purpose — the semantic view translates them for the agent.

### 2. SOP knowledge base (Phase 1)

`scripts/ingest_sop_pinecone.py` reads policy files from `data/policy/`, splits Markdown by heading with `MarkdownHeaderTextSplitter` and then into 600-character chunks (60 overlap), embeds them, and upserts them into Pinecone with deterministic IDs and source metadata (`source_file`, `file_format`).

- Index selection follows `Embeddings_model`: `LOCAL` → `fde-sop-index-local` (1024-dim) or `OPENAI` → `fde-sop-index-openai` (1536-dim).
- An MD5 hash cache (`data/cache/ingestion_hash_cache.json`, gitignored) makes reruns incremental: unchanged files are skipped, changed files are re-upserted, deleted files are purged.
- The current policy `data/policy/Cold_Chain_Incident_SOP_v2.md` (SOP v2.4) is indexed as **4 chunks**.

**SOP rules the agent can cite:**

- **Fresh perishables:** maintain **0.0–4.0°C**. Above **4.0°C** is a critical breach: contact the driver to restart auxiliary cooling; if ETA delay is **greater than 1 hour**, divert to the nearest emergency cold-storage facility.
- **Port congestion:** if Long Beach / LA port congestion exceeds **7.0**, suspend standard routing and divert to the **Inland Empire Overflow Depot (San Bernardino)**.
- **Risk escalation:** **High Risk** with delay probability **greater than 0.65** must be escalated to the **Tier 2 Logistics Manager**.

### 3. Agent tools (Phase 3)

All three tools are defined in `src/agent_tools.py` and bound to the reasoner LLM. Tool failures are caught and returned as descriptive text so the agent can explain the failure instead of crashing the run.

| Tool | Backing system | What it returns | Guardrail |
|---|---|---|---|
| `query_telemetry_db(sql_query)` | MSSQL `FDE_VIEWS.VW_ACTIVE_FLEET` as `USR_FDE_RO` | Columns header + up to 10 rows | Must start with `SELECT`; no semicolons / multiple statements; database permissions restrict access to the one view |
| `fetch_corridor_conditions(latitude, longitude)` | Open-Meteo current weather API (6 s timeout) | External temperature, wind speed, and a congestion index (`8.5/10` if wind > 10 km/h, else `2.5/10`) | Read-only HTTP; failure text returned to the agent |
| `search_compliance_sop(query)` | Pinecone `fde-sop-index-local` via `PineconeVectorStore` | Top-2 matching SOP chunks with source metadata | Local `BAAI/bge-m3` embeddings are cached in Streamlit's resource cache when running in the app |

### 4. LangGraph orchestrator & LLM routing (Phase 3)

`src/orchestrator.py` compiles a LangGraph `StateGraph` with two nodes:

- `reasoner` — invokes the tool-bound chat model with the full message state.
- `tools` — LangGraph `ToolNode` executing the requested tools.

`START → reasoner`, then `tools_condition` routes to `tools` when the model emits tool calls, and `tools → reasoner` loops until the model produces a final answer. A `MemorySaver` checkpointer keeps conversation state per `thread_id`; the Streamlit UI uses one thread per browser session and loads `src/prompts/system_prompt.txt` as the system message on the first turn.

**Reasoner selection (`Agent_llm`):**

| Setting | Model / endpoint | Notes |
|---|---|---|
| `OLLAMA` (default) with `OLLAMA_API_KEY` set | `OLLAMA_MODEL` (`gemma4:31b`) at `OLLAMA_BASE_URL` (`https://ollama.com`) | Ollama Cloud bearer auth |
| `OLLAMA` with empty `OLLAMA_API_KEY` | `OLLAMA_LOCAL_MODEL` (`qwen3.5:latest`) | Local Ollama fallback; `reasoning=False` because thinking mode is very slow on CPU |
| `OPENAI` | `gpt-4o` via `ChatOpenAI` | Requires `OPENAI_API_KEY` and `langchain-openai` (imported lazily) |
| `DEEPSEEK` | `deepseek-v4-flash` via `https://api.deepseek.com` | Requires `DEEPSEEK_API_KEY` and `langchain-openai` (imported lazily) |

**Embeddings selection (`Embeddings_model`):**

- `LOCAL` (default) — `BAAI/bge-m3` on CPU (`Local_Embedding_Model`), 1024 dimensions, index `fde-sop-index-local`.
- `OPENAI` — OpenAI embeddings, 1536 dimensions, index `fde-sop-index-openai`. The OpenAI import is lazy, so local mode never requires an OpenAI key.

`src/agent_tools.py` and `src/orchestrator.py` can also be run standalone: the former runs a three-tool smoke test, the latter starts a CLI dispatcher loop (`exit` / `quit` to stop).

### 5. Streamlit console (Phase 5)

`src/ui.py` is a single-file Streamlit app (`streamlit run src/ui.py`) with two workspace views:

- **Dispatch console** — renders chat history, an empty state, live agent status updates, streaming trace panels, and a final report. As each tool call, tool output, and final synthesis arrives, the UI appends it to `FDE_VIEWS.AgentAuditLog` using the read-only agent login.
- **Audit log** — checks the entered admin username/password against `.env`, then reads and displays the audit table with summary metrics and expandable payloads. Wrong credentials or database errors are shown as inline alerts.

## 🔐 Security model

Security is enforced in two places so a prompt-injected or mistaken agent still cannot reach raw data:

| Boundary | Control |
|---|---|
| Raw warehouse `dbo.TBL_SC_FLEET_HIST_RAW` | `DENY SELECT` for `USR_FDE_RO`; `DENY INSERT, UPDATE, DELETE, ALTER` on schema `dbo` |
| Agent semantic view | `GRANT SELECT` only on `FDE_VIEWS.VW_ACTIVE_FLEET`; `USR_FDE_RO` defaults to schema `FDE_VIEWS` |
| SQL tool guard | `SELECT`-only prefix check, single-statement check, and `fetchmany(10)` row cap in `query_telemetry_db` |
| Audit writes | `GRANT INSERT` only on `FDE_VIEWS.AgentAuditLog` for `USR_FDE_RO` |
| Audit reads | Admin credentials verified against `SQL_ADMIN_USER` / `SQL_ADMIN_PASSWORD`; reads use a separate admin connection |
| Secrets | `.env` is gitignored; only `.env.example` is committed |

Both SQL setup scripts (`scripts/setup_security_and_view.sql`, `scripts/setup_audit_log.sql`) are idempotent and must be run as a SQL administrator (`sa`).

## Quick start

### Prerequisites

- Python 3.12 and a virtual environment / conda environment
- **ODBC Driver 18 for SQL Server** (`winget install Microsoft.msodbcsql.18`) — SQLAlchemy 2.0's `NVARCHAR(max)` parameters cannot bind through the legacy Windows `SQL Server` driver
- SQL Server 2022 in Docker (or an existing reachable instance)
- Pinecone API key
- Local Ollama with `qwen3.5:latest` (`ollama pull qwen3.5:latest`), **or** an Ollama Cloud / OpenAI / DeepSeek key
- Internet access for Open-Meteo weather and the first Hugging Face download of `BAAI/bge-m3`

### 1. Setup

```powershell
conda create -n coldchain python=3.12 -y
conda activate coldchain
pip install -r requirements.txt
winget install Microsoft.msodbcsql.18

docker run -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=YourStrong!Passw0rd" -p 1433:1433 --name legacy-mssql -d mcr.microsoft.com/mssql/server:2022-latest

Copy-Item .env.example .env
# Edit .env with your SQL password, Pinecone key, and model settings.
# For local Ollama only: leave OLLAMA_API_KEY empty and run `ollama pull qwen3.5:latest`.
```

### 2. Build the data + policy layers

```powershell
python scripts\ingest_legacy_data.py      # Phase 0: load 32,065 rows into dbo.TBL_SC_FLEET_HIST_RAW
```

Run `scripts/setup_security_and_view.sql` as `sa` using your SQL client (for example the VS Code **SQL Server (mssql)** extension, or `sqlcmd -S localhost,1433 -U sa -P "<password>" -C -i scripts\setup_security_and_view.sql`):

```powershell
python scripts\ingest_sop_pinecone.py     # Phase 1: embed SOP into Pinecone (4 chunks)
```

Run `scripts/setup_audit_log.sql` as `sa` the same way, then verify the pieces:

```powershell
python src\agent_tools.py                 # Phase 3: three-tool smoke test
python src\orchestrator.py                # Phase 3: CLI dispatcher (optional)
streamlit run src\ui.py                   # Phase 5: open the FDE Command Center
```

`.env` is gitignored. If you change `SQL_AGENT_PASSWORD`, keep it in sync with the `USR_FDE_RO` login created by `scripts/setup_security_and_view.sql`.

### Try these prompts

- Which active shipments near Los Angeles are running warmest? Check the live corridor weather at their GPS coordinates, and tell me what the SOP requires if fresh perishables breach 4 C.
- Which High Risk LA-corridor shipments should be considered for port-congestion diversion under the SOP?
- Summarise the cold-chain temperature and escalation rules for a new dispatcher.

## Configuration

All runtime configuration lives in `.env` (template in `.env.example`). Variable names are case-sensitive as shown.

| Variable | Default / example | Purpose |
|---|---|---|
| `SQL_SERVER_HOST` | `localhost` | SQL Server host |
| `SQL_SERVER_PORT` | `1433` | SQL Server port |
| `SQL_ADMIN_USER` / `SQL_ADMIN_PASSWORD` | `sa` / strong password | SQL admin for ETL, setup scripts, and audit viewer verification |
| `SQL_AGENT_USER` / `SQL_AGENT_PASSWORD` | `USR_FDE_RO` / script-defined password | Read-only agent login used by tools and audit writes |
| `PINECONE_API_KEY` | — | Required by `src/agent_tools.py` and `scripts/ingest_sop_pinecone.py` |
| `OLLAMA_BASE_URL` | `https://ollama.com` | Ollama Cloud endpoint (or `http://localhost:11434` if preferred) |
| `OLLAMA_API_KEY` | empty | Set → Ollama Cloud; empty → local Ollama fallback |
| `OLLAMA_MODEL` | `gemma4:31b` | Cloud model name |
| `OLLAMA_LOCAL_MODEL` | `qwen3.5:latest` | Local fallback model name |
| `Agent_llm` | `OLLAMA` | Reasoner switch: `OLLAMA`, `OPENAI`, or `DEEPSEEK` |
| `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` | — | Only needed for the corresponding `Agent_llm` / `Embeddings_model` modes |
| `Embeddings_model` | `LOCAL` | `LOCAL` (`BAAI/bge-m3`, 1024-dim) or `OPENAI` (1536-dim) |
| `Local_Embedding_Model` | `BAAI/bge-m3` | Hugging Face embedding model for local mode |
| `LANGSMITH_API_KEY`, `LANGCHAIN_TRACING_V2`, `LANGCHAIN_PROJECT` | commented | Optional LangSmith tracing placeholders |

## Project layout

```text
cold-chain_logistics_AI/
├── data/
│   ├── raw/dynamic_supply_chain_logistics_dataset.csv   Raw Kaggle CSV (32,065 rows, 26 columns, committed)
│   ├── policy/Cold_Chain_Incident_SOP_v2.md             SOP v2.4 indexed into Pinecone
│   ├── source/data.txt                                  Dataset source link
│   └── cache/ingestion_hash_cache.json                  SOP hash cache (generated, gitignored)
├── scripts/
│   ├── ingest_legacy_data.py                            Phase 0 ETL → dbo.TBL_SC_FLEET_HIST_RAW
│   ├── ingest_sop_pinecone.py                           Phase 1 SOP chunking + Pinecone upsert
│   ├── setup_security_and_view.sql                      Phase 2 FDE_VIEWS.VW_ACTIVE_FLEET + USR_FDE_RO
│   └── setup_audit_log.sql                              Phase 4 FDE_VIEWS.AgentAuditLog + INSERT grant
├── src/
│   ├── agent_tools.py                                   SQL / weather / SOP tools + guardrails
│   ├── orchestrator.py                                  LangGraph ReAct agent + model routing + CLI
│   ├── prompts/system_prompt.txt                        Tool workflow and report format
│   └── ui.py                                            Streamlit FDE Command Center
├── docs/
│   ├── instructions.md                                  Phase-by-phase runbook + EC2 deployment notes
│   └── assets/                                          Architecture, screenshots, demo video + poster
├── Misc/Materials/                                      Business presentation + technical design document (PDF)
├── requirements.txt                                     Pinned Python 3.12 dependencies
├── .env.example                                         Environment template
└── README.md
```

## Design notes & limitations

- **Local inference is slow.** The real demo run with `qwen3.5:latest` on CPU took **15m 56s** (955.8 s) for 7 tool calls plus synthesis. The demo video replays that run through the console instead of re-running inference in real time; set `OLLAMA_API_KEY` or switch `Agent_llm` for faster responses.
- **"Active" is not time-filtered.** The warehouse is historical (2021–2024), so `VW_ACTIVE_FLEET` intentionally exposes the full monitored fleet. Filtering to the last 24 hours would leave 25 rows and none near Los Angeles, breaking the dispatch scenario.
- **Risk classes are imbalanced.** High Risk makes up roughly three quarters of the data (23,944 of 32,065 rows), so outputs should be read with class balance in mind; the SOP's High Risk + delay > 0.65 rule is the main escalation trigger.
- **Corridor congestion is a lightweight heuristic.** `fetch_corridor_conditions` derives its congestion index from Open-Meteo wind speed (`> 10 km/h` → `8.5/10`), not a live port feed. Weather calls have a 6 s timeout and return error text on failure.
- **OpenAI / DeepSeek modes need one extra package.** `langchain-openai` is not pinned in `requirements.txt` because those imports are lazy; install it separately if you enable those modes.
- **UI rendering note.** The custom brand mark and rich HTML fragments are rendered with `st.markdown(..., unsafe_allow_html=True)` because Streamlit 1.62's `st.html` strips `<svg>` and certain style blocks.

## Documentation

- [Phase-by-phase runbook & EC2 deployment notes](docs/instructions.md)
- [Business presentation (PDF)](<Misc/Materials/FDE-YT-Project-Business-Presentation.pdf>)
- [Technical Design Document (PDF)](<Misc/Materials/Technical Design Document (TDD)_ Cold-Chain Logistics AI-Assistant.pdf>)
- [Cold-Chain Incident SOP v2.4](data/policy/Cold_Chain_Incident_SOP_v2.md)
- [Dataset source](data/source/data.txt)

---

Built as an end-to-end FDE project: legacy warehouse → governed semantic layer → agent tools → orchestrated reasoning → inspectable, auditable dispatch console.
