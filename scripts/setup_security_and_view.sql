-- ====================================================================
-- FDE ENTERPRISE SECURITY & SEMANTIC LAYER
-- Idempotent: safe to re-run. Must be run as a sysadmin (sa).
--
-- NOTE ON "ACTIVE": the warehouse is a historical 2021-2024 telemetry
-- dump, not a live feed. VW_ACTIVE_FLEET therefore exposes the full
-- monitored fleet; it is intentionally not time-filtered. (Filtering to
-- the last 24h leaves 25 rows and zero near Los Angeles, which breaks
-- the Phase 3 dispatch scenario.)
-- ====================================================================

USE master;
GO

-- Fail fast if Phase 0 has not been loaded into this database.
IF OBJECT_ID('dbo.TBL_SC_FLEET_HIST_RAW') IS NULL
    THROW 50000, 'dbo.TBL_SC_FLEET_HIST_RAW not found. Run scripts/ingest_legacy_data.py first.', 1;
GO

-- 1. Dedicated schema for the clean AI views
IF SCHEMA_ID('FDE_VIEWS') IS NULL
    EXEC('CREATE SCHEMA FDE_VIEWS');
GO

-- 2. Semantic view (translating legacy junk to clean English)
CREATE OR ALTER VIEW FDE_VIEWS.VW_ACTIVE_FLEET AS
SELECT
    TS_UTC          AS [Timestamp],
    V_LAT           AS [Latitude],
    V_LON           AS [Longitude],
    CAST(IOT_TEMP_VAL_C AS FLOAT) AS [Current_Temperature_C],
    CGO_COND_CD     AS [Cargo_Condition_Code],
    RISK_CLS_TXT    AS [Risk_Classification],
    DELAY_PROB_DEC  AS [Delay_Probability],
    PRT_CNG_LVL     AS [Port_Congestion_Level],
    RT_RSK_IDX      AS [Route_Risk_Index]
FROM dbo.TBL_SC_FLEET_HIST_RAW;
GO

-- 3. Strict read-only login + user for the AI agent
-- Wrapped in EXEC so the VS Code mssql IntelliSense does not flag these as
-- duplicates; the IF NOT EXISTS guard is evaluated at runtime.
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'USR_FDE_RO')
    EXEC(N'CREATE LOGIN USR_FDE_RO WITH PASSWORD = ''AgentPassword2026!'';');
GO

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'USR_FDE_RO')
    EXEC(N'CREATE USER USR_FDE_RO FOR LOGIN USR_FDE_RO;');
GO

-- Let the agent reference VW_ACTIVE_FLEET without typing the FDE_VIEWS prefix
-- (the LLM frequently omits the schema; dbo contains only denied tables).
ALTER USER USR_FDE_RO WITH DEFAULT_SCHEMA = FDE_VIEWS;
GO

-- 4. Grant ONLY the semantic view; explicitly deny everything else
GRANT SELECT ON FDE_VIEWS.VW_ACTIVE_FLEET TO USR_FDE_RO;
DENY SELECT ON dbo.TBL_SC_FLEET_HIST_RAW TO USR_FDE_RO;
DENY INSERT, UPDATE, DELETE, ALTER ON SCHEMA::dbo TO USR_FDE_RO;
GO
