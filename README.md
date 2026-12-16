# cold-chain_logistics_AI

AI dispatch assistant over a messy legacy cold-chain telemetry warehouse.
32,065 hourly records of IoT temperature, GPS, port congestion, and risk
classification, served to an LLM agent through a hardened read-only view.

## Phases

| Phase | Scope | State |
|---|---|---|
| 0 | Legacy MSSQL warehouse + ETL | done — `master.dbo.TBL_SC_FLEET_HIST_RAW` (32,065 rows) |
| 1 | SOP ingestion into Pinecone | done — 4 chunks in `fde-sop-index-local` |
| 2 | Data security: `FDE_VIEWS` + `USR_FDE_RO` | done — `scripts/setup_security_and_view.sql` |
| 3 | Agent tools + orchestrator | done — `src/agent_tools.py`, `src/orchestrator.py` |
| 4 | Agent audit log | done — `scripts/setup_audit_log.sql`, `FDE_VIEWS.AgentAuditLog` |
| 5 | Streamlit dispatch console | built — `src/ui.py` (`streamlit run src\ui.py`) |
| 6 | EC2 deployment | not started |

## Layout

```
data/source/data.txt     Kaggle dataset link
data/raw/                raw CSV (committed, 15 MB)
data/policy/             SOP markdown ingested into Pinecone
docs/instructions.md     full runbook, phase by phase
scripts/                 ETL, SOP ingestion, and security scripts
src/agent_tools.py       SQL view / weather / Pinecone tools
src/orchestrator.py      LangGraph ReAct agent
src/ui.py                Streamlit dispatch + audit console
src/prompts/             system prompt
requirements.txt         pinned environment (Python 3.12)
```

## Quick start

```powershell
conda create -n coldchain python=3.12 -y
conda activate coldchain
pip install -r requirements.txt
winget install Microsoft.msodbcsql.18   # ODBC Driver 18 for SQL Server
Copy-Item .env.example .env             # fill in DB + Pinecone (+ Ollama Cloud) keys
python scripts\ingest_legacy_data.py    # Phase 0
# run scripts\setup_security_and_view.sql as sa (Phase 2)
python scripts\ingest_sop_pinecone.py   # Phase 1
# run scripts\setup_audit_log.sql as sa (Phase 4)
python src\agent_tools.py               # Phase 3 tool smoke test
python src\orchestrator.py              # Phase 3 dispatcher CLI
streamlit run src\ui.py                 # Phase 5 web console
```

The Phase 3 orchestrator (and the Streamlit UI) uses local Ollama
(`OLLAMA_LOCAL_MODEL`, default `qwen3.5:latest`) when `OLLAMA_API_KEY` is empty,
and Ollama Cloud (`OLLAMA_BASE_URL` + `OLLAMA_MODEL`) when the key is set.

Full details, including the Docker command, VS Code SQL connection profile, and
EC2 setup: [docs/instructions.md](docs/instructions.md).

## Environment variables

| Variable | Purpose |
|---|---|
| `SQL_SERVER_HOST` / `SQL_SERVER_PORT` | MSSQL endpoint (default `localhost:1433`) |
| `SQL_ADMIN_USER` / `SQL_ADMIN_PASSWORD` | SA credentials |
| `SQL_AGENT_USER` / `SQL_AGENT_PASSWORD` | Read-only agent login (`USR_FDE_RO`) |
| `OLLAMA_BASE_URL` | `https://ollama.com` for cloud, `http://localhost:11434` for local |
| `OLLAMA_API_KEY` | Ollama Cloud bearer token; leave empty to use local Ollama |
| `OLLAMA_MODEL` | cloud model name, e.g. `gemma4:31b` |
| `OLLAMA_LOCAL_MODEL` | local model name, e.g. `qwen3.5:latest` |
| `Agent_llm` | `OLLAMA` (default), `OPENAI`, or `DEEPSEEK` |
| `Embeddings_model` | `LOCAL` (default, `BAAI/bge-m3`, 1024 dim) or `OPENAI` |
| `Local_Embedding_Model` | HuggingFace embedding model (default `BAAI/bge-m3`) |
| `PINECONE_API_KEY` | Pinecone API key (index names are derived from `Embeddings_model`) |

`.env` is gitignored; `.env.example` is the template.

## Notes

- The legacy column names (`IOT_TEMP_VAL_C`, `RISK_CLS_TXT`, ...) are intentional.
  The full mapping table is in `docs/instructions.md`.
- `risk_classification` is imbalanced: High 23,944 / Moderate 5,011 / Low 3,110.
- The ETL requires ODBC Driver 18 — the legacy Windows `SQL Server` driver cannot
  bind the `NVARCHAR(max)` parameters SQLAlchemy 2.0 emits.
