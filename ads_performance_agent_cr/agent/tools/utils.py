"""Shared utilities and helpers for ads performance agent tools."""

import collections
import datetime
import math
import traceback
from typing import Optional, Union
import warnings

from absl import logging
from google.adk.agents import llm_agent
from google.adk.models import llm_request
from google.genai import types

import bq_executor
import env
import models as agent_models


def create_model():
  """Returns the model name to use."""
  return env.GEMINI_MODEL_VERSION


async def check_connectivity(model_name: str) -> tuple[bool, str]:
  """Checks if the LLM is reachable.

  Simplified for public version.
  """
  # In a real Cloud Run app, you would use the google-genai SDK to check this.
  # For now, we'll just assume it's OK or let the framework handle failures.
  return True, ""


async def fetch_available_apps(
    table_name: str, tool_context: Optional[llm_agent.ToolContext] = None
) -> list[dict[str, str]]:
  """Fetches available app_id and app_name from a table, with caching."""
  if tool_context and "app_cache" in tool_context.state:
    if table_name in tool_context.state["app_cache"]:
      logging.info("Returning cached apps for %s", table_name)
      return tool_context.state["app_cache"][table_name]

  executor = bq_executor.BigQueryExecutor()
  try:
    # BigQuery syntax might require backticks for table names with dots
    result = executor.execute(
        f"SELECT DISTINCT app_id, app_name FROM `{table_name}` LIMIT 100"
    )
    apps = []
    for row in result.rows:
      if len(row) >= 2:
        apps.append({"app_id": row[0], "app_name": row[1]})

    if tool_context:
      if "app_cache" not in tool_context.state:
        tool_context.state["app_cache"] = {}
      tool_context.state["app_cache"][table_name] = apps

    return apps
  except Exception as e:
    logging.warning("Could not fetch available apps from %s: %s", table_name, e)
    return []


async def find_closest_app_match(
    user_app_name: str, available_apps: list[dict[str, str]], model_name: str
) -> Optional[Union[dict[str, str], list[dict[str, str]]]]:
  """Uses LLM to find the best matching app name from a list."""
  if not available_apps:
    return None

  apps_str = "\n".join(
      [f"- {a['app_name']} (ID: {a['app_id']})" for a in available_apps]
  )
  prompt = (
      f"The user is looking for an app named: '{user_app_name}'\nThe available"
      f" apps in the database are:\n{apps_str}\n\nIdentify the app that most"
      " likely matches the user's intent. If there is a clear match (e.g.,"
      " spelling difference, spacing), return ONLY the valid app_name. If"
      " there are multiple possibilities or no clear match, return"
      " 'AMBIGUOUS: candidate_name_1, candidate_name_2' with a comma separated"
      " list of candidates."
  )

  # Note: This assumes we can use the model name to call generate_content directly
  # or we need to instantiate a client. For simplicity in this port, we assume
  # the agent framework handled this or we would use the public google-genai SDK here.
  # This is a placeholder for that logic.
  logging.warning("find_closest_app_match is a placeholder in this public port.")
  return None


def format_as_markdown_table(
    result: agent_models.QueryResult, limit: int = 20
) -> str:
  """Formats a QueryResult as a GitHub-flavored Markdown table."""
  if not result.columns or not result.rows:
    return "No data available."

  header = "| " + " | ".join(result.columns) + " |"
  separator = "| " + " | ".join(["---"] * len(result.columns)) + " |"

  display_rows = result.rows[:limit]
  body = "\n".join(
      ["| " + " | ".join([str(v) for v in row]) + " |" for row in display_rows]
  )

  table = f"{header}\n{separator}\n{body}"
  if len(result.rows) > limit:
    table += f"\n\n*Showing first {limit} of {len(result.rows)} rows.*"

  return table


def parse_date(date_str: str) -> datetime.datetime:
  """Parses a date string in YYYY-MM-DD or YYYYMMDD format."""
  for fmt in ("%Y-%m-%d", "%Y%m%d"):
    try:
      return datetime.datetime.strptime(date_str, fmt)
    except ValueError:
      continue
  raise ValueError(f"Time data '{date_str}' does not match supported formats.")


