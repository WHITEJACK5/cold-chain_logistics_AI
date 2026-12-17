import html
import json
import os
import sys
import urllib
import uuid
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from sqlalchemy import create_engine, text

# ==========================================
# 1. IMMEDIATE PATH & ENVIRONMENT RESOLUTION
# ==========================================
script_dir = Path(__file__).resolve().parent  # points to src/
project_root = script_dir.parent              # climbs to project root

if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

load_dotenv(project_root / ".env")

# Business output format / operational flow instructions (sent once per thread)
SYSTEM_PROMPT_PATH = project_root / "src" / "prompts" / "system_prompt.txt"
try:
    SYSTEM_INSTRUCTIONS = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
except FileNotFoundError:
    SYSTEM_INSTRUCTIONS = "You are a helpful AI assistant."

# Import the compiled graph and tools list dynamically
from src.orchestrator import fde_agent

# ==========================================
# 2. SQL CREDENTIALS MAPPING FROM .ENV
# ==========================================
db_host = os.getenv("SQL_SERVER_HOST", "localhost")
db_port = os.getenv("SQL_SERVER_PORT", "1433")
db_user = os.getenv("SQL_AGENT_USER", "USR_FDE_RO")
db_password = os.getenv("SQL_AGENT_PASSWORD")

# Engine for the Agent to write logs using its standard credentials
connection_string = (
    f"DRIVER={{ODBC Driver 18 for SQL Server}};"
    f"SERVER={db_host},{db_port};"
    f"DATABASE=master;"
    f"UID={db_user};"
    f"PWD={db_password};"
    f"Encrypt=no;"
    f"TrustServerCertificate=yes;"
)

log_params = urllib.parse.quote_plus(connection_string)

log_engine = create_engine(f"mssql+pyodbc:///?odbc_connect={log_params}")


def write_audit_log(session_id, node_name, tool_name, content):
    """Silently writes agent execution traces to the SQL audit table using agent permissions."""
    try:
        with log_engine.connect() as conn:
            conn.execute(text("""
                INSERT INTO FDE_VIEWS.AgentAuditLog (SessionID, NodeExecuted, ToolName, Content)
                VALUES (:session_id, :node_name, :tool_name, :content)
            """), {
                "session_id": session_id,
                "node_name": node_name,
                "tool_name": tool_name,
                "content": content
            })
            conn.commit()
    except Exception as e:
        print(f"Audit Log Failed (Silent): {e}")


