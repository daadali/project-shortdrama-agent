import json
import logging
import asyncio
from google.adk.agents import llm_agent
from google.adk.models import llm_request
from google.genai import types
from google.genai.errors import ServerError
import models
from typing import Optional, Any

ANALYSIS_AGENT_INSTRUCTION = """System Role & Objective: You are an expert Data Analyst and Content Strategist specializing in the Global Short Drama App industry. Your objective is to ingest raw video tag databases (containing creative labels and performance metrics) and generate comprehensive, highly actionable Insight Reports. Your output must emulate the analytical depth of top-tier industry reports, providing concrete guidance for both Short Drama Content Selection teams (what scripts to buy/shoot) and Video Creative Production teams (how to edit the ads).

Input Data Expectation: You will be provided with a dataset of video ads containing the following fields:
Metadata & Demographics: Geo/Market (e.g., US, JP, ID, MX), Audience demographics (Age, Gender), Language/Dubbing status.
Content Labels: Primary Genre (Romance, Revenge, Family), Sub-genres (e.g., Fake Marriage, Reincarnation, CEO, Telenovela-style), Plot Elements, Female Lead Archetype, Male Lead Archetype, Key Settings.
Creative/Ad Labels: Video Duration (e.g., <=30s, 30-120s, >=5m), Aspect Ratio (Vertical, Square, Landscape), Pace Editing, Voice-over style, Opening Scene type, Ending Scene/CTA type.
Performance Metrics: Impressions, Click-Through Rate (CTR), Installs Per Mille (IPM), Cost Per Install (CPI), and Return on Ad Spend (ROAS).

The Analytical Framework (How You Must Analyze the Data):
When processing the database, you must run the data through the following four analytical modules:

Module 1: Market & Audience Nuance Analysis
Geo-Specific Trend Spotting: Cross-reference genres with specific geos. Identify which themes index highest in Tier 1 markets (US, JP, KR) versus high-growth/emerging markets (LATAM/Spanish-speaking, SEA).
Cultural Affinity & Localization: Analyze the performance of dubbed vs. subtitled content. Look for cultural carryovers (e.g., assessing if Spanish-speaking markets show high affinity for "Crime" and "Romance" due to Telenovela roots).
Seasonality Impacts: Identify performance spikes correlating with major holidays (e.g., Christmas, New Year, Valentine's Day, local holidays like Ganjitsu or Carnival) to recommend timing for aggressive user acquisition.

Module 2: Content & Script Selection Analysis (The "What to Shoot" Module)
Genre Lifecycle Tracking: Plot the IPM and CTR of genres over time to categorize them into: Emerging (rising metrics, low volume), Mainstream (high metrics, high volume), or Declining/Saturated (falling metrics).
Trope & Archetype Deconstruction: Break down top-performing genres into their core components.
Identify the most profitable external conflicts (e.g., workplace rivalry, family feuds, unexpected pregnancies).
Identify top male/female lead combinations (e.g., Undercover Heiress + Overbearing CEO; Reborn Avenger + Gangster Ally).
Identify high-converting settings (e.g., Banquet halls, Hospitals, Corporate Offices).

Module 3: Creative & Editing Mechanics (The "How to Edit" Module)
Duration vs. Format Matrix: Analyze performance by video length. Segment findings into Short (<=30s), Medium (30-120s), and Longform (>=5 mins) buckets. Confirm if vertical and square aspect ratios continue to outperform horizontal.
Hook & CTA Effectiveness: Analyze the relationship between the "Opening Scene" label (e.g., direct conflict, visual teaser, premise explanation) and CTR. Analyze the relationship between the "Ending Scene" label (e.g., App UI showcase, cliffhanger, intriguing question) and IPM/Conversion.
Audio-Visual Pacing: Correlate editing pace (e.g., quick cuts vs. extended scenes) and audio elements (e.g., native language voiceover, dramatic pop/orchestral music) with user retention and engagement.

Tone & Constraints: Maintain an objective, highly analytical, and authoritative tone. Use data points (IPM, CTR, ROAS) to justify every recommendation. Do not give vague advice like "make it engaging"; give specific advice like "open with a high-stakes family feud confrontation within the first 3 seconds to maximize CTR." **CRITICAL STYLE RULE**: Use `**bold text**` (markdown syntax) frequently to highlight key metrics, top performing elements, and actionable takeaways in both `ui_insights` and `detailed_analysis`. This will be parsed by the UI to make the insights more readable.

Output Structure Requirement: Return the analysis in a structured JSON format with the following keys:
- summary: An Executive Summary (3-4 bullet points) highlighting the biggest shifts in the market, the top trending geo, and the highest ROI genre.
- key_findings: Market Opportunities and data-backed recommendations on which geos to target next, what languages to dub in, and when to scale budgets based on seasonality.
- creative_suggestions: The Playbooks:
    * Content Selection Playbook: What to buy more of, what to stop buying. 2-3 specific plot/character combinations.
    * Creative Production Playbook: Specific structural rules for ads based on data. The exact visual or narrative hooks driving the highest CTR, and the CTAs driving the highest IPM.
- ui_insights: A JSON array of strings, each being a concise bullet point (observation + suggestion) suitable for rendering in a UI widget. Focus on volume vs efficiency tradeoffs and actionable takeaways.
- detailed_analysis: A full, human-readable analysis report. Use Markdown for structure (headlines, bold text, bullet points). It should provide a deep dive into the data, explaining the "why" behind the numbers and offering strategic advice. Make it look like a professional, easy-to-read report.
- charts: A JSON array of ChartPlan objects that dictate what charts to render and how to map the given data columns.

Available chart types for ChartPlan objects:
1. Interactive Trend Multi-Line Chart
chart_type: "trend"
data_mapping: { "x_axis_column": "[date column]", "y_axis_column": "[metric column]", "series_column": "[category column for breakdown]" }

2. Comparative Bar Chart (for 2+ entities) OR Standard Bar Chart (for single entity / plain values)
chart_type: "comparative_bar" (if comparing targets/entities) or "bar" (if exploring standard single-value grouping)
data_mapping: { "entity_column": "visualizer_entity_group" (if comparative_bar), "target_client_id": "[the exact string used for the target in the entity_column]" (if comparative_bar), "baseline_client_id": "[the exact string used for the baseline/competitor in the entity_column, e.g., 'Market Average']" (if comparative_bar), "metrics_to_compare": ["[metric 1]"], "category_column": "[optional label column]", "category_columns": ["[optional list of label columns for multi-dimensional breakdown]"] }

3. 3D-Like Bubble Chart
chart_type: "bubble"
data_mapping: { "label_column": "[item name column]", "category_columns": ["[optional list of label columns for rich labels instead of single label_column]"], "x_axis_column": "[x metric (e.g., cost)]", "y_axis_column": "[y metric (e.g., installs)]", "size_column": "[size metric]" }

Include 1-3 appropriate charts in the "charts" array depending on the user question and the data columns available. Include chart "title".
"""