def aggregate_by_time(
    result: agent_models.QueryResult,
    granularity: str = "week",
    target_rows: Optional[int] = None,
) -> agent_models.QueryResult:
  """Aggregates daily data to weekly, monthly, or fixed-size buckets."""
  date_idx = -1
  for i, col in enumerate(result.columns):
    if col.lower() in ("date", "day"):
      date_idx = i
      break

  if date_idx == -1:
    return result

  sums = {"cost", "installs", "total_cost", "total_installs", "video_count"}
  avgs = {"cpi", "average_cpi", "roas"}

  aggregated_data = collections.defaultdict(lambda: [0.0] * len(result.columns))
  counts = collections.defaultdict(lambda: [0] * len(result.columns))

  try:
    sorted_rows = sorted(result.rows, key=lambda x: x[date_idx])
  except Exception:
    sorted_rows = result.rows

  try:
    if target_rows and len(sorted_rows) > target_rows:
      bucket_size = math.ceil(len(sorted_rows) / target_rows)
      for i, row in enumerate(sorted_rows):
        bucket_id = i // bucket_size
        bucket_label = sorted_rows[bucket_id * bucket_size][date_idx]

        for j, val in enumerate(row):
          if j == date_idx:
            continue
          try:
            fval = float(val)
            aggregated_data[bucket_label][j] += fval
            counts[bucket_label][j] += 1
          except ValueError:
            if counts[bucket_label][j] == 0:
              aggregated_data[bucket_label][j] = val
    else:
      for row in sorted_rows:
        try:
          dt = parse_date(row[date_idx])
          if granularity == "week":
            bucket = (
                dt - datetime.timedelta(days=(dt.weekday() + 1) % 7)
            ).strftime("%Y-%m-%d")
          elif granularity == "month":
            bucket = dt.replace(day=1).strftime("%Y-%m-%d")
          else:
            bucket = row[date_idx]
        except ValueError:
          logging.warning("Skipping row with invalid date: %s", row[date_idx])
          continue

        for i, val in enumerate(row):
          if i == date_idx:
            continue
          try:
            fval = float(val)
            aggregated_data[bucket][i] += fval
            counts[bucket][i] += 1
          except ValueError:
            if counts[bucket][i] == 0:
              aggregated_data[bucket][i] = val

    sorted_buckets = sorted(aggregated_data.keys())
    new_rows = []
    for bucket in sorted_buckets:
      row = []
      for i in range(len(result.columns)):
        if i == date_idx:
          row.append(bucket)
          continue

        col_name = result.columns[i].lower()
        val = aggregated_data[bucket][i]

        if col_name in sums:
          row.append(str(round(val, 2)))
        elif col_name in avgs and counts[bucket][i] > 0:
          row.append(str(round(val / counts[bucket][i], 4)))
        else:
          row.append(str(val))
      new_rows.append(row)

    return agent_models.QueryResult(columns=result.columns, rows=new_rows)

  except Exception as e:
    logging.error("Failed to aggregate data: %s", e)
    return result


def rank_and_sample(
    result: agent_models.QueryResult, max_rows: int = 1000
) -> agent_models.QueryResult:
  """Ranks by a primary metric and keeps top N, grouping others."""
  if len(result.rows) <= max_rows:
    return result

  priority_cols = [
      "installs",
      "cost_usd",
      "total_installs",
      "cost",
      "video_count",
  ]
  sort_idx = -1
  for p_col in priority_cols:
    for i, col in enumerate(result.columns):
      if p_col in col.lower():
        sort_idx = i
        break
    if sort_idx != -1:
      break

  if sort_idx == -1:
    for i, row in enumerate(result.rows):
      for j, val in enumerate(row):
        try:
          float(val)
          sort_idx = j
          break
        except ValueError:
          continue
      if sort_idx != -1:
        break

  if sort_idx == -1:
    return agent_models.QueryResult(
        columns=result.columns, rows=result.rows[:max_rows]
    )

  try:
    sorted_rows = sorted(
        result.rows, key=lambda x: float(x[sort_idx]), reverse=True
    )
    top_rows = sorted_rows[: max_rows - 1]
    other_rows = sorted_rows[max_rows - 1 :]

    others_row = ["Others (Aggregated)"] * len(result.columns)
    sums = {"cost", "installs", "total_cost", "total_installs", "video_count"}
    avgs = {"cpi", "average_cpi", "roas"}

    numeric_sums = [0.0] * len(result.columns)
    numeric_counts = [0] * len(result.columns)

    for row in other_rows:
      for i, val in enumerate(row):
        try:
          fval = float(val)
          numeric_sums[i] += fval
          numeric_counts[i] += 1
        except ValueError:
          pass

    for i in range(len(result.columns)):
      col_name = result.columns[i].lower()
      if col_name in sums:
        others_row[i] = str(round(numeric_sums[i], 2))
      elif col_name in avgs and numeric_counts[i] > 0:
        others_row[i] = str(round(numeric_sums[i] / numeric_counts[i], 4))
      elif i == sort_idx:
        others_row[i] = str(round(numeric_sums[i], 2))

    top_rows.append(others_row)
    logging.info("Ranked and sampled down to %d rows", len(top_rows))
    return agent_models.QueryResult(columns=result.columns, rows=top_rows)

  except Exception as e:
    logging.error("Failed to rank and sample: %s", e)
    return agent_models.QueryResult(
        columns=result.columns, rows=result.rows[:max_rows]
    )


