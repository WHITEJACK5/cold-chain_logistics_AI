# cold-chain_logistics_AI

AI dispatch assistant over a messy legacy cold-chain telemetry warehouse.
32,065 hourly records of IoT temperature, GPS, port congestion, and risk
classification, served to an LLM agent through a hardened read-only view.

## Phases

| Phase | Scope | State |
|---|---|---|
| 0 | Legacy MSSQL warehouse + ETL | done — `master.dbo.TBL_SC_FLEET_HIST_RAW` |
| 1 | SOP ingestion into Pinecone | not started — `scripts/ingest_sop_pinecone.py` |
| 2 | Data security: `FDE_VIEWS` + `USR_FDE_RO` | not started — `scripts/setup_security_and_view.sql` |
| 3 | Agent tools + orchestrator | not started — `src/agent_tools.py`, `src/orchestrator.py` |
| 4 | Agent audit log | not started — `FDE_VIEWS.AgentAuditLog` |
| 5 | Streamlit dispatch console | not started — `src/ui.py` |
| 6 | EC2 deployment | not started |

## Layout

```
data/source/data.txt     Kaggle dataset link
data/raw/                raw CSV (committed, 15 MB)
docs/instructions.md     full runbook, phase by phase
scripts/                 ETL scripts
requirements.txt         pinned environment (Python 3.12)
```

## Quick start (Phase 0)

```powershell
conda create -n coldchain python=3.12 -y
conda activate coldchain
pip install -r requirements.txt
winget install Microsoft.msodbcsql.18   # ODBC Driver 18 for SQL Server
Copy-Item .env.example .env             # fill in the SA password
python scripts/ingest_legacy_data.py
```

Then verify: `SELECT COUNT(*) FROM dbo.TBL_SC_FLEET_HIST_RAW` -> `32065`.

Full details, including the Docker command, VS Code SQL connection profile, and
EC2 setup: [docs/instructions.md](docs/instructions.md).

## Environment variables

| Variable | Purpose |
|---|---|
| `SQL_SERVER_HOST` / `SQL_SERVER_PORT` | MSSQL endpoint (default `localhost:1433`) |
| `SQL_ADMIN_USER` / `SQL_ADMIN_PASSWORD` | SA credentials |
| `OLLAMA_BASE_URL` | `https://ollama.com` for cloud, `http://localhost:11434` for local |
| `OLLAMA_API_KEY` | Ollama Cloud bearer token (not needed for local) |
| `OLLAMA_MODEL` | model name, e.g. `gemma4:31b` (cloud) or `llama3.1` (local) |
| `PINECONE_API_KEY` / `PINECONE_INDEX_NAME` | vector store |

`.env` is gitignored; `.env.example` is the template.

## Notes

- The legacy column names (`IOT_TEMP_VAL_C`, `RISK_CLS_TXT`, ...) are intentional.
  The full mapping table is in `docs/instructions.md`.
- `risk_classification` is imbalanced: High 23,944 / Moderate 5,011 / Low 3,110.
- The ETL requires ODBC Driver 18 — the legacy Windows `SQL Server` driver cannot
  bind the `NVARCHAR(max)` parameters SQLAlchemy 2.0 emits.
