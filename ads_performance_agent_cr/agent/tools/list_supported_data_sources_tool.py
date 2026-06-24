"""Tool to list supported data sources."""

from google.adk.agents import llm_agent

from prompts import data_configs


async def list_supported_data_sources() -> str:
  """Lists the available ads performance data categories and summaries.

  Use this if the user's question is vague or if you need to know which
  data sources are available to answer the query.

  Returns:
    A string representing the available data sources.
  """
  sources_str = "Support Data Sources:\n"
  for ds in data_configs.SUPPORTED_DATASOURCES:
    sources_str += f"- Category: {ds.app_category}\n  Summary: {ds.summary}\n"
  return sources_str
