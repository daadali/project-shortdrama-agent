**Overview**
- **Purpose:** Concise feature list and overview for the Ads Performance Agent (product/PM audience).
- **Audience:** Product Managers, PMMs, and Stakeholders.
- **Tone:** PM-friendly plain English, with icons for quick scanning and tables summarizing capabilities.

**Summary (One-liner)**
- 🔎 **What it does:** Conversational analytics agent that ingests ad/video metadata, runs BigQuery analysis, and produces dashboard-ready insights and exportable reports via a Gemini/Vertex-powered LLM and a set of domain tools.

**Agent Functions**
- 🤖 **Root Agent:** Orchestrates skills, tools, and sub-agents; main user-facing agent. See [agent/agent.py](agent/agent.py)
- 🧩 **Parser Agent:** Extracts structured intent and parameters from user text (app names, date ranges, metrics). See [agent/agent.py](agent/agent.py)
- 🗺️ **Planner Agent:** Chooses visualization and report structures for requested insights. See [agent/agent.py](agent/agent.py)
- 📊 **Analyzer Agent:** High-level analytics & insight synthesis (trend detection, top assets). See [agent/agent.py](agent/agent.py)
- ⚙️ **LLM Adapter Layer:** Uses `GEMINI_MODEL_VERSION` and google-genai / ADK agent glue to make generation calls. See [agent/env.py](agent/env.py)

**Tools (Catalog)**
- 🧾 **Query Tools**
  - **Ads Query Tool** — Generate and run parameterized SQL (BigQuery). See [agent/tools/ads_query_tool.py](agent/tools/ads_query_tool.py)
  - **Ads Template Query Tool** — Templates for common ad queries. See [agent/tools/ads_template_query_tool.py](agent/tools/ads_template_query_tool.py)
- 🔬 **Analysis & Workflow Tools**
  - **Ads Analysis Tool** — Post-process query results into summaries and candidate insights. See [agent/tools/ads_analysis_tool.py](agent/tools/ads_analysis_tool.py)
  - **Trend Workflow Tool** & **Trend Deep Dive** — Multi-step trend analysis workflows and deeper investigation helpers. See [agent/tools/trend_workflow_tool.py](agent/tools/trend_workflow_tool.py) and [agent/tools/trend_deep_dive_tool.py](agent/tools/trend_deep_dive_tool.py)
  - **Duration Workflow Tool** — Handles duration-based aggregations and visualizations. See [agent/tools/duration_workflow_tool.py](agent/tools/duration_workflow_tool.py)
  - **App Performance Workflow Tool** — End-to-end performance workflows for a given app. See [agent/tools/app_performance_workflow_tool.py](agent/tools/app_performance_workflow_tool.py)
- 🔎 **Lookup & Metadata Tools**
  - **App Lookup Tool** — Matches user app names to `app_id`. See [agent/tools/app_lookup_tool.py](agent/tools/app_lookup_tool.py)
  - **List Supported Data Sources** — Returns available tables/datasources for the environment. See [agent/tools/list_supported_data_sources_tool.py](agent/tools/list_supported_data_sources_tool.py)
  - **Describe Data Source** — Returns schema/column info for a table. See [agent/tools/describe_data_source_tool.py](agent/tools/describe_data_source_tool.py)
- 📤 **Exports & Storage**
  - **Export Report Tool** — Bundles selected widgets/data into a downloadable report and writes to GCS. See [agent/tools/export_report_tool.py](agent/tools/export_report_tool.py)
- 🧰 **Utilities**
  - **BQ Executor** — BigQuery client wrapper and executor. See [agent/bq_executor.py](agent/bq_executor.py)
  - **Utils** — Helper functions (model selection, formatting, caching hints). See [agent/tools/utils.py](agent/tools/utils.py)

**Integrations & Infra**
- ☁️ **Google Cloud**
  - **BigQuery**: primary analytics backend for raw data queries.
  - **Cloud Storage (GCS)**: exports/reports and intermediate artifacts; ensure `google-cloud-storage` installed.
  - **Vertex / Gemini**: LLM model via `google-genai` and ADK integration.
  - **Cloud Run / entrypoint**: containerized deployment (startup via `entrypoint.sh`). See [entrypoint.sh](entrypoint.sh)
- 🔐 **Auth / Secrets**
  - Service account credentials for BigQuery/GCS.
  - Environment-driven config: `GEMINI_MODEL_VERSION`, `GCP_PROJECT_ID`, `GCP_LOCATION`, `GCS_BUCKET_NAME` in `.env` / runtime.