# ==========================================
# 3. PAGE CONFIGURATION & VISUAL SYSTEM
# ==========================================
st.set_page_config(
    page_title="FDE Command Center",
    page_icon=":material/ac_unit:",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAV_DISPATCH = "Dispatch console"
NAV_AUDIT = "Audit log"

APP_CSS = """
/* Hallmark · theme: cold-store telemetry (custom) · genre: modern-minimal · mode: operate
   shape: fixed cold rail + single workbench · job: run incident queries and inspect the audit record
   nav: sidebar radio on deep cold ink · footer: none
   hero: none, app screen · signature: numbered execution trace timeline inside each agent answer
   material: real (session id, reasoner mode, audit rows) · absent: photos, logos, invented metrics
   pre-emit critique: P5 H5 E4 S5 R4 V5 · weakest E: Streamlit DOM coupling; verified in browser */
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&family=Space+Grotesk:wght@500;600&display=swap');

:root {
  color-scheme: light;
  --font-display: "Space Grotesk", "Segoe UI", sans-serif;
  --font-body: "IBM Plex Sans", "Segoe UI", sans-serif;
  --font-mono: "IBM Plex Mono", "Cascadia Code", Consolas, monospace;

  --fs-2xs: 0.75rem;
  --fs-xs: 0.8125rem;
  --fs-sm: 0.875rem;
  --fs-base: 0.9375rem;
  --fs-body: 1rem;
  --fs-title: 1.125rem;
  --fs-h2: 1.25rem;
  --fs-h1: 2.125rem;

  --ground: #e8f0ee;
  --surface: #f7fbfa;
  --surface-2: #edf4f2;
  --surface-3: #e0ebe8;
  --rail: #0b242a;
  --rail-2: #12323a;
  --rail-3: #183f48;
  --rail-line: #1f4650;

  --text: #10282c;
  --text-2: #3f585c;
  --text-3: #526d70;
  --rail-text: #e8f3f1;
  --rail-text-2: #a9c4c2;
  --rail-muted: #7f9fa1;
  --rail-accent: #6fe3cf;
  --on-accent: #f6fbfa;
  --on-rail-accent: #06231f;

  --teal-50: #e6f5f2;
  --teal-100: #d3eeea;
  --teal-200: #a9ddd6;
  --teal-500: #13948a;
  --teal-600: #0c726b;
  --teal-700: #0b5f5a;
  --teal-800: #084b47;

  --signal: #b74a1b;
  --signal-soft: #f8e3d8;
  --signal-ink: #7c2f0d;
  --danger: #a8322d;
  --danger-soft: #f8e0de;
  --success: #1c6b4e;
  --success-soft: #dff2e9;

  --line: #cfdedb;
  --line-strong: #a9c1bd;
  --field-border: #6b8789;
  --focus-light: #b84a17;
  --focus-dark: #ffb27a;

  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-7: 32px;
  --space-8: 40px;
  --space-9: 48px;
  --space-10: 64px;
  --space-dock: 136px;
  --space-side: 304px;

  --radius-xs: 6px;
  --radius-sm: 10px;
  --radius-md: 14px;
  --radius-lg: 18px;

  --shadow-soft: 0 1px 2px rgba(9, 35, 41, 0.06);
  --shadow-input: 0 1px 2px rgba(9, 35, 41, 0.05), 0 10px 18px -12px rgba(9, 35, 41, 0.22);
  --shadow-sidebar: 8px 0 28px -20px rgba(4, 20, 24, 0.65);
}

html, body {
  overflow-x: clip;
}
html {
  scrollbar-color: var(--line-strong) transparent;
}
body {
  background: var(--ground);
  color: var(--text);
  font-family: var(--font-body);
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
}
::selection {
  background: var(--teal-200);
  color: var(--text);
}
a {
  color: var(--teal-700);
  text-underline-offset: 3px;
}
:focus-visible {
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}

/* App shell */
[data-testid="stApp"] {
  background: var(--ground);
  color: var(--text);
  font-family: var(--font-body);
  caret-color: var(--teal-600);
  color-scheme: light;
  overflow-x: clip;
}
[data-testid="stAppViewContainer"],
[data-testid="stAppScrollToBottomContainer"],
[data-testid="stMain"] {
  background: var(--ground);
}
[data-testid="stAppScrollToBottomContainer"] {
  scrollbar-color: var(--line-strong) transparent;
}
[data-testid="stHeader"] {
  background: transparent;
  height: 48px;
}
[data-testid="stHeader"] [data-testid="stAppDeployButton"],
[data-testid="stHeader"] #MainMenu {
  display: none;
}
[data-testid="stToolbar"] {
  padding-right: var(--space-5);
}
[data-testid="stExpandSidebarButton"] button {
  color: var(--text);
}
[data-testid="stExpandSidebarButton"] button:hover {
  background: var(--surface-2);
}
[data-testid="stMainBlockContainer"] {
  max-width: 1020px;
  margin: 0 auto;
  padding: var(--space-8) var(--space-7) var(--space-9);
}
body:has([data-testid="stChatInput"]) [data-testid="stMainBlockContainer"] {
  padding-bottom: var(--space-dock);
}

/* Sidebar rail */
section[data-testid="stSidebar"] {
  width: var(--space-side) !important;
  min-width: var(--space-side) !important;
  max-width: var(--space-side) !important;
  background: var(--rail) !important;
  border-right: 1px solid var(--rail-line);
  box-shadow: var(--shadow-sidebar);
  caret-color: var(--rail-accent);
  scrollbar-color: var(--rail-3) transparent;
}
section[data-testid="stSidebar"] ::selection {
  background: var(--rail-accent);
  color: var(--on-rail-accent);
}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
  background: transparent;
}
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
  height: auto;
  padding: var(--space-3) var(--space-4) 0;
  justify-content: flex-end;
}
section[data-testid="stSidebar"] [data-testid="stLogoSpacer"] {
  display: none;
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button {
  width: 34px;
  height: 34px;
  border-radius: var(--radius-sm);
  color: var(--rail-text-2);
  background: transparent;
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button span {
  color: var(--rail-text-2) !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button:hover {
  background: var(--rail-2);
  color: var(--rail-text);
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button:hover span {
  color: var(--rail-text) !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button:focus-visible {
  outline: 2px solid var(--focus-dark);
  outline-offset: 2px;
}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
  padding: var(--space-2) var(--space-5) var(--space-6);
}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] {
  gap: var(--space-4);
}

.fc-brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-2) 0 var(--space-1);
}
.fc-brand-mark {
  width: 38px;
  height: 38px;
  flex: none;
  color: var(--rail-accent);
}
.fc-brand-name {
  font-family: var(--font-display);
  font-size: 1.0625rem;
  font-weight: 600;
  line-height: 1.2;
  letter-spacing: -0.01em;
  color: var(--rail-text);
}
.fc-brand-sub {
  margin-top: var(--space-1);
  font-size: var(--fs-xs);
  line-height: 1.3;
  color: var(--rail-text-2);
}
.fc-nav-label {
  margin: var(--space-4) 0 calc(-1 * var(--space-2));
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 1.4;
  color: var(--rail-muted);
}

section[data-testid="stSidebar"] [data-testid="stRadio"] {
  margin: 0;
}
section[data-testid="stSidebar"] [data-testid="stRadio"] > label[data-testid="stWidgetLabel"] {
  display: none;
}
section[data-testid="stSidebar"] [data-testid="stRadioGroup"] {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  width: 100%;
}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] {
  display: flex;
  align-items: center;
  width: 100%;
  margin: 0;
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--rail-text-2);
  cursor: pointer;
  transition: background-color 160ms ease, color 160ms ease;
}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] > div {
  width: 100%;
}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div {
  display: flex;
  align-items: center;
  width: 100%;
}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div > div:first-child {
  display: none;
}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] p {
  margin: 0;
  font-family: var(--font-body);
  font-size: var(--fs-sm);
  font-weight: 500;
  line-height: 1.35;
  color: inherit;
}
section[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover {
  background: var(--rail-2);
  color: var(--rail-text);
}
section[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {
  background: var(--rail-3);
  color: var(--rail-accent);
}
section[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:focus-visible) {
  outline: 2px solid var(--focus-dark);
  outline-offset: 2px;
}

.fc-session {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-3) var(--space-4);
  background: var(--rail-2);
  border: 1px solid var(--rail-line);
  border-radius: var(--radius-sm);
}
.fc-session-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-3);
}
.fc-session-label {
  font-size: var(--fs-xs);
  color: var(--rail-text-2);
}
.fc-session-value {
  font-family: var(--font-mono);
  font-size: var(--fs-xs);
  font-weight: 500;
  color: var(--rail-text);
}
.fc-session-value--accent {
  color: var(--rail-accent);
}
.fc-sidebar-note {
  margin: 0;
  font-size: var(--fs-xs);
  line-height: 1.5;
  color: var(--rail-muted);
  max-width: 34ch;
}

section[data-testid="stSidebar"] .stButton button {
  width: 100%;
  min-height: 44px;
  padding: 0 var(--space-4);
  background: transparent;
  color: var(--rail-text);
  border: 1px solid var(--rail-line);
  border-radius: var(--radius-sm);
  box-shadow: none;
  font-family: var(--font-body);
  font-size: var(--fs-sm);
  font-weight: 500;
  white-space: nowrap;
  transition: background-color 160ms ease, border-color 160ms ease, color 160ms ease;
}
section[data-testid="stSidebar"] .stButton button:hover {
  background: var(--rail-2);
  border-color: var(--rail-3);
  color: var(--rail-text);
}
section[data-testid="stSidebar"] .stButton button:active {
  background: var(--rail-3);
}
section[data-testid="stSidebar"] .stButton button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
section[data-testid="stSidebar"] .stButton button:focus-visible {
  outline: 2px solid var(--focus-dark);
  outline-offset: 2px;
}
section[data-testid="stSidebar"] .stButton button p {
  margin: 0;
  font: inherit;
  color: inherit;
  white-space: nowrap;
}

/* Page header */
.fc-page-head {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin-bottom: var(--space-7);
}
.fc-page-head h1 {
  margin: 0;
  font-family: var(--font-display);
  font-size: var(--fs-h1);
  font-weight: 600;
  line-height: 1.15;
  letter-spacing: -0.025em;
  color: var(--text);
  overflow-wrap: break-word;
  min-width: 0;
}
.fc-page-head p {
  margin: 0;
  max-width: 62ch;
  font-size: var(--fs-body);
  line-height: 1.55;
  color: var(--text-2);
}

/* Empty state */
.fc-start {
  display: grid;
  grid-template-columns: minmax(0, 1.12fr) minmax(0, 0.88fr);
  gap: var(--space-8);
  margin-bottom: var(--space-5);
  padding: var(--space-7);
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-soft);
}
.fc-start h2 {
  margin: 0 0 var(--space-2);
  font-family: var(--font-display);
  font-size: var(--fs-h2);
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.015em;
  color: var(--text);
  overflow-wrap: break-word;
  min-width: 0;
}
.fc-start-intro {
  margin: 0 0 var(--space-5);
  font-size: var(--fs-base);
  line-height: 1.55;
  color: var(--text-2);
}
.fc-prompts {
  list-style: none;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
}
.fc-prompts li {
  margin: 0;
  padding: var(--space-3) 0;
  border-bottom: 1px solid var(--line);
  font-size: var(--fs-body);
  line-height: 1.5;
  color: var(--text);
}
.fc-prompts li:last-child {
  border-bottom: 0;
  padding-bottom: 0;
}
.fc-start-aside {
  padding-left: var(--space-7);
  border-left: 1px solid var(--line);
}
.fc-source-list {
  display: grid;
  gap: var(--space-4);
  margin-top: var(--space-4);
}
.fc-source-name {
  display: block;
  margin-bottom: var(--space-1);
  font-size: var(--fs-sm);
  font-weight: 500;
  line-height: 1.4;
  color: var(--text);
}
.fc-source-detail {
  display: block;
  font-size: var(--fs-sm);
  line-height: 1.55;
  color: var(--text-2);
}
.fc-source-detail code,
.fc-panel-head code {
  padding: 0 var(--space-1);
  font-family: var(--font-mono);
  font-size: var(--fs-xs);
  color: var(--teal-700);
  background: var(--teal-50);
  border-radius: var(--radius-xs);
  overflow-wrap: break-word;
}

/* Conversation */
[class*="st-key-fc_turn_"] {
  gap: var(--space-3);
}
.fc-user-row {
  display: flex;
  justify-content: flex-end;
  width: 100%;
}
.fc-user-bubble {
  max-width: min(640px, 88%);
  padding: var(--space-3) var(--space-4);
  background: var(--rail);
  color: var(--rail-text);
  border-radius: var(--radius-md);
  border-bottom-right-radius: var(--radius-xs);
  box-shadow: var(--shadow-soft);
}
.fc-user-label {
  margin-bottom: var(--space-1);
  font-size: var(--fs-2xs);
  font-weight: 500;
  line-height: 1.3;
  color: var(--rail-text-2);
}
.fc-user-text {
  font-size: var(--fs-base);
  line-height: 1.55;
  color: var(--rail-text);
  white-space: pre-wrap;
  overflow-wrap: break-word;
}
.fc-agent-role {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin: 0;
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 1.4;
  color: var(--teal-700);
}
.fc-agent-role svg {
  width: 18px;
  height: 18px;
  flex: none;
}

[class*="st-key-fc_answer_"] {
  gap: 0;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] {
  overflow-x: auto;
  scrollbar-color: var(--line-strong) transparent;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] > :first-child {
  margin-top: 0;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] h1,
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] h2,
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] h3,
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] h4 {
  margin: var(--space-6) 0 var(--space-2);
  font-family: var(--font-display);
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.015em;
  color: var(--text);
  overflow-wrap: break-word;
  min-width: 0;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] h2 {
  font-size: var(--fs-h2);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] h3 {
  font-size: var(--fs-title);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] h4 {
  font-size: var(--fs-body);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] p {
  max-width: 72ch;
  margin: 0 0 var(--space-3);
  font-size: var(--fs-body);
  line-height: 1.62;
  color: var(--text);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] ul,
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] ol {
  display: grid;
  gap: var(--space-2);
  max-width: 72ch;
  margin: 0 0 var(--space-4);
  padding-left: var(--space-6);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] li {
  margin: 0;
  padding-left: var(--space-1);
  font-size: var(--fs-body);
  line-height: 1.6;
  color: var(--text);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] li p {
  margin: 0;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] strong {
  font-weight: 600;
  color: var(--text);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] code {
  padding: 0 var(--space-1);
  font-family: var(--font-mono);
  font-size: var(--fs-xs);
  color: var(--teal-700);
  background: var(--teal-50);
  border-radius: var(--radius-xs);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] pre,
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] [data-testid="stMarkdownPre"] {
  margin: 0 0 var(--space-4);
  padding: var(--space-4);
  background: var(--rail);
  color: var(--rail-text);
  border-radius: var(--radius-sm);
  overflow-x: auto;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] pre code,
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] [data-testid="stMarkdownPre"] code {
  padding: 0;
  color: inherit;
  background: transparent;
  font-size: var(--fs-xs);
  line-height: 1.6;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] table {
  width: 100%;
  margin: var(--space-4) 0;
  border-collapse: collapse;
  font-size: var(--fs-base);
  line-height: 1.5;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] th {
  padding: var(--space-2) var(--space-3);
  text-align: left;
  font-family: var(--font-body);
  font-size: var(--fs-xs);
  font-weight: 500;
  color: var(--text-2);
  background: var(--surface-2);
  border-bottom: 1px solid var(--line-strong);
  white-space: nowrap;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] td {
  padding: var(--space-3);
  vertical-align: top;
  color: var(--text);
  border-bottom: 1px solid var(--line);
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] tr:last-child td {
  border-bottom: 0;
}
[class*="st-key-fc_answer_"] [data-testid="stMarkdownContainer"] hr {
  margin: var(--space-5) 0;
  border: 0;
  border-top: 1px solid var(--line);
}

/* Execution trace */
.fc-trace {
  margin-top: var(--space-2);
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
}
.fc-trace summary {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
  list-style: none;
  cursor: pointer;
  border-radius: var(--radius-sm);
}
.fc-trace summary::-webkit-details-marker {
  display: none;
}
.fc-trace summary:hover {
  background: var(--surface-2);
}
.fc-trace summary:focus-visible {
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}
.fc-trace[open] summary {
  border-bottom: 1px solid var(--line);
  border-radius: var(--radius-sm) var(--radius-sm) 0 0;
}
.fc-trace-title {
  font-size: var(--fs-sm);
  font-weight: 500;
  line-height: 1.4;
  color: var(--text);
  white-space: nowrap;
}
.fc-trace-count {
  font-size: var(--fs-xs);
  line-height: 1.4;
  color: var(--text-3);
  white-space: nowrap;
}
.fc-trace-tools {
  margin-left: auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--font-mono);
  font-size: var(--fs-2xs);
  line-height: 1.4;
  color: var(--teal-700);
}
.fc-trace-chevron {
  width: 18px;
  height: 18px;
  flex: none;
  color: var(--text-2);
  transition: transform 160ms ease;
}
.fc-trace[open] .fc-trace-chevron {
  transform: rotate(180deg);
}
.fc-trace-body {
  padding: var(--space-4);
}
.fc-trace-live {
  margin-top: 0;
  background: transparent;
  border: 0;
  border-radius: 0;
}
.fc-trace-live .fc-trace-body {
  padding: 0;
}
.fc-trace-wait {
  margin: 0;
  font-size: var(--fs-sm);
  line-height: 1.5;
  color: var(--text-2);
}
.fc-trace-list {
  position: relative;
  display: grid;
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}
.fc-trace-list::before {
  content: "";
  position: absolute;
  top: var(--space-3);
  bottom: var(--space-3);
  left: 11px;
  width: 2px;
  background: var(--line-strong);
}
.fc-trace-step {
  position: relative;
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr);
  gap: var(--space-3);
  margin: 0;
  padding: 0;
}
.fc-trace-node {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  font-family: var(--font-mono);
  font-size: var(--fs-2xs);
  font-weight: 500;
  line-height: 1;
}
.fc-trace-node--call {
  background: var(--teal-50);
  color: var(--teal-700);
  border: 1px solid var(--teal-200);
}
.fc-trace-node--result {
  background: var(--rail);
  color: var(--rail-text);
  border: 1px solid var(--rail);
}
.fc-trace-step-body {
  min-width: 0;
}
.fc-trace-step-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin: 2px 0 var(--space-2);
}
.fc-trace-kind {
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 1.4;
  color: var(--text-2);
}
.fc-trace-tool {
  padding: 0;
  font-family: var(--font-mono);
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 1.4;
  color: var(--text);
  background: transparent;
  overflow-wrap: break-word;
}
/* Streamlit rewrites authored pre blocks into stMarkdownPre divs */
.fc-trace [data-testid="stMarkdownPre"] {
  max-height: 240px;
  overflow-y: auto;
  margin: 0;
  padding: var(--space-3);
  background: var(--surface-2);
  border: 0;
  border-radius: var(--radius-xs);
  font-family: var(--font-mono);
  font-size: var(--fs-xs);
  line-height: 1.55;
  color: var(--text);
  white-space: pre-wrap;
  overflow-wrap: break-word;
  scrollbar-color: var(--line-strong) transparent;
}

/* Live status container inside a running turn */
[class*="st-key-fc_turn_live"] [data-testid="stExpander"],
[class*="st-key-fc_turn_live"] [data-testid="stStatus"] {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-soft);
}
[class*="st-key-fc_turn_live"] [data-testid="stExpander"] details {
  background: transparent;
  border: 0;
  border-radius: var(--radius-sm);
}
[class*="st-key-fc_turn_live"] [data-testid="stExpander"] summary {
  min-height: 44px;
  padding: var(--space-2) var(--space-4);
  background: var(--surface-2);
  color: var(--text);
  border-radius: var(--radius-sm);
}
[class*="st-key-fc_turn_live"] [data-testid="stExpander"] details[open] > summary {
  border-bottom: 1px solid var(--line);
  border-radius: var(--radius-sm) var(--radius-sm) 0 0;
}
[class*="st-key-fc_turn_live"] [data-testid="stExpander"] summary:hover {
  background: var(--surface-3);
}
[class*="st-key-fc_turn_live"] [data-testid="stExpander"] summary p {
  margin: 0;
  font-family: var(--font-body);
  font-size: var(--fs-sm);
  font-weight: 500;
  line-height: 1.4;
  color: var(--text);
}
[class*="st-key-fc_turn_live"] [data-testid="stExpander"] [data-testid="stExpanderIconSpinner"] {
  border-color: rgba(63, 88, 92, 0.25);
  border-top-color: var(--teal-600);
}
[class*="st-key-fc_turn_live"] [data-testid="stExpander"] [data-testid="stExpanderDetails"] {
  padding: var(--space-4);
  background: var(--surface);
}

/* Composer */
[data-testid="stBottom"] {
  background: var(--ground);
}
[data-testid="stBottom"] > div {
  background: transparent;
}
[data-testid="stBottomBlockContainer"] {
  max-width: 1020px;
  margin: 0 auto;
  padding: var(--space-2) var(--space-7) var(--space-5);
}
[data-testid="stChatInput"] {
  background: transparent;
}
[data-testid="stChatInput"] > div {
  padding: var(--space-2) var(--space-2) var(--space-2) var(--space-5);
  background: var(--surface);
  border: 1px solid var(--field-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-input);
  transition: border-color 160ms ease;
}
[data-testid="stChatInput"] > div:focus-within {
  border-color: var(--teal-600);
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}
[data-testid="stChatInput"] textarea {
  font-family: var(--font-body);
  font-size: var(--fs-body);
  line-height: 1.5;
  color: var(--text);
  caret-color: var(--teal-600);
  background: transparent;
}
[data-testid="stChatInput"] textarea:focus-visible {
  outline: none;
}
[data-testid="stChatInput"] textarea::placeholder {
  color: var(--text-3);
  opacity: 1;
}
[data-testid="stChatInputSubmitButton"] {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--teal-700);
  color: var(--on-accent);
  transition: background-color 160ms ease;
}
[data-testid="stChatInputSubmitButton"]:hover:not(:disabled) {
  background: var(--teal-800);
}
[data-testid="stChatInputSubmitButton"]:active:not(:disabled) {
  background: var(--teal-800);
}
[data-testid="stChatInputSubmitButton"]:disabled {
  background: var(--surface-3);
  color: var(--text-3);
  opacity: 1;
  cursor: not-allowed;
}
[data-testid="stChatInputSubmitButton"]:focus-visible {
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}

/* Audit view */
[class*="st-key-fc_auth_panel"] {
  gap: var(--space-5);
  max-width: 760px;
  padding: var(--space-7);
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-soft);
}
.fc-panel-head h2 {
  margin: 0 0 var(--space-2);
  font-family: var(--font-display);
  font-size: var(--fs-h2);
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.015em;
  color: var(--text);
}
.fc-panel-head p {
  margin: 0;
  max-width: 58ch;
  font-size: var(--fs-base);
  line-height: 1.55;
  color: var(--text-2);
}
[class*="st-key-fc_auth_panel"] [data-testid="stForm"] {
  padding: 0;
  border: 0;
  gap: var(--space-4);
}
[class*="st-key-fc_auth_panel"] [data-testid="stTextInput"] label p {
  margin: 0;
  font-family: var(--font-body);
  font-size: var(--fs-sm);
  font-weight: 500;
  color: var(--text-2);
}
[data-testid="stTextInputRootElement"] {
  min-height: 44px;
  background: var(--surface);
  border: 1px solid var(--field-border);
  border-radius: var(--radius-sm);
  transition: border-color 160ms ease;
}
[data-testid="stTextInputRootElement"]:focus-within {
  border-color: var(--teal-600);
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}
[data-testid="stTextInputField"] {
  font-family: var(--font-body);
  font-size: var(--fs-base);
  color: var(--text);
  caret-color: var(--teal-600);
  background: transparent;
}
[data-testid="stTextInputField"]:focus-visible {
  outline: none;
}
[data-testid="stTextInputField"]::placeholder {
  color: var(--text-3);
  opacity: 1;
}
[data-testid="stTextInputRootElement"] button {
  color: var(--text-2);
}
[data-testid="stTextInputRootElement"] button:hover {
  color: var(--text);
  background: var(--surface-2);
}
[data-testid="stTextInputRootElement"] button:focus-visible {
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}
[data-testid="stFormSubmitButton"] button {
  width: 100%;
  min-height: 44px;
  padding: 0 var(--space-5);
  background: var(--teal-700);
  color: var(--on-accent);
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  box-shadow: none;
  font-family: var(--font-body);
  font-size: var(--fs-base);
  font-weight: 500;
  white-space: nowrap;
  transition: background-color 160ms ease;
}
[data-testid="stFormSubmitButton"] button:hover {
  background: var(--teal-800);
  color: var(--on-accent);
}
[data-testid="stFormSubmitButton"] button:active {
  background: var(--teal-800);
}
[data-testid="stFormSubmitButton"] button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
[data-testid="stFormSubmitButton"] button:focus-visible {
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}
[data-testid="stFormSubmitButton"] button p {
  margin: 0;
  font: inherit;
  color: inherit;
  white-space: nowrap;
}

.fc-audit-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-5);
  margin: var(--space-3) 0 var(--space-2);
  font-size: var(--fs-sm);
  line-height: 1.5;
  color: var(--text-2);
}
.fc-audit-summary span {
  display: inline-flex;
  align-items: baseline;
  gap: var(--space-1);
}
.fc-audit-summary span + span {
  padding-left: var(--space-5);
  border-left: 1px solid var(--line);
}
.fc-audit-summary strong {
  font-family: var(--font-mono);
  font-size: var(--fs-sm);
  font-weight: 500;
  color: var(--text);
}
[class*="st-key-fc_audit_table"] {
  gap: var(--space-2);
  padding: var(--space-3);
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-soft);
}
.fc-table-scroll {
  max-height: 560px;
  overflow: auto;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  scrollbar-color: var(--line-strong) transparent;
}
.fc-table-scroll:focus-visible {
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}
.fc-audit-table {
  width: 100%;
  min-width: 860px;
  border-collapse: separate;
  border-spacing: 0;
  table-layout: fixed;
  font-family: var(--font-body);
  font-size: var(--fs-sm);
  line-height: 1.45;
}
.fc-w-id { width: 64px; }
.fc-w-time { width: 156px; }
.fc-w-session { width: 100px; }
.fc-w-node { width: 136px; }
.fc-w-tool { width: 184px; }
.fc-w-payload { width: auto; }
.fc-audit-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: var(--space-3);
  text-align: left;
  font-family: var(--font-body);
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 1.4;
  color: var(--text-2);
  background: var(--surface-2);
  border-bottom: 1px solid var(--line-strong);
  white-space: nowrap;
}
.fc-audit-table td {
  padding: var(--space-3);
  vertical-align: top;
  color: var(--text);
  background: transparent;
  border-bottom: 1px solid var(--line);
}
.fc-audit-table tbody tr:last-child td {
  border-bottom: 0;
}
.fc-audit-table tbody tr:hover td {
  background: var(--surface-2);
}
.fc-col-id,
.fc-col-time,
.fc-col-session,
.fc-col-node {
  font-family: var(--font-mono);
  font-size: var(--fs-xs);
  line-height: 1.55;
  color: var(--text-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.fc-col-tool {
  font-family: var(--font-mono);
  font-size: var(--fs-xs);
  line-height: 1.55;
  color: var(--teal-700);
  overflow-wrap: anywhere;
}
.fc-col-payload {
  min-width: 0;
}
.fc-cell-muted {
  font-size: var(--fs-xs);
  color: var(--text-3);
}
.fc-payload summary {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  list-style: none;
  cursor: pointer;
  font-size: var(--fs-xs);
  line-height: 1.55;
  color: var(--text);
  border-radius: 3px;
}
.fc-payload summary::-webkit-details-marker {
  display: none;
}
.fc-payload summary:hover {
  color: var(--teal-700);
}
.fc-payload summary:focus-visible {
  outline: 2px solid var(--focus-light);
  outline-offset: 2px;
}
.fc-payload[open] summary {
  color: var(--teal-700);
}
.fc-payload-full {
  max-height: 260px;
  overflow: auto;
  margin-top: var(--space-2);
  padding: var(--space-3);
  background: var(--surface-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-xs);
  font-family: var(--font-mono);
  font-size: var(--fs-xs);
  line-height: 1.55;
  color: var(--text);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  scrollbar-color: var(--line-strong) transparent;
}

/* Notices */
.fc-alert {
  display: flex;
  align-items: flex-start;
  gap: var(--space-3);
  max-width: 760px;
  margin: var(--space-3) 0;
  padding: var(--space-3) var(--space-4);
  border: 1px solid;
  border-radius: var(--radius-sm);
  font-size: var(--fs-base);
  line-height: 1.5;
}
.fc-alert p {
  margin: 0;
  font: inherit;
  color: inherit;
  overflow-wrap: break-word;
}
.fc-alert-icon {
  flex: none;
  width: 20px;
  height: 20px;
  margin-top: 1px;
}
.fc-alert-icon svg {
  display: block;
  width: 100%;
  height: 100%;
}
.fc-alert--error {
  background: var(--danger-soft);
  border-color: var(--danger);
  color: var(--danger);
}
.fc-alert--success {
  background: var(--success-soft);
  border-color: var(--success);
  color: var(--success);
}
.fc-alert--info {
  background: var(--teal-50);
  border-color: var(--teal-200);
  color: var(--teal-700);
}

/* Responsive */
@media (max-width: 1024px) {
  [data-testid="stMainBlockContainer"] {
    padding-left: var(--space-6);
    padding-right: var(--space-6);
  }
  [data-testid="stBottomBlockContainer"] {
    padding-left: var(--space-6);
    padding-right: var(--space-6);
  }
  .fc-start {
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-6);
  }
  .fc-start-aside {
    padding-top: var(--space-6);
    padding-left: 0;
    border-top: 1px solid var(--line);
    border-left: 0;
  }
}
@media (max-width: 768px) {
  section[data-testid="stSidebar"] {
    width: min(304px, 88vw) !important;
    min-width: 0 !important;
    max-width: 88vw !important;
  }
  [data-testid="stMainBlockContainer"] {
    padding-top: var(--space-6);
  }
  .fc-page-head h1 {
    font-size: 1.75rem;
  }
  .fc-start {
    padding: var(--space-6);
  }
  .fc-user-bubble {
    max-width: 94%;
  }
  .fc-trace-tools {
    display: none;
  }
  .fc-audit-summary span + span {
    padding-left: 0;
    border-left: 0;
  }
}
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"] {
    padding-top: var(--space-5);
    padding-right: var(--space-4);
    padding-left: var(--space-4);
  }
  [data-testid="stBottomBlockContainer"] {
    padding-right: var(--space-4);
    padding-left: var(--space-4);
  }
  .fc-start {
    padding: var(--space-5);
  }
  .fc-page-head {
    margin-bottom: var(--space-6);
  }
  .fc-trace summary {
    gap: var(--space-2);
  }
  .fc-trace-body {
    padding: var(--space-3);
  }
  .fc-trace-list::before {
    left: 11px;
  }
  [class*="st-key-fc_auth_panel"] {
    padding: var(--space-5);
  }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    transition-duration: 0.01ms !important;
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    scroll-behavior: auto !important;
  }
}
"""

st.html(f"<style>{APP_CSS}</style>")

# Minimal authored icon set (single stroke system, 24px grid)
TRACE_ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<path d="M3 14.5h4.2l2.1-6.5 2.6 10 2.4-7 1.7 3.5H21"/></svg>'
)
CHEVRON_ICON = (
    '<svg class="fc-trace-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<path d="m6 9 6 6 6-6"/></svg>'
)
ALERT_ICONS = {
    "error": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
        '<circle cx="12" cy="12" r="9"/><path d="M12 8v4"/><path d="M12 16h.01"/></svg>'
    ),
    "success": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
        '<circle cx="12" cy="12" r="9"/><path d="m8 12 2.6 2.6L16 9"/></svg>'
    ),
    "info": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
        '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/></svg>'
    ),
}
BRAND_MARK = (
    '<svg class="fc-brand-mark" viewBox="0 0 36 36" fill="none" aria-hidden="true" focusable="false">'
    '<rect x="1" y="1" width="34" height="34" rx="9" stroke="currentColor" stroke-opacity="0.35"/>'
    '<path d="M6.5 21.5h6.1l3.1-9 3.6 14 3.4-10 2.4 5h4.4" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def alert_html(kind: str, message: str) -> str:
    role = "alert" if kind == "error" else "status"
    return (
        f'<div class="fc-alert fc-alert--{kind}" role="{role}">'
        f'<span class="fc-alert-icon">{ALERT_ICONS[kind]}</span>'
        f'<p>{html.escape(message)}</p></div>'
    )


def page_header_html(title: str, lede: str) -> str:
    return (
        '<header class="fc-page-head">'
        f'<h1>{html.escape(title)}</h1>'
        f'<p>{html.escape(lede)}</p>'
        '</header>'
    )


def brand_html() -> str:
    return (
        '<div class="fc-brand">'
        f'{BRAND_MARK}'
        '<div>'
        '<div class="fc-brand-name">FDE Command Center</div>'
        '<div class="fc-brand-sub">Cold-chain operations</div>'
        '</div></div>'
    )


def session_html(session_id: str, reasoner: str) -> str:
    return (
        '<div class="fc-session" aria-label="Session details">'
        '<div class="fc-session-row">'
        '<span class="fc-session-label">Session</span>'
        f'<span class="fc-session-value">{html.escape(session_id)}</span>'
        '</div>'
        '<div class="fc-session-row">'
        '<span class="fc-session-label">Reasoner</span>'
        f'<span class="fc-session-value fc-session-value--accent">{html.escape(reasoner)}</span>'
        '</div></div>'
    )


def user_message_html(message: str) -> str:
    safe = html.escape(message).replace("\n", "<br>")
    return (
        '<div class="fc-user-row"><div class="fc-user-bubble">'
        '<div class="fc-user-label">You</div>'
        f'<div class="fc-user-text">{safe}</div>'
        '</div></div>'
    )


def agent_role_html() -> str:
    return f'<div class="fc-agent-role">{TRACE_ICON}<span>Dispatch agent</span></div>'


def empty_state_html() -> str:
    return """
    <section class="fc-start" aria-labelledby="fc-start-title">
      <div class="fc-start-main">
        <h2 id="fc-start-title">Ask the dispatch agent</h2>
        <p class="fc-start-intro">Type a question below. For example:</p>
        <ul class="fc-prompts">
          <li>Which active reefers are running warmest, and what risk do they carry?</li>
          <li>Check live corridor weather for the riskiest route in the fleet view.</li>
          <li>What does the SOP require after a reefer temperature excursion?</li>
        </ul>
      </div>
      <aside class="fc-start-aside" aria-labelledby="fc-sources-title">
        <h2 id="fc-sources-title">What a run checks</h2>
        <div class="fc-source-list">
          <div>
            <span class="fc-source-name">Fleet telemetry</span>
            <span class="fc-source-detail">Temperatures, cargo condition, and route risk from <code>FDE_VIEWS.VW_ACTIVE_FLEET</code>.</span>
          </div>
          <div>
            <span class="fc-source-name">Corridor weather</span>
            <span class="fc-source-detail">Live temperature and wind by GPS from Open-Meteo, with a congestion index.</span>
          </div>
          <div>
            <span class="fc-source-name">Cold-chain SOP</span>
            <span class="fc-source-detail">Compliance rules from Cold Chain Incident SOP v2, retrieved through Pinecone.</span>
          </div>
        </div>
      </aside>
    </section>
    """


def audit_table_html(df: pd.DataFrame) -> str:
    """Render audit log rows as a scrollable table with expandable payloads."""
    rows = []
    for _, row in df.iterrows():
        log_id = html.escape(str(row["LogID"]))

        raw_ts = row["Timestamp"]
        try:
            parsed_ts = pd.to_datetime(raw_ts, errors="coerce")
            if pd.isna(parsed_ts):
                raise ValueError
            recorded = parsed_ts.strftime("%d/%m/%Y %H:%M")
        except (TypeError, ValueError):
            recorded = str(raw_ts)

        session_id = html.escape(str(row["SessionID"]))
        node = html.escape(str(row["NodeExecuted"]))
        tool = html.escape(str(row["ToolName"]))

        raw_content = row["Content"]
        content = "" if pd.isna(raw_content) else str(raw_content)
        if content.strip():
            flat = " ".join(content.split())
            preview = flat if len(flat) <= 96 else flat[:96].rstrip() + "..."
            payload = (
                '<details class="fc-payload">'
                f"<summary>{html.escape(preview)}</summary>"
                f'<div class="fc-payload-full">{html.escape(content)}</div>'
                "</details>"
            )
        else:
            payload = '<span class="fc-cell-muted">Empty</span>'

        rows.append(
            "<tr>"
            f'<td class="fc-col-id">{log_id}</td>'
            f'<td class="fc-col-time">{html.escape(recorded)}</td>'
            f'<td class="fc-col-session">{session_id}</td>'
            f'<td class="fc-col-node">{node}</td>'
            f'<td class="fc-col-tool">{tool}</td>'
            f'<td class="fc-col-payload">{payload}</td>'
            "</tr>"
        )

    return (
        '<div class="fc-table-scroll" role="region" aria-label="Audit log records" tabindex="0">'
        '<table class="fc-audit-table">'
        "<colgroup>"
        '<col class="fc-w-id"><col class="fc-w-time"><col class="fc-w-session">'
        '<col class="fc-w-node"><col class="fc-w-tool"><col class="fc-w-payload">'
        "</colgroup>"
        "<thead><tr>"
        '<th scope="col">ID</th>'
        '<th scope="col">Recorded</th>'
        '<th scope="col">Session</th>'
        '<th scope="col">Node</th>'
        '<th scope="col">Tool</th>'
        '<th scope="col">Payload</th>'
        "</tr></thead>"
        f'<tbody>{"".join(rows)}</tbody>'
        "</table>"
        "</div>"
    )


def trace_html(traces: list, live: bool = False) -> str:
    """Render real tool calls and outputs as a numbered trace timeline."""
    if not traces:
        return ""

    calls = [t for t in traces if t.get("type") == "tool_input"]
    names = []
    for call in calls:
        name = str(call.get("name", "tool"))
        if name not in names:
            names.append(name)

    if calls:
        call_count = len(calls)
        count_label = f"{call_count} tool call" + ("" if call_count == 1 else "s")
    else:
        count_label = f"{len(traces)} events"

    steps = []
    for index, trace in enumerate(traces, start=1):
        is_call = trace.get("type") == "tool_input"
        kind_label = "Call" if is_call else "Output"
        node_class = "fc-trace-node--call" if is_call else "fc-trace-node--result"
        tool_name = html.escape(str(trace.get("name", "tool")))

        if is_call:
            try:
                payload = json.dumps(trace.get("args", {}), indent=2, ensure_ascii=False, default=str)
            except (TypeError, ValueError):
                payload = str(trace.get("args", {}))
        else:
            payload = str(trace.get("content", ""))

        steps.append(
            '<li class="fc-trace-step">'
            f'<span class="fc-trace-node {node_class}" aria-hidden="true">{index:02d}</span>'
            '<div class="fc-trace-step-body">'
            f'<div class="fc-trace-step-head"><span class="fc-trace-kind">{kind_label}</span>'
            f'<code class="fc-trace-tool">{tool_name}</code></div>'
            f'<pre class="fc-trace-payload">{html.escape(payload)}</pre>'
            '</div></li>'
        )

    if live:
        return (
            '<div class="fc-trace fc-trace-live"><div class="fc-trace-body">'
            f'<ol class="fc-trace-list">{"".join(steps)}</ol>'
            '</div></div>'
        )

    tools_summary = html.escape(", ".join(names))
    return (
        '<details class="fc-trace">'
        '<summary>'
        '<span class="fc-trace-title">Execution trace</span>'
        f'<span class="fc-trace-count">{count_label}</span>'
        f'<span class="fc-trace-tools">{tools_summary}</span>'
        f'{CHEVRON_ICON}'
        '</summary>'
        f'<div class="fc-trace-body"><ol class="fc-trace-list">{"".join(steps)}</ol></div>'
        '</details>'
    )


# ==========================================
# 4. MULTI-USER STATE & THREAD MANAGEMENT
# ==========================================
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

if "ui_messages" not in st.session_state:
    st.session_state.ui_messages = []

if "thread_started" not in st.session_state:
    st.session_state.thread_started = False

thread_config = {"configurable": {"thread_id": st.session_state.thread_id}}

# ==========================================
# 5. SIDEBAR NAVIGATION & METADATA
# ==========================================
with st.sidebar:
    st.markdown(brand_html(), unsafe_allow_html=True)
    st.html('<div class="fc-nav-label" aria-hidden="true">Workspace</div>')
    app_mode = st.radio(
        "Workspace",
        [NAV_DISPATCH, NAV_AUDIT],
        label_visibility="collapsed",
    )

    reasoner_mode = os.getenv("Agent_llm", "OLLAMA").strip().upper()
    st.html(session_html(st.session_state.thread_id[:8], reasoner_mode))

    if st.button("Purge session", icon=":material/restart_alt:", width="stretch"):
        st.session_state.ui_messages = []
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.thread_started = False
        st.rerun()

    st.html(
        '<p class="fc-sidebar-note">Runs are recorded in FDE_VIEWS.AgentAuditLog '
        'and can be reviewed from the audit log.</p>'
    )

# ==========================================
# 6. VIEW ROUTING (DISPATCH VS AUDIT)
# ==========================================
if app_mode == NAV_DISPATCH:
    st.html(
        page_header_html(
            "Dispatch console",
            "Ask about fleet temperatures, corridor conditions, or cold-chain compliance.",
        )
    )

    if not st.session_state.ui_messages:
        st.html(empty_state_html())

    for message_index, entry in enumerate(st.session_state.ui_messages):
        if entry["role"] == "user":
            with st.container(key=f"fc_turn_{message_index}"):
                st.html(user_message_html(entry["content"]))
        else:
            with st.container(key=f"fc_turn_{message_index}"):
                st.markdown(agent_role_html(), unsafe_allow_html=True)
                with st.container(key=f"fc_answer_{message_index}"):
                    st.markdown(entry["content"])
                if entry.get("traces"):
                    st.markdown(trace_html(entry["traces"]), unsafe_allow_html=True)

    if user_input := st.chat_input("Ask about fleet telemetry, corridor weather, or SOP rules"):
        st.session_state.ui_messages.append({"role": "user", "content": user_input})
        st.html(user_message_html(user_input))

        final_response = ""
        current_traces = []
        run_error = None

        with st.container(key="fc_turn_live"):
            st.markdown(agent_role_html(), unsafe_allow_html=True)
            with st.status("Starting agent run", expanded=True) as status:
                live_trace_slot = st.empty()
                live_trace_slot.markdown(
                    '<div class="fc-trace fc-trace-live"><div class="fc-trace-body">'
                    '<p class="fc-trace-wait">Waiting for the agent to pick its first step.</p>'
                    '</div></div>',
                    unsafe_allow_html=True,
                )

                messages = [HumanMessage(content=user_input)]
                if not st.session_state.thread_started:
                    messages.insert(0, SystemMessage(content=SYSTEM_INSTRUCTIONS))
                    st.session_state.thread_started = True

                try:
                    events = fde_agent.stream(
                        {"messages": messages},
                        config=thread_config,
                        stream_mode="updates",
                    )

                    for event in events:
                        for node_name, node_state in event.items():
                            if node_name == "reasoner":
                                latest_msg = node_state["messages"][-1]

                                # A. Intercept Tool Call Requests (Inputs)
                                if hasattr(latest_msg, "tool_calls") and latest_msg.tool_calls:
                                    status.update(label="Selecting tools", state="running")
                                    for tool_call in latest_msg.tool_calls:
                                        current_traces.append({
                                            "type": "tool_input",
                                            "name": tool_call["name"],
                                            "args": tool_call["args"],
                                        })
                                        write_audit_log(
                                            session_id=st.session_state.thread_id,
                                            node_name="reasoner",
                                            tool_name=tool_call["name"],
                                            content=json.dumps(tool_call["args"]),
                                        )
                                    live_trace_slot.markdown(trace_html(current_traces, live=True), unsafe_allow_html=True)

                                # B. Intercept Final Generation
                                if latest_msg.content:
                                    final_response = latest_msg.content
                                    status.update(label="Writing the incident report", state="running")
                                    write_audit_log(
                                        session_id=st.session_state.thread_id,
                                        node_name="reasoner_final",
                                        tool_name="LLM Text Synthesis",
                                        content=final_response,
                                    )

                            elif node_name == "tools":
                                status.update(label="Running tools", state="running")
                                for msg in node_state.get("messages", []):
                                    if isinstance(msg, ToolMessage):
                                        current_traces.append({
                                            "type": "tool_output",
                                            "name": msg.name,
                                            "content": msg.content,
                                        })
                                        write_audit_log(
                                            session_id=st.session_state.thread_id,
                                            node_name="tools",
                                            tool_name=msg.name,
                                            content=msg.content,
                                        )
                                live_trace_slot.markdown(trace_html(current_traces, live=True), unsafe_allow_html=True)

                    status.update(label="Run complete", state="complete", expanded=False)
                except Exception as exc:
                    run_error = str(exc)
                    status.update(label="Run failed", state="error", expanded=True)

            if run_error:
                st.markdown(alert_html("error", f"Agent run failed: {run_error}"), unsafe_allow_html=True)
            elif final_response:
                st.session_state.ui_messages.append({
                    "role": "assistant",
                    "content": final_response,
                    "traces": current_traces,
                })
                st.rerun()
            else:
                st.markdown(
                    alert_html(
                        "error",
                        "The agent finished without a final response. Check that the Ollama server is running, then try again.",
                    ),
                    unsafe_allow_html=True,
                )


elif app_mode == NAV_AUDIT:
    st.html(
        page_header_html(
            "Audit log",
            "Review the record of agent actions written to FDE_VIEWS.AgentAuditLog.",
        )
    )

    with st.container(key="fc_auth_panel"):
        st.html(
            '<div class="fc-panel-head">'
            '<h2>Admin access</h2>'
            '<p>Enter the SQL administrator credentials from <code>.env</code> to read the audit table.</p>'
            '</div>'
        )

        with st.form("admin_auth_form", border=False, enter_to_submit=True):
            col1, col2 = st.columns(2, gap="medium")
            with col1:
                input_user = st.text_input(
                    "Admin username",
                    value=os.getenv("SQL_ADMIN_USER", ""),
                    key="fc_admin_user",
                )
            with col2:
                input_pass = st.text_input(
                    "Admin password",
                    type="password",
                    value="",
                    placeholder="Enter admin password",
                    key="fc_admin_pass",
                )
            submit_admin = st.form_submit_button(
                "Load audit log",
                type="primary",
                icon=":material/lock_open:",
                width="stretch",
            )

    if submit_admin:
        expected_admin_user = os.getenv("SQL_ADMIN_USER")
        expected_admin_pass = os.getenv("SQL_ADMIN_PASSWORD")

        if input_user == expected_admin_user and input_pass == expected_admin_pass:
            try:
                # Build an isolated admin connection string for viewing data
                admin_params = urllib.parse.quote_plus(
                    "DRIVER={ODBC Driver 18 for SQL Server};"
                    f"SERVER={db_host},{db_port};"
                    "DATABASE=master;"
                    f"UID={input_user};"
                    f"PWD={input_pass};"
                    "Encrypt=no;"
                    "TrustServerCertificate=yes;"
                )
                admin_engine = create_engine(f"mssql+pyodbc:///?odbc_connect={admin_params}")

                with admin_engine.connect() as conn:
                    query = """
                        SELECT LogID, Timestamp, SessionID, NodeExecuted, ToolName, Content
                        FROM FDE_VIEWS.AgentAuditLog
                        ORDER BY Timestamp DESC
                    """
                    df = pd.read_sql(query, conn)

                st.markdown(alert_html("success", "Administrator session verified."), unsafe_allow_html=True)

                if not df.empty:
                    latest_raw = df["Timestamp"].max()
                    try:
                        latest_text = pd.to_datetime(latest_raw).strftime("%d %b %Y, %I:%M %p")
                    except (TypeError, ValueError):
                        latest_text = str(latest_raw)
                    session_count = int(df["SessionID"].nunique(dropna=True))

                    st.html(
                        '<div class="fc-audit-summary">'
                        f'<span><strong>{len(df)}</strong> log rows</span>'
                        f'<span><strong>{session_count}</strong> sessions</span>'
                        f'<span>Latest entry <strong>{html.escape(latest_text)}</strong></span>'
                        '</div>'
                    )

                    with st.container(key="fc_audit_table"):
                        st.html(audit_table_html(df))
                else:
                    st.markdown(
                        alert_html(
                            "info",
                            "No audit logs found yet. Run a query in the dispatch console first.",
                        ),
                        unsafe_allow_html=True,
                    )
            except Exception as e:
                st.markdown(alert_html("error", f"Database query failed: {e}"), unsafe_allow_html=True)
        else:
            st.markdown(alert_html("error", "Invalid administrator credentials."), unsafe_allow_html=True)
