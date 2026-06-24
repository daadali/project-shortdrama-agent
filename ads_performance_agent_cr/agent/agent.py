"""Root agent for the ads performance agent (Cloud Run version)."""

from google.adk.agents import llm_agent
import env
import pathlib

from google.adk.skills import load_skill_from_dir
from google.adk.tools import skill_toolset

from prompts import agent_instructions
from tools import ads_analysis_tool
from tools import ads_query_tool
from tools import ads_template_query_tool
from tools import describe_data_source_tool
from tools import list_supported_data_sources_tool
from tools import app_lookup_tool
from tools import trend_workflow_tool
from tools import trend_deep_dive_tool
from tools import app_performance_workflow_tool
from tools import duration_workflow_tool
from tools import export_report_tool
from tools import list_iaa_apps_tool
import parser_agent
import query_agent
import visualization_planner_agent
import analysis_agent


def root_agent() -> llm_agent.Agent:
  parser_agent_inst = llm_agent.Agent(
      name="parser",
      model=env.GEMINI_MODEL_VERSION,
      instruction=agent_instructions.PARSER_INSTRUCTION,
      tools=[app_lookup_tool.app_lookup_tool],
  )
  


  planner_agent_inst = llm_agent.Agent(
      name="planner",
      model=env.GEMINI_MODEL_VERSION,
      instruction=visualization_planner_agent.PLANNER_INSTRUCTION,
  )
  
  analyzer_agent_inst = llm_agent.Agent(
      name="analyzer",
      model=env.GEMINI_MODEL_VERSION,
      instruction=analysis_agent.ANALYSIS_AGENT_INSTRUCTION,
  )

  trend_workflow_skill = load_skill_from_dir(
      pathlib.Path(__file__).parent / "skills" / "trend-workflow-skill"
  )
  print(f"Loaded skill: {trend_workflow_skill.name}", flush=True)

  app_performance_skill = load_skill_from_dir(
      pathlib.Path(__file__).parent / "skills" / "app-performance-skill"
  )
  print(f"Loaded skill: {app_performance_skill.name}", flush=True)

  duration_workflow_skill = load_skill_from_dir(
      pathlib.Path(__file__).parent / "skills" / "duration-workflow-skill"
  )
  print(f"Loaded skill: {duration_workflow_skill.name}", flush=True)

  export_report_skill = load_skill_from_dir(
      pathlib.Path(__file__).parent / "skills" / "export-report-skill"
  )
  print(f"Loaded skill: {export_report_skill.name}", flush=True)

  my_skill_toolset = skill_toolset.SkillToolset(
      skills=[trend_workflow_skill, app_performance_skill, duration_workflow_skill, export_report_skill],
      additional_tools=[
          ads_template_query_tool.ads_template_query_tool,
          ads_query_tool.ads_query_tool,
          ads_analysis_tool.ads_analysis_tool,
          describe_data_source_tool.describe_data_source,
          list_supported_data_sources_tool.list_supported_data_sources,
          trend_workflow_tool.trend_workflow_tool,
          trend_deep_dive_tool.trend_deep_dive_tool,
          app_lookup_tool.app_lookup_tool,
          export_report_tool.export_report_tool,
          list_iaa_apps_tool.list_iaa_apps,
      ],
  )

  return llm_agent.Agent(
      model=env.GEMINI_MODEL_VERSION,
      name="my_agent",
      instruction=agent_instructions.ROOT_AGENT_INSTRUCTIONS,
      tools=[
          my_skill_toolset,
          ads_template_query_tool.ads_template_query_tool,
          ads_query_tool.ads_query_tool,
          ads_analysis_tool.ads_analysis_tool,
          describe_data_source_tool.describe_data_source,
          list_supported_data_sources_tool.list_supported_data_sources,
          trend_workflow_tool.trend_workflow_tool,
          trend_deep_dive_tool.trend_deep_dive_tool,
          app_performance_workflow_tool.app_performance_workflow_tool,
          duration_workflow_tool.duration_workflow_tool,
          app_lookup_tool.app_lookup_tool,
          export_report_tool.export_report_tool,
          list_iaa_apps_tool.list_iaa_apps,
      ],
      sub_agents=[parser_agent_inst, planner_agent_inst, analyzer_agent_inst],
  )