**Configuration (Key env vars)**
- `GEMINI_MODEL_VERSION`: model id (e.g., `gemini-3.5-flash`) — central in [agent/env.py](agent/env.py).
- `GCP_PROJECT_ID`: project boundary for BigQuery.
- `GCP_LOCATION`: region / location (watch `global` vs regional compatibility).
- `GCS_BUCKET_NAME`, `BQ_PROJECT_ID`.

**PM-Friendly Feature List (User Stories + Acceptance)**
- ✅ **Natural-language analytics**: "As a PM, I can ask for 'top-performing creative last 7 days' and receive a concise ranked list plus suggested visualizations."
  - Acceptance: Returns top N with metrics, SQL reference, and chart spec.
- ✅ **Guided report export**: "As a PM, I can select canvas widgets and export a polished report to GCS."
  - Acceptance: `export_report_tool` invoked with selected widget IDs; GCS link returned.
- ✅ **Interactive drilldowns**: "Ask for trend deep-dive for an app → agent runs multi-step queries and summaries."
  - Acceptance: Stepwise outputs and a final actionable summary.
- ✅ **App name fuzzy match**: "I can type partial app names; agent maps to canonical `app_id`."
  - Acceptance: Returns ID or 'AMBIGUOUS' choices.
- ✅ **Prompt-sanitized LLM calls**: History cleaning to avoid token bloat and rate issues (implemented in [agent/main.py](agent/main.py)).
- ✅ **Composable skills**: Skills loaded at runtime (trend, export, duration workflows) — easy to add new domain skills.
- ✅ **Operational safety checks**: Connectivity checks for model and BigQuery (placeholders exist for runtime health checks).
- ✅ **Stateful session management**: Save/restore canvas and user session state to Postgres via DB service hooks.

**Tables**

Tools Summary

| Icon | Tool | Purpose | File |
|---|---:|---|---|
| 🔎 | Ads Query | Parameterized SQL generation & run | [agent/tools/ads_query_tool.py](agent/tools/ads_query_tool.py) |
| 🧾 | Ads Analysis | Summarize query outputs into insights | [agent/tools/ads_analysis_tool.py](agent/tools/ads_analysis_tool.py) |
| 📈 | Trend Workflow | Multi-step trend analysis | [agent/tools/trend_workflow_tool.py](agent/tools/trend_workflow_tool.py) |
| 📤 | Export Report | Export dashboard reports to GCS | [agent/tools/export_report_tool.py](agent/tools/export_report_tool.py) |
| 🔁 | BQ Executor | BigQuery wrapper/runner | [agent/bq_executor.py](agent/bq_executor.py) |

Agent Functions

| Icon | Agent | Primary Role | Entry |
|---|---:|---|---|
| 🤖 | Root `my_agent` | Root orchestrator for user sessions | [agent/agent.py](agent/agent.py) |
| 🧩 | `parser` | Intent/param extraction | [agent/agent.py](agent/agent.py) |
| 🗺️ | `planner` | Visualization & workflow planning | [agent/agent.py](agent/agent.py) |
| 📊 | `analyzer` | Synthesis and insight generation | [agent/agent.py](agent/agent.py) |

**Suggested Charts & Diagrams**
- System architecture (Mermaid): User → `my_agent` → sub-agents/tools → BigQuery / GCS / Vertex (see `DIAGRAMS/architecture.mmd`).
- KPI Time-series: Daily installs / CPI / ROAS — stacked area chart.
- Top Assets: Bar chart of creatives vs. engagement metric.
- Latency vs Tokens: Line chart for request size vs response latency to monitor LLM impact.
- Workflow flowchart: Multi-step trend analysis showing queries → transform → LLM synthesis → UI widgets → export.

**Operational Notes & Risks**
- Region mismatch risk: `GCP_LOCATION=global` may cause Vertex precondition failures; prefer a supported regional location that matches model availability.
- LLM cost/quotas: models like `gemini-3.5-flash` incur usage; surface usage estimates for stakeholders.
- Auth & Permissions: Ensure service account has BigQuery read + GCS write + Vertex access.
- Dependency management: Ensure `google-cloud-storage` is included and the Cloud Run image is rebuilt.

**Deliverables & Files to Review**
- Agent root: [agent/agent.py](agent/agent.py)
- Env/config: [agent/env.py](agent/env.py)
- Tools dir: [agent/tools](agent/tools)
- BQ runner: [agent/bq_executor.py](agent/bq_executor.py)
- Main session/hooks: [agent/main.py](agent/main.py)

**Next Steps**
- Save this as `FEATURES.md` (done).
- Generate an SVG/PNG of `DIAGRAMS/architecture.mmd` if you want an image file to include in slides (I can render if you want).

If you'd like, I can also create a short 3–5 slide summary or render the mermaid to SVG now.
