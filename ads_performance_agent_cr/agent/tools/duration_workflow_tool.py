"""Tool for executing a generic breakdown performance analysis workflow."""

import json
import logging
import uuid
from typing import Optional, Union, List

from google.adk.agents import llm_agent
from google.cloud import bigquery
import bq_executor
import analysis_agent
from sql_templates.templates import TEMPLATES
from . import utils

_analyst = None

async def duration_workflow_tool(
    pillars: Union[str, List[str]] = "duration",
    app_ids: Optional[Union[str, List[str]]] = None,
    countries: Optional[Union[str, List[str]]] = None,
    tool_context = None,
) -> str:
    """Executes a workflow for generic performance breakdown analysis.
    
    1. Fetches performance data broken down by requested pillars.
    2. Calls analysis agent to generate insights.
    3. Returns data and insights in JSON format.
    
    Args:
        pillars: Pillar or list of pillars to break down by (e.g., 'duration', 'country', 'theme').
                 Can be a comma-separated string or a list.
        app_ids: Optional app ID or list of app IDs to filter by.
        countries: Optional country or list of countries to filter by.
        tool_context: Tool context (automatically provided).
    """
    print(f"\n[TOOL CALL] duration_workflow_tool: pillars='{pillars}', app_ids='{app_ids}', countries='{countries}'", flush=True)
    
    def process_list_param(value):
        if value is None:
            return []
        elif isinstance(value, str):
            if value.strip().lower() in ('none', 'null', ''):
                return []
            return [v.strip() for v in value.split(",") if v.strip()]
        elif not isinstance(value, list):
            return [value]
        return value

    resolved_pillars = process_list_param(pillars)
    resolved_app_ids = process_list_param(app_ids)
    resolved_countries = process_list_param(countries)

    executor = bq_executor.BigQueryExecutor()
    
    template_name = "generic_breakdown_performance"
    if template_name not in TEMPLATES:
        return f"Error: Template '{template_name}' not found."
        
    template = TEMPLATES[template_name]
    sql = template["sql"]
    
    PRESETS = {
        "duration": {
            "select": """CASE 
                    WHEN video_length <= 10000 THEN '1-10s'
                    WHEN video_length <= 20000 THEN '10-20s'
                    WHEN video_length <= 30000 THEN '20-30s'
                    WHEN video_length <= 40000 THEN '30-40s'
                    WHEN video_length <= 50000 THEN '40-50s'
                    WHEN video_length <= 60000 THEN '50-60s'
                    WHEN video_length <= 120000 THEN '1-2m'
                    WHEN video_length <= 180000 THEN '2-3m'
                    WHEN video_length <= 240000 THEN '3-4m'
                    WHEN video_length <= 300000 THEN '4-5m'
                    WHEN video_length <= 360000 THEN '5-6m'
                    WHEN video_length <= 420000 THEN '6-7m'
                    WHEN video_length <= 480000 THEN '7-8m'
                    WHEN video_length <= 540000 THEN '8-9m'
                    WHEN video_length <= 600000 THEN '9-10m'
                    ELSE '>10m'
                  END as duration_bucket""",
            "group_by": "duration_bucket",
            "order_by": "duration_bucket",
            "filter": "video_length IS NOT NULL"
        },
        "country": {
            "select": "country",
            "group_by": "country",
            "order_by": "country",
            "filter": "country IS NOT NULL"
        },
        "theme": {
            "select": "theme_genre",
            "group_by": "theme_genre",
            "order_by": "theme_genre",
            "filter": "theme_genre IS NOT NULL"
        }
    }
    
    select_parts = []
    group_by_parts = []
    order_by_parts = []
    filter_parts = []
    
    for pillar in resolved_pillars:
        if pillar in PRESETS:
            p = PRESETS[pillar]
            select_parts.append(p["select"])
            group_by_parts.append(p["group_by"])
            order_by_parts.append(p["order_by"])
            filter_parts.append(p["filter"])
        else:
            # Assume it's a raw column name
            select_parts.append(pillar)
            group_by_parts.append(pillar)
            order_by_parts.append(pillar)
            filter_parts.append(f"{pillar} IS NOT NULL")
            
    if not select_parts:
        return "Error: No valid pillars specified."
        
    select_exprs = ", ".join(select_parts)
    group_by_exprs = ", ".join(group_by_parts)
    order_by_exprs = ", ".join(order_by_parts)
    filter_condition = " AND ".join(filter_parts) if filter_parts else "TRUE"
    
    sql = sql.format(
        select_exprs=select_exprs,
        filter_condition=filter_condition,
        group_by_exprs=group_by_exprs,
        order_by_exprs=order_by_exprs
    )
    
    bq_params = [
        bigquery.ArrayQueryParameter("app_ids", "STRING", resolved_app_ids),
        bigquery.ArrayQueryParameter("countries", "STRING", resolved_countries)
    ]
    
    try:
        print(f"Executing generic breakdown query...", flush=True)
        print(f"SQL: {sql}", flush=True)
        
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["duration_status"] = "Executing BigQuery query..."
            
        result = executor.execute(sql, parameters=bq_params)
        
        if not result.rows:
            if tool_context and hasattr(tool_context, 'state'):
                tool_context.state["duration_status"] = None
            return "Query executed successfully but returned 0 rows."
            
        # Process rows into a structured format for the agent and UI
        bucket_order = [
            '1-10s', '10-20s', '20-30s', '30-40s', '40-50s', '50-60s',
            '1-2m', '2-3m', '3-4m', '4-5m', '5-6m', '6-7m', '7-8m', '8-9m', '9-10m',
            '>10m'
        ]
        
        if len(resolved_pillars) == 1 and resolved_pillars[0] == "duration":
            # Create a map for quick lookup
            result_map = {}
            for row in result.rows:
                result_map[str(row[0])] = row
                
            data_list = []
            for bucket in bucket_order:
                if bucket in result_map:
                    row = result_map[bucket]
                    data_list.append({
                        "duration_bucket": bucket,
                        "video_count": int(row[1]),
                        "total_cost": float(row[2]) if row[2] is not None else 0.0,
                        "total_installs": int(row[3]) if row[3] is not None else 0,
                        "avg_ipm": float(row[4]) if row[4] is not None else 0.0,
                        "roi": float(row[5]) if row[5] is not None else 0.0
                    })
                else:
                    data_list.append({
                        "duration_bucket": bucket,
                        "video_count": 0,
                        "total_cost": 0.0,
                        "total_installs": 0,
                        "avg_ipm": 0.0,
                        "roi": 0.0
                    })
        else:
            # Fallback to dynamic columns processing
            data_list = []
            for row in result.rows:
                item = {}
                for i, pillar in enumerate(resolved_pillars):
                    key = "duration_bucket" if pillar == "duration" else pillar
                    item[key] = str(row[i])
                offset = len(resolved_pillars)
                item["video_count"] = int(row[offset])
                item["total_cost"] = float(row[offset+1]) if row[offset+1] is not None else 0.0
                item["total_installs"] = int(row[offset+2]) if row[offset+2] is not None else 0
                item["avg_ipm"] = float(row[offset+3]) if row[offset+3] is not None else 0.0
                item["roi"] = float(row[offset+4]) if row[offset+4] is not None else 0.0
                data_list.append(item)
            
        # Save Result as Artifact
        artifact_id = f"breakdown_result_{uuid.uuid4().hex[:8]}"
        if "ads_in_memory_artifacts" not in tool_context.state:
            tool_context.state["ads_in_memory_artifacts"] = {}
        tool_context.state["ads_in_memory_artifacts"][artifact_id] = {
            "text": json.dumps(data_list),
            "mime_type": "application/json",
        }
        
        # Step 2: Analysis
        global _analyst
        if _analyst is None:
            model_name = utils.create_model()
            _analyst = analysis_agent.AnalysisAgent(
                llm_agent.Agent(
                    name="analyst",
                    model=model_name,
                    instruction=analysis_agent.ANALYSIS_AGENT_INSTRUCTION,
                )
            )
        analyst = _analyst
        
        question = (
            f"Provide strategic insights for performance breakdown by {pillars} based on the provided data. "
            "Analyze which segments perform best in terms of IPM and ROI, and provide recommendations for creative production."
        )
        
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["duration_status"] = "Generating AI insights with Gemini..."
            
        analysis = None
        try:
            analysis = await analyst.analyze(question, data_list)
        except Exception as e:
            logging.exception("Analysis failed in breakdown workflow: %s", e)
            
        response_data = {
            "type": "duration_analysis", # Keep type to avoid breaking frontend
            "data": data_list,
            "ui_insights": analysis.ui_insights if analysis and hasattr(analysis, 'ui_insights') else [],
            "detailed_analysis": analysis.detailed_analysis if analysis and hasattr(analysis, 'detailed_analysis') else "Failed to generate analysis.",
            "artifact_id": artifact_id,
            "pillars": resolved_pillars
        }
        
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["duration_status"] = None
            
        return json.dumps(response_data)
        
    except Exception as e:
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["duration_status"] = None
        logging.exception("Error in duration_workflow_tool: %s", e)
        return f"Error during execution: {str(e)}"
