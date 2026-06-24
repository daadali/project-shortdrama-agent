"""Tool for executing BigQuery ads performance queries."""

import json
import traceback
import uuid

from absl import logging
from google.adk.agents import llm_agent
from google.genai import types

import bq_executor
import parser_agent
import query_agent
from prompts import agent_instructions
from prompts import data_configs
from . import app_lookup_tool
import env

_QUERY_GEN_AGENT = None
from . import describe_data_source_tool
from . import utils


async def ads_query_tool(
    parsed_question_json: str,
    role: str = "",
    tool_context = None,
) -> str:
  """Generates a BigQuery query based on parsed entities and fetches data.

  Args:
    parsed_question_json: A JSON string representing the ParsedQuestion object.
    role: Optional stable identifier (e.g., "market_average", "scorecard") to
      tag the result for downstream visualization tools.
    tool_context: Tool context (automatically provided).

  Returns:
    A string containing the execution result, artifact ID, or an error message.
  """
  model_name = utils.create_model()
  
  print(f"\n[TOOL CALL] ads_query_tool: parsed_question_json='{parsed_question_json}', role='{role}'", flush=True)
  import sys
  sys.stdout.flush()

  try:
    # Step 1: Deserialize ParsedQuestion
    try:
      parsed_data = json.loads(parsed_question_json)
      parsed_q = models.ParsedQuestion(**parsed_data)
    except Exception as e:
      return f"Error: Invalid JSON in parsed_question_json: {str(e)}"

    # Step 2 & 3: Generate and execute query with retry loop
    global _QUERY_GEN_AGENT
    if not _QUERY_GEN_AGENT:
      _QUERY_GEN_AGENT = llm_agent.Agent(
          name="query_generator",
          model=env.GEMINI_MODEL_VERSION,
          instruction=agent_instructions.QUERY_GENERATOR_INSTRUCTION,
      )
    generator = query_agent.QueryGenerator(_QUERY_GEN_AGENT)
    executor = bq_executor.BigQueryExecutor()

    error_msg = ""
    sql = ""
    for attempt in range(3):
      try:
        sql = await generator.generate(parsed_q, error_content=error_msg)
        result = executor.execute(sql)

        if not result.rows:
          error_msg = f"Zero rows returned for the generated query. SQL: {sql}."
          logging.info(
              "Zero rows returned for %s in attempt %d. Full error: %s",
              parsed_q.app_id or parsed_q.app_name,
              attempt + 1,
              error_msg,
          )
          if attempt == 2:
            return (
                "No metrics rows found for query filtered by"
                f" {parsed_q.app_id or parsed_q.app_name}."
            )
          continue

        # Save Result as Artifact
        safe_app_name = (
            (parsed_q.app_name or parsed_q.app_id or "unknown")
            .replace(" ", "_")
            .replace(".", "_")
        )
        artifact_id = f"query_result_for_{safe_app_name}_{uuid.uuid4().hex[:8]}"
        if "ads_in_memory_artifacts" not in tool_context.state:
          tool_context.state["ads_in_memory_artifacts"] = {}
        tool_context.state["ads_in_memory_artifacts"][artifact_id] = {
            "text": result.model_dump_json(),
            "mime_type": "application/json",
        }

        # Update Session Memory (Reference Artifact)
        if "ads_tool_memory" not in tool_context.state:
          tool_context.state["ads_tool_memory"] = {"history": []}

        tool_context.state["ads_tool_memory"]["history"].append({
            "question": question,
            "role": role,
            "sql": sql,
            "artifact_id": artifact_id,
            "summary": (
                f"Fetched {len(result.rows)} rows with columns:"
                f" {result.columns}"
            ),
        })

        return (
            f"Successfully executed SQL query and fetched {len(result.rows)}"
            f" rows.\nSQL: {sql}\nArtifact ID: {artifact_id}\n\nYou MUST now"
            " use 'ads_analysis_tool' to get insights using this Artifact ID."
        )
      except Exception as e:
        error_msg = str(e)
        logging.warning(
            "Attempt %d failed with error: %s",
            attempt + 1,
            error_msg,
        )

        # Schema related errors
        if "Unrecognized name" in error_msg or "notFound" in error_msg:
          table_name = None
          for ds in data_configs.SUPPORTED_DATASOURCES:
            if ds.table_name in sql:
              table_name = ds.table_name
              break

          if table_name:
            actual_schema = (
                await describe_data_source_tool.describe_data_source(table_name)
            )
            error_msg = (
                f"BigQuery Error: {error_msg}\n\nDEBUG INFO: The CURRENT ground-truth"
                f" schema for '{table_name}' is:\n{actual_schema}\nPlease"
                " rewrite your SQL using ONLY the columns listed above."
            )

        if attempt == 2:
          return (
              "Failed to execute query after 3 attempts. This is likely due to"
              " a persistent schema mismatch or complex query error.\nLast"
              f" attempted SQL: {sql}\nLast Error: {error_msg}\nPlease try"
              " rephrasing your question or checking the available data"
              " sources."
          )
      except Exception as e:  # pylint: disable=broad-except
        logging.exception(
            "Unexpected error during query generation/execution: %s", e
        )
        return (
            "An unexpected internal error occurred during query generation.\n"
            f"Error Details: {str(e)}"
        )

    return f"Failed to generate valid SQL. Last attempted SQL: {sql}"
  except Exception as e:  # pylint: disable=broad-except
    logging.exception("Error in ads_query_tool: %s", e)
    return (
        f"Error during tool execution: {str(e)}\n"
        f"Stack Trace: {traceback.format_exc()}"
    )