def reduce_dataset_size(
    result: agent_models.QueryResult, max_rows: int = 1000
) -> agent_models.QueryResult:
  """Tiered data reduction pipeline to prevent token limit errors."""
  orig_len = len(result.rows)
  if orig_len <= max_rows:
    return result

  date_present = any(col.lower() in ("date", "day") for col in result.columns)

  if date_present:
    result = aggregate_by_time(result, granularity="week")
    if len(result.rows) <= max_rows:
      logging.info(
          "Reduced via Weekly Aggregation: %d -> %d", orig_len, len(result.rows)
      )
      return result

    mid_len = len(result.rows)
    result = aggregate_by_time(result, granularity="month")
    if len(result.rows) <= max_rows:
      logging.info(
          "Reduced via Monthly Aggregation: %d -> %d",
          orig_len,
          len(result.rows),
      )
      return result

    result = aggregate_by_time(result, target_rows=max_rows)
    logging.info(
        "Reduced via Fixed Bucket Aggregation: %d -> %d",
        orig_len,
        len(result.rows),
    )
    return result

  result = rank_and_sample(result, max_rows=max_rows)
  logging.info(
      "Reduced via Ranking & Sampling: %d -> %d", orig_len, len(result.rows)
  )
  return result


def auto_aggregate(
    result: agent_models.QueryResult,
) -> Optional[agent_models.QueryResult]:
  """Automatically aggregates metrics by keeping macro dimensions and dropping micro ones."""
  if not result.columns or not result.rows:
    return None

  sums = {"cost", "cost_usd", "installs", "total_installs", "video_count"}
  avgs = {"cpi", "average_cpi", "roas", "ipm"}

  micro_dims = {
      "campaign_id",
      "campaign_name",
      "campaign",
      "ad_group_id",
      "ad_group",
      "youtube_video_id",
      "external_video_id",
      "creative_id",
      "asset_id",
  }

  macro_indices = []
  metric_indices = []
  metric_types = []

  dropped_any = False

  for i, col in enumerate(result.columns):
    c_lower = col.lower()
    if c_lower in sums:
      metric_indices.append(i)
      metric_types.append("sum")
    elif c_lower in avgs:
      metric_indices.append(i)
      metric_types.append("avg")
    elif c_lower in micro_dims:
      dropped_any = True
    else:
      macro_indices.append(i)

  if not dropped_any or not metric_indices:
    return None

  aggregated_data = collections.defaultdict(lambda: [0.0] * len(metric_indices))
  counts = collections.defaultdict(lambda: [0] * len(metric_indices))

  for row in result.rows:
    key = tuple((row[i] if i < len(row) else "") for i in macro_indices)
    for m_idx, row_idx in enumerate(metric_indices):
      if row_idx < len(row):
        try:
          fval = float(row[row_idx])
          aggregated_data[key][m_idx] += fval
          counts[key][m_idx] += 1
        except ValueError:
          pass

  new_columns = [result.columns[i] for i in macro_indices] + [
      result.columns[i] for i in metric_indices
  ]
  new_rows = []
  for key, m_vals in aggregated_data.items():
    new_row = list(key)
    for j, val in enumerate(m_vals):
      if metric_types[j] == "sum":
        new_row.append(str(round(val, 2)))
      else:
        if counts[key][j] > 0:
          new_row.append(str(round(val / counts[key][j], 4)))
        else:
          new_row.append("0.0")
    new_rows.append(new_row)

  date_idx = -1
  for i, col in enumerate(new_columns):
    if col.lower() in ("date", "day", "year_month"):
      date_idx = i
      break
  if date_idx != -1:
    new_rows.sort(key=lambda x: x[date_idx])

  return agent_models.QueryResult(columns=new_columns, rows=new_rows)


def parse_event_date(val: Union[datetime.datetime, datetime.date, str, int]) -> Optional[datetime.date]:
  """Robustly parses date objects, standard date strings, or Excel date serial numbers."""
  if isinstance(val, (datetime.datetime, datetime.date)):
    return val if isinstance(val, datetime.date) and not isinstance(val, datetime.datetime) else val.date()
  val_str = str(val).strip()
  for fmt in ("%Y-%m-%d", "%Y%m%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
    try:
      return datetime.datetime.strptime(val_str, fmt).date()
    except ValueError:
      continue
  try:
    days = int(val_str)
    if 30000 < days < 100000:
      return (datetime.datetime(1899, 12, 30) + datetime.timedelta(days=days)).date()
  except ValueError:
    pass
  return None