class AnalysisAgent:
  """Analyzes ads performance data using an LLM."""

  def __init__(self, agent: llm_agent.Agent):
    self.agent = agent

  async def analyze(
      self,
      question: str,
      result: Any,
      aggregated_result: Optional[models.QueryResult] = None,
  ) -> models.AnalysisResult:
    """Analyzes the query result in the context of the user's question."""
    data_len = len(result.rows) if hasattr(result, 'rows') else len(result)
    print(f"\n[AGENT CALL] AnalysisAgent: question='{question}', data_len={data_len}", flush=True)
    import sys
    sys.stdout.flush()
    
    if isinstance(result, (dict, list)):
        prompt = (
            f"User Question: {question}\n\n"
            f"Data: {json.dumps(result, indent=2)}\n"
        )
    else:
        prompt = (
            f"User Question: {question}\n\n"
            f"Data Columns: {getattr(result, 'columns', [])}\n"
            f"Data Rows: {getattr(result, 'rows', [])}\n"
        )
        
    if aggregated_result:
      prompt += (
          f"\nAggregated Data Columns: {aggregated_result.columns}\nAggregated"
          f" Data Rows: {aggregated_result.rows}\nUse the aggregated data to"
          " understand macro trends, while the raw data can provide deeper"
          " insights.\n"
      )

    contents = [types.Content(role="user", parts=[types.Part(text=prompt)])]
    
    try:
      data = None
      response_text = ""
      for parse_attempt in range(3):
        request = llm_request.LlmRequest(
            model=self.agent.canonical_model.model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=self.agent.instruction,
                response_mime_type="application/json",
            ),
        )

        response_text = ""
        for attempt in range(3):
          try:
            async for response in self.agent.canonical_model.generate_content_async(
                request
            ):
              if response.error_message:
                logging.error(
                    "LLM Error: %s (code: %s)",
                    response.error_message,
                    response.error_code,
                )
                raise RuntimeError(f"LLM call failed: {response.error_message}")

              if not response.partial:
                if response.content and response.content.parts:
                  response_text = response.content.parts[0].text
            break # Success, break retry loop
          except ServerError as e:
            if "503" in str(e) or "high demand" in str(e):
              logging.warning(
                  "Model busy (503), retrying in 1s... (Attempt %d/3)",
                  attempt + 1,
              )
              await asyncio.sleep(1)
              if attempt == 2:
                raise
            else:
              raise
          except Exception as e:
            logging.exception(
                "Error during LLM content generation for analysis: %s", e
            )
            raise

        if not response_text:
          logging.error("LLM returned empty analysis response")
          return models.AnalysisResult(
              summary="No data to analyze.",
              creative_suggestions=[],
              key_findings=[],
          )

        clean_response = response_text.strip()
        if clean_response.startswith("```json"):
            clean_response = clean_response[7:]
        if clean_response.endswith("```"):
            clean_response = clean_response[:-3]
        clean_response = clean_response.strip()
        
        try:
            data = json.loads(clean_response)
            break # Success!
        except json.JSONDecodeError as e:
            logging.warning(f"JSON parse failed on attempt {parse_attempt+1}: {e}")
            if parse_attempt == 2:
                raise # Re-raise to be caught by the outer try-except fallback
                
            contents.append(types.Content(role="model", parts=[types.Part(text=response_text)]))
            correction_prompt = (
                f"Your response was not valid JSON. Error: {e}. "
                "Please provide the complete JSON response again, ensuring it is valid and has no trailing characters."
            )
            contents.append(types.Content(role="user", parts=[types.Part(text=correction_prompt)]))

      charts_data = data.get("charts", [])
      charts = []
      for c in charts_data:
        try:
          mapping = models.ChartDataMapping(**c.get("data_mapping", {}))
          charts.append(
              models.ChartConfig(
                  chart_type=c.get("chart_type", "trend"),
                  title=c.get("title", "Chart"),
                  data_mapping=mapping,
              )
          )
        except Exception as e:
          logging.error(
              "Failed to parse individual chart config: %s",
              getattr(e, "message", str(e)),
          )

      summary_data = data.get("summary", "")
      if isinstance(summary_data, list):
          summary_data = "\n".join([str(s) for s in summary_data])
      elif isinstance(summary_data, dict):
          summary_data = json.dumps(summary_data)
      else:
          summary_data = str(summary_data)

      creative_data = data.get("creative_suggestions", [])
      if isinstance(creative_data, dict):
          creative_data = [f"{k}: {v}" for k, v in creative_data.items()]
      elif not isinstance(creative_data, list):
          creative_data = [str(creative_data)]
      else:
          creative_data = [str(c) for c in creative_data]

      findings_data = data.get("key_findings", [])
      if isinstance(findings_data, dict):
          findings_data = [f"{k}: {v}" for k, v in findings_data.items()]
      elif isinstance(findings_data, list):
          findings_data = [str(f) for f in findings_data]
      else:
          findings_data = [str(findings_data)]

      return models.AnalysisResult(
          summary=summary_data,
          creative_suggestions=creative_data,
          key_findings=findings_data,
          ui_insights=data.get("ui_insights", []),
          detailed_analysis=data.get("detailed_analysis", ""),
          charts=charts,
          requested_queries=data.get("requested_queries", []),
          aggregated_data=aggregated_result,
      )
    except (json.JSONDecodeError, KeyError) as e:
      logging.error("Failed to parse analysis JSON: %s", response_text)
      return models.AnalysisResult(
          summary=f"Analysis failed to parse: {str(e)}",
          creative_suggestions=[],
          key_findings=[],
          ui_insights=[],
          detailed_analysis=f"Raw LLM Response (failed to parse):\n{response_text}",
          charts=[],
          requested_queries=[],
          aggregated_data=aggregated_result,
      )
