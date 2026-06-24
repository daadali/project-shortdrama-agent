# Slide 1 — Executive Summary

- Title: Ads Performance Agent — Conversational Analytics
- One-liner: Conversational agent that queries BigQuery, synthesizes insights with Gemini, and exports reports to GCS.
- Key metrics: Time-to-insight, support for exports, top workflows (trend, duration, export).

---

# Slide 2 — Core Capabilities

- Natural-language analytics: ask for top creatives, date ranges, metric breakdowns.
- Multi-step workflows: trend deep-dive, duration workflows, app performance playbooks.
- Export: generate downloadable reports and write to GCS.

---

# Slide 3 — Architecture & Integrations

- Components: `my_agent` (root), `parser`, `planner`, `analyzer`, tools (BQ executor, export tool).
- Integrations: BigQuery (analytics), GCS (storage), Vertex/Gemini (LLM), Postgres (session state).
- Diagram: see `DIAGRAMS/architecture.html` or `DIAGRAMS/architecture.mmd`.

---

# Slide 4 — Risks, Ops & Next Steps

- Risks: Vertex region compatibility (`GCP_LOCATION`), LLM cost/quotas, permissions for service account.
- Ops: Ensure `google-cloud-storage` in dependencies; set `GCP_LOCATION` to supported region; rebuild Cloud Run image.
- Next actions: fix region `FAILED_PRECONDITION`, add monitoring for LLM usage, create stakeholder slide deck.
