"""Tool to describe data sources using BigQuery."""

from google.adk.agents import llm_agent

import bq_executor
from prompts import data_configs


async def describe_data_source(
    table_name: str
) -> str:
  """Retrieves the schema for a specific data source table.

  Args:
    table_name: The internal name of the table to describe (e.g.,
      'huasunsx.fake_shortdrama_ads_data').

  Returns:
    A string representing the table schema or an error message.
  """
  # Only allow supported tables to prevent resource waste/hallucination.
  supported_tables = [
      ds.table_name for ds in data_configs.SUPPORTED_DATASOURCES
  ]
  if table_name not in supported_tables:
    return (
        f"Error: Table '{table_name}' is not supported. Use"
        " 'list_supported_data_sources' to see available data sources."
    )

  executor = bq_executor.BigQueryExecutor()
  try:
    # BigQuery uses INFORMATION_SCHEMA to show schema
    parts = table_name.split(".")
    if len(parts) == 2:
      dataset, table = parts
      sql = (
          "SELECT column_name, data_type FROM"
          f" `{dataset}.INFORMATION_SCHEMA.COLUMNS` WHERE table_name ="
          f" '{table}'"
      )
    elif len(parts) == 3:
      project, dataset, table = parts
      sql = (
          "SELECT column_name, data_type FROM"
          f" `{project}.{dataset}.INFORMATION_SCHEMA.COLUMNS` WHERE table_name"
          f" = '{table}'"
      )
    else:
      return (
          f"Error: Table name '{table_name}' must be in format 'dataset.table'"
          " or 'project.dataset.table'"
      )

    result = executor.execute(sql)
    if not result.rows:
      return (
          f"Table {table_name} exists but returned no schema info from"
          " INFORMATION_SCHEMA."
      )

    schema_str = f"Schema for table {table_name}:\n"
    for row in result.rows:
      # Result columns are column_name, data_type
      if len(row) >= 2:
        schema_str += f"- {row[0]} ({row[1]})\n"
      else:
        schema_str += f"- {' '.join(row)}\n"
    return schema_str
  except Exception as e:
    return f"Error describing table {table_name}: {str(e)}"
