"""Tool for executing BigQuery ads performance queries using templates."""

import json
import logging
import traceback
import uuid

from google.cloud import bigquery
import bq_executor
from sql_templates.templates import TEMPLATES


async def ads_template_query_tool(
    template_name: str,
    params_json: str = "{}",
    tool_context = None,
) -> str:
  """Executes a pre-defined SQL template with parameters provided as a JSON string.

  Args:
    template_name: The name of the template to use (e.g., "app_summary_by_country").
    params_json: A JSON string containing parameters (e.g., '{"app_id": "com.xxx"}').
    tool_context: Tool context (automatically provided).

  Returns:
    A string containing the result or an error message.
  """
  print(f"\n[TOOL CALL] ads_template_query_tool: template_name='{template_name}', params_json='{params_json}'", flush=True)
  import sys
  sys.stdout.flush()
  
  try:
    params = json.loads(params_json)
  except json.JSONDecodeError as e:
    return f"Error: Invalid JSON in params_json: {str(e)}"

  if template_name not in TEMPLATES:
    return f"Error: Template '{template_name}' not found. Available templates: {list(TEMPLATES.keys())}"

  template = TEMPLATES[template_name]
  sql = template["sql"]

  supported_params = template.get("supported_params", [])
  
  # Build BigQuery query parameters
  bq_params = []
  for key in supported_params:
    value = params.get(key)
    
    if key == "limit" and value is not None:
        bq_params.append(bigquery.ScalarQueryParameter(key, "INT64", int(value)))
    elif key in ["app_ids", "countries", "video_ids"]:
        # Ensure we pass a list
        if value is None:
            value = []
        elif isinstance(value, str):
            value = [v.strip() for v in value.split(",") if v.strip()]
        elif not isinstance(value, list):
            value = [value]
        bq_params.append(bigquery.ArrayQueryParameter(key, "STRING", value))
    else:
        # We assume other params are strings for now
        bq_params.append(bigquery.ScalarQueryParameter(key, "STRING", value))

  # Handle dynamic fields if present
  dynamic_fields = template.get("dynamic_fields", [])
  if dynamic_fields:
    metric = params.get("metric")
    if not metric:
        if template_name == "weekly_campaign_trend":
            metric = "roas"
        else:
            metric = "ipm"
            
    direction = params.get("direction", "DESC") # Default to DESC
    
    # Map metrics to expressions if needed
    metric_expr = metric
    if template_name == "weekly_campaign_trend":
        if metric == "cost":
            metric_expr = "SUM(cost)"
        elif metric == "installs":
            metric_expr = "SUM(installs)"
        elif metric == "impressions":
            metric_expr = "SUM(impressions)"
        elif metric == "roas":
            metric_expr = "AVG(roas)"
    else:
        if metric == "roi":
            metric_expr = "SAFE_DIVIDE(conversion_value, cost_usd)"
        elif metric == "ctr":
            metric_expr = "SAFE_DIVIDE(clicks, impressions)"
        elif metric in ["retention_rate", "d1_retention_rate"]:
            metric_expr = "SAFE_DIVIDE(conversions, installs)"
        
    # Whitelist to prevent SQL injection
    allowed_metrics = ["cpi", "cpa", "installs", "impressions", "cost", "cost_usd", "ipm", "roi", "ctr", "roas", "conversions", "in_app_actions", "retention_rate", "d1_retention_rate"]
    if metric not in allowed_metrics:
        return f"Error: Metric '{metric}' not allowed. Allowed metrics: {allowed_metrics}"
        
    if direction.upper() not in ["ASC", "DESC"]:
        return f"Error: Direction '{direction}' not allowed. Must be ASC or DESC."
        
    sql = sql.format(metric_expr=metric_expr, direction=direction.upper())

  executor = bq_executor.BigQueryExecutor()

  try:
    result = executor.execute(sql, parameters=bq_params)

    if not result.rows:
      return f"Query executed successfully but returned 0 rows."

    # Save Result as Artifact
    artifact_id = f"query_result_{uuid.uuid4().hex[:8]}"
    if "ads_in_memory_artifacts" not in tool_context.state:
      tool_context.state["ads_in_memory_artifacts"] = {}
    tool_context.state["ads_in_memory_artifacts"][artifact_id] = {
        "text": result.model_dump_json(),
        "mime_type": "application/json",
    }

    # Update Session Memory
    if "ads_tool_memory" not in tool_context.state:
      tool_context.state["ads_tool_memory"] = {"history": []}

    tool_context.state["ads_tool_memory"]["history"].append({
        "template_name": template_name,
        "params": params,
        "artifact_id": artifact_id,
        "summary": f"Fetched {len(result.rows)} rows with columns: {result.columns}",
    })

    return (
        f"Successfully executed template '{template_name}' and fetched {len(result.rows)} rows.\n"
        f"Artifact ID: {artifact_id}\n"
        "You can now use this Artifact ID with analysis or visualization tools."
    )

  except Exception as e:
    logging.exception("Error in ads_template_query_tool: %s", e)
    return f"Error during tool execution: {str(e)}"
