"""Intelligently plans adjacent data fetches before visualization."""

import json
import logging
from typing import List, Optional

from google.adk.agents import llm_agent
from google.adk.models import llm_request
from google.genai import types
import pydantic

import models
from prompts import data_configs

PLANNER_INSTRUCTION = """You are an intelligent data planner for an Ads Performance Dashboard.
Your job is to read the user's visualization request, the original SQL query, and the column preview of the current query.

If the current query fetches data ONLY for a specific, filtered app/entity (indicated by WHERE app_id = X or app_name = Y), you MUST proactively generate the adjacent data request needed to fetch the broader baseline (Market Average) to merge with the report.
You should do this PROACTIVELY even if the user didn't explicitly ask for a comparison, to provide rich dashboard context.

Rule 1: To get a market average/baseline, ask for the same metrics across all apps in the dataset (drop the app identity filter). Ensure the baseline query filters by the exact same time window, using `min_date` and `max_date` if provided.
Rule 2: By default, aggregate time series data to the weekly level using `DATE_TRUNC(date, WEEK) AS week`.
Rule 3: Keep the exact same SELECT elements, meaning ask for the exact same columns and metrics.
Rule 4: Ensure your baseline `question` explicitly mentions the date range (e.g. "for dates between min_date and max_date") so the query generator applies the correct filters!

Furthermore, generate a dynamic sub-title for the dashboard summarizing the request intent.
If the request is strictly about one specific app, also generate a `scorecards` data request that fetches the weekly values for `installs`, `cost`, and `roas` for the app grouped by week, ordered by week descending, and LIMIT 2. Do NOT use relative date filters like "last two weeks" in your text as it causes the query generator to hallucinate invalid string date filters; instead, explicitly ask for the most recent 2 data rows using LIMIT 2.

Return ONLY with a JSON dictionary.
Format: 
```json
{
  "subtitle": "Overview of App Engagement across Modern Genres",
  "target_client_label": "The Target App/Entity Name (e.g., DramaWave)",
  "baseline_client_label": "The Baseline App/Entity Name (e.g., Market Average or Competitor B)",
  "queries": [
    {
       "role": "market_average",
       "label": "Market Average", 
       "question": "What is the market average performance for ... keeping the same columns?"
    },
    {
       "role": "scorecard",
       "label": "Scorecards",
       "question": "Fetch the latest_date, total_installs, total_cost, and roas for DramaWave"
    },
    {
       "role": "competitor_B",
       "label": "Competitor B", 
       "question": "What is the performance for Competitor B for dates between min_date and max_date?"
    },
  ]
}
```

If no additional context is needed, return {"subtitle": "Performance Analytics", "target_client_label": "The Target App/Entity Name", "baseline_client_label": "Market Average", "queries": []}.
"""


class PlannerResponse(pydantic.BaseModel):
  role: str  # e.g., "market_average", "scorecard"
  label: str
  question: str


class PlannerOutput(pydantic.BaseModel):
  queries: List[PlannerResponse]
  subtitle: str = "Real-time performance analytics and strategic insights"
  target_client_label: str = "Target Client"
  baseline_client_label: str = "Market Average"


class VisualizationPlannerAgent:
  """Agent that plans and returns auxiliary SQL queries needed for plotting."""

  def __init__(self, agent: llm_agent.Agent):
    self.agent = agent

  async def plan(
      self,
      question: str,
      original_sql: str,
      result: models.QueryResult,
      min_date: Optional[str] = None,
      max_date: Optional[str] = None,
  ) -> PlannerOutput:
    schemas = ""
    for ds in data_configs.SUPPORTED_DATASOURCES:
      schemas += f"Table: {ds.table_name}. Description: {ds.description}\n"

    prompt = (
        f"User Visualization Intent: {question}\n\nOriginal SQL executed for"
        f" target client:\n```sql\n{original_sql}\n```\n\nKnown Data Sources"
        f" Summaries:\n{schemas}\nCurrently Fetched Data Columns:"
        f" {result.columns}\nMain Dataset Time Window Filter:"
        f" {min_date if min_date else 'Not specified'} to"
        f" {max_date if max_date else 'Not specified'}\n\nPlease output the"
        " JSON identifying any adjacent SQL queries needed and specify date"
        " filters exactly using the range above."
    )

    request = llm_request.LlmRequest(
        model=self.agent.canonical_model.model,
        contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
        config=types.GenerateContentConfig(
            system_instruction=self.agent.instruction,
            response_mime_type="application/json",
        ),
    )

    response_text = ""
    try:
      async for r in self.agent.canonical_model.generate_content_async(request):
        if r.error_message:
          logging.error("LLM Error: %s", r.error_message)
        if not r.partial and r.content and r.content.parts:
          response_text = r.content.parts[0].text
    except Exception as e:
      logging.exception("Failed planner LLM call: %s", e)
      return PlannerOutput(queries=[])

    if not response_text:
      return PlannerOutput(queries=[])

    try:
      clean_text = (
          response_text.replace("```json", "").replace("```", "").strip()
      )
      data = json.loads(clean_text)
      output = PlannerOutput(**data)
      return output
    except Exception as e:
      logging.exception(
          "Failed to parse planner output %s: %s", response_text, e
      )
      return PlannerOutput(queries=[])
