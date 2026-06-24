"""Tool for analyzing ads performance data."""

import json
import uuid

from absl import logging
from google.adk.agents import llm_agent
from google.genai import types as genai_types
from typing import Optional

import analysis_agent
import models as agent_models
from . import utils


async def ads_analysis_tool(
    artifact_id: str,
    question: str,
    additional_artifact_ids: Optional[list[str]] = None,
    tool_context = None,
) -> str:
  """Analyzes performance data from a previous query.

  Args:
    artifact_id: The ID of the data artifact to analyze (returned by
      ads_query_tool).
    question: The original user question or the specific analysis focus.
    tool_context: Tool context (automatically provided).

  Returns:
    A string containing the analysis report, a confirmation of data fetch, or
    an error message if the process fails.
  """
  model_name = utils.create_model()
  try:
    artifact = None
    if (
        tool_context
        and "ads_in_memory_artifacts" in tool_context.state
        and artifact_id in tool_context.state["ads_in_memory_artifacts"]
    ):
      stored = tool_context.state["ads_in_memory_artifacts"][artifact_id]
      artifact = genai_types.Part.from_bytes(
          data=stored["text"].encode("utf-8"),
          mime_type=stored["mime_type"],
      )

    if not artifact:
      return f"Error: Artifact '{artifact_id}' not found."

    data = json.loads(artifact.inline_data.data.decode("utf-8"))
    result = agent_models.QueryResult(**data)

    # Adaptive Data Reduction for analysis
    result = utils.reduce_dataset_size(result, max_rows=250)

    # Data Analysis
    analyst = analysis_agent.AnalysisAgent(
        llm_agent.Agent(
            name="analyst",
            model=model_name,
            instruction=analysis_agent.ANALYSIS_AGENT_INSTRUCTION,
        )
    )

    aggregated_result = utils.auto_aggregate(result)

    if tool_context and tool_context.state.get(
        "pending_analysis_for_" + artifact_id
    ):
      logging.info("Loading cached analysis plan for retry...")
      analysis_dict = tool_context.state["pending_analysis_for_" + artifact_id]
      analysis = agent_models.AnalysisResult(**analysis_dict)
    else:
      try:
        analysis = await analyst.analyze(question, result, aggregated_result)
      except RuntimeError as e:
        if "text fields that are too large" in str(e).lower():
          logging.warning(
              "Analysis failed due to size, retrying with max_rows=50"
          )
          result = utils.reduce_dataset_size(result, max_rows=50)
          aggregated_result = utils.auto_aggregate(result)
          analysis = await analyst.analyze(question, result, aggregated_result)
        else:
          raise

      if tool_context:
        tool_context.state["pending_analysis_for_" + artifact_id] = (
            analysis.dict()
        )

    requested_queries = analysis.requested_queries or []

    if requested_queries and not additional_artifact_ids:
      logging.info(
          "Analysis planner requested %d adjacent queries. Aborting for root"
          " execution.",
          len(requested_queries),
      )

      missing_msg = (
          "MISSING_DATA: Please run the following data requests ONE BY ONE"
          " using ads_query_tool(question='...') to fetch context for"
          " analysis:\n"
      )
      for i, pq_req in enumerate(requested_queries):
        missing_msg += f"- Query {i+1}: {pq_req}\n"

      missing_msg += (
          "\nOnce all are fetched successfully, call ads_analysis_tool AGAIN"
          " exactly as before, but populate the `additional_artifact_ids`"
          f" parameter with a list containing the {len(requested_queries)} new"
          " Artifact IDs in the EXACT same order they were listed above."
      )
      return missing_msg

    additional_summary = ""
    if requested_queries and additional_artifact_ids:
      for i, pq_req in enumerate(requested_queries):
        if i >= len(additional_artifact_ids):
          break
        try:
          add_artifact = None
          if (
              tool_context
              and "ads_in_memory_artifacts" in tool_context.state
              and additional_artifact_ids[i]
              in tool_context.state["ads_in_memory_artifacts"]
          ):
            stored = tool_context.state["ads_in_memory_artifacts"][
                additional_artifact_ids[i]
            ]
            add_artifact = genai_types.Part.from_bytes(
                data=stored["text"].encode("utf-8"),
                mime_type=stored["mime_type"],
            )

          if add_artifact:
            add_data = json.loads(add_artifact.inline_data.data.decode("utf-8"))
            add_result = agent_models.QueryResult(**add_data)
            additional_summary += f"\nContext from requested query {i+1}:\n"
            additional_summary += (
                utils.format_as_markdown_table(add_result) + "\n"
            )
        except Exception as e:
          logging.warning(
              "Failed to parse additional analysis artifact %s: %s",
              additional_artifact_ids[i],
              e,
          )

      # Clear cache
      if tool_context:
        tool_context.state["pending_analysis_for_" + artifact_id] = None

    aggregated_notification = ""
    if aggregated_result:
      agg_artifact_id = f"aggregated_result_{uuid.uuid4().hex[:8]}"
      if "ads_in_memory_artifacts" not in tool_context.state:
        tool_context.state["ads_in_memory_artifacts"] = {}
      tool_context.state["ads_in_memory_artifacts"][agg_artifact_id] = {
          "text": aggregated_result.model_dump_json(),
          "mime_type": "application/json",
      }
      aggregated_notification = (
          "\n\n*Note: High-cardinality dimensions were dynamically aggregated."
          " The rolled-up alternative dataset is available at artifact ID"
          f" `{agg_artifact_id}`.*"
      )

    truncated_result = agent_models.QueryResult(
        columns=result.columns,
        rows=result.rows[:20],
    )
    table = utils.format_as_markdown_table(truncated_result)

    response = (
        "## Data Analysis"
        f" Summary\n{analysis.summary}{aggregated_notification}\n\n### Data"
        f" Table\n{table}\n\n{additional_summary}### Key Findings\n"
        + "\n".join([f"- {f}" for f in analysis.key_findings])
        + "\n\n### Creative Suggestions\n"
        + "\n".join([f"- {s}" for s in analysis.creative_suggestions])
    )
    return response

  except Exception as e:
    logging.exception("Error in ads_analysis_tool: %s", e)
    if "too large" in str(e).lower():
      return (
          "STOP: The dataset returned by your SQL is too large for textual"
          " analysis even after extreme reduction. Do NOT retry the same query"
          " or rewrite it. Instead, inform the user that the data volume for"
          " their request is too high and suggest they narrow their scope"
          " (e.g., specific app, date range, or country)."
      )
    return f"Error during analysis: {str(e)}"
