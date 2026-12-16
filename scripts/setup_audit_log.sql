-- ====================================================================
-- FDE ENTERPRISE AGENT AUDIT LOG (Phase 4)
-- Idempotent: safe to re-run. Must be run as a sysadmin (sa).
-- Run scripts/setup_security_and_view.sql first (creates FDE_VIEWS + USR_FDE_RO).
-- ====================================================================

USE master;
GO

IF SCHEMA_ID('FDE_VIEWS') IS NULL
    THROW 50000, 'FDE_VIEWS schema missing. Run scripts/setup_security_and_view.sql first.', 1;
GO

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'USR_FDE_RO')
    THROW 50000, 'USR_FDE_RO missing. Run scripts/setup_security_and_view.sql first.', 1;
GO

IF OBJECT_ID('FDE_VIEWS.AgentAuditLog', 'U') IS NULL
BEGIN
    CREATE TABLE FDE_VIEWS.AgentAuditLog (
        LogID INT IDENTITY(1,1) PRIMARY KEY,
        Timestamp DATETIME DEFAULT GETDATE(),
        SessionID VARCHAR(50),
        NodeExecuted VARCHAR(50),
        ToolName VARCHAR(100),
        Content NVARCHAR(MAX)
    );
END
GO

-- Agent may only append to the audit log, never read/update/delete it.
GRANT INSERT ON FDE_VIEWS.AgentAuditLog TO USR_FDE_RO;
GO
