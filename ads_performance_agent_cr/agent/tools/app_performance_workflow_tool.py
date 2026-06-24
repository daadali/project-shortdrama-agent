"""Tool for executing an app performance analysis workflow against baselines."""

import json
import logging
from typing import Optional

from google.adk.agents import llm_agent
import bq_executor
from google.cloud import bigquery
import env
from prompts.data_configs import IAA_APP_LIST
from .utils import parse_event_date

async def app_performance_workflow_tool(
    app_id: str | list[str],
    tool_context = None,
) -> str:
    """Executes a workflow for app performance analysis against baselines.
    
    1. Identifies the "current week" (latest week with data) for the target app(s).
    2. Fetches weekly performance for the target app(s).
    3. Fetches market average trend (excluding target apps).
    4. Fetches market best trend (highest ROAS in the target app's current week).
       Skips if the best app is the target app.
    5. If the target app is an IAA app (checked via list_iaa_apps), additionally fetches retention reports.
    6. Returns combined data in JSON format for UI rendering.
    
    Args:
        app_id: The app ID or list of app IDs to analyze.
        tool_context: Tool context (automatically provided).
    """
    print(f"\n[TOOL CALL] app_performance_workflow_tool: app_id='{app_id}'", flush=True)
    
    if isinstance(app_id, str):
        app_ids = [app_id]
    else:
        app_ids = app_id
        
    is_iaa = any(id == a["app_id"] or a["app_name"].lower() in id.lower() for a in IAA_APP_LIST for id in app_ids)
    print(f"Is IAA app detection result: {is_iaa}", flush=True)
        
    executor = bq_executor.BigQueryExecutor()
    from google.cloud import bigquery
    
    try:
        print("Step 1: Fetching target app performance...", flush=True)
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["app_performance_status"] = "Fetching target app performance..."
            
        target_sql = """
            SELECT 
              DATE_TRUNC(date, WEEK) AS week,
              MAX(app_name) AS app_name,
              AVG(roas) AS roas,
              SUM(installs) AS installs,
              SUM(cost) AS cost
            FROM `gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast`
            WHERE app_id IN UNNEST(@app_ids)
              AND date >= DATE_SUB(CURRENT_DATE(), INTERVAL 3 MONTH)
            GROUP BY week
            ORDER BY week DESC
            LIMIT 12
        """
        params_target = [bigquery.ArrayQueryParameter("app_ids", "STRING", app_ids)]
        target_result = executor.execute(target_sql, parameters=params_target)
        
        if not target_result.rows:
            if tool_context and hasattr(tool_context, 'state'):
                tool_context.state["app_performance_status"] = None
            return f"Error: No data found for app IDs: {app_ids} in the last 3 months."
            
        current_week_str = str(target_result.rows[0][0])
        print(f"Determined current week for target app(s): {current_week_str}", flush=True)
        
        print("Step 2: Finding market best app in current week...", flush=True)
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["app_performance_status"] = "Finding market best app..."
            
        best_app_lookup_sql = """
            SELECT app_id, MAX(app_name) AS app_name, AVG(roas) as roas
            FROM `gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast`
            WHERE DATE_TRUNC(date, WEEK) = CAST(@current_week AS DATE)
            GROUP BY app_id
            ORDER BY roas DESC
            LIMIT 1
        """
        params_lookup = [bigquery.ScalarQueryParameter("current_week", "STRING", current_week_str)]
        best_lookup_result = executor.execute(best_app_lookup_sql, parameters=params_lookup)
        
        best_app_id = None
        skip_market_best = False
        
        if best_lookup_result.rows:
            best_app_id = best_lookup_result.rows[0][0]
            best_app_name = best_lookup_result.rows[0][1]
            print(f"Best app in current week ({current_week_str}): {best_app_id} ({best_app_name})", flush=True)
            if best_app_id in app_ids:
                print("Target app is the best app in the current week. Skipping market best baseline.", flush=True)
                skip_market_best = True
        else:
            print(f"No data found for any app in week {current_week_str}. Skipping market best baseline.", flush=True)
            skip_market_best = True
            
        avg_sql = """
            WITH app_weekly AS (
              SELECT 
                app_id,
                DATE_TRUNC(date, WEEK) AS week,
                AVG(roas) AS roas,
                SUM(installs) AS installs,
                SUM(cost) AS cost
              FROM `gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast`
              WHERE app_id NOT IN UNNEST(@app_ids)
                AND date >= DATE_SUB(CURRENT_DATE(), INTERVAL 3 MONTH)
              GROUP BY app_id, week
            )
            SELECT 
              week,
              AVG(roas) AS roas,
              AVG(installs) AS installs,
              AVG(cost) AS cost
            FROM app_weekly
            GROUP BY week
            ORDER BY week ASC
        """
        
        import asyncio
        
        tasks = [
            asyncio.to_thread(executor.execute, avg_sql, parameters=params_target),
        ]
        
        best_task_idx = None
        if not skip_market_best and best_app_id:
            best_sql = """
                SELECT 
                  DATE_TRUNC(date, WEEK) AS week,
                  AVG(roas) AS roas,
                  SUM(installs) AS installs,
                  SUM(cost) AS cost
                FROM `gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast`
                WHERE app_id = @best_app_id
                  AND date >= DATE_SUB(CURRENT_DATE(), INTERVAL 3 MONTH)
                GROUP BY week
                ORDER BY week ASC
            """
            params_best = [bigquery.ScalarQueryParameter("best_app_id", "STRING", best_app_id)]
            tasks.append(asyncio.to_thread(executor.execute, best_sql, parameters=params_best))
            best_task_idx = len(tasks) - 1
            
        retention_task_idx = None
        if is_iaa:
            retention_sql = """
                SELECT 
                  event_date,
                  SUM(SAFE_CAST(conversions AS INT64)) AS conversions,
                  SUM(SAFE_CAST(conversion_value AS FLOAT64)) AS conversion_value,
                  SUM(SAFE_CAST(installs AS INT64)) AS installs,
                  SUM(SAFE_CAST(in_app_actions AS INT64)) AS in_app_actions,
                  SUM(SAFE_CAST(cost_usd AS FLOAT64)) / NULLIF(SUM(SAFE_CAST(installs AS INT64)), 0) AS cpi,
                  SUM(SAFE_CAST(cost_usd AS FLOAT64)) / NULLIF(SUM(SAFE_CAST(in_app_actions AS INT64)), 0) AS cpa
                FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
                WHERE app_id IN UNNEST(@app_ids)
                GROUP BY event_date
                ORDER BY event_date ASC
            """
            tasks.append(asyncio.to_thread(executor.execute, retention_sql, parameters=params_target))
            retention_task_idx = len(tasks) - 1
            
        print("Executing baseline queries in parallel...", flush=True)
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["app_performance_status"] = "Executing parallel BigQuery queries..."
            
        results = await asyncio.gather(*tasks)
        
        avg_result = results[0]
        
        best_data = {}
        if best_task_idx is not None:
            best_result = results[best_task_idx]
            
            def process_rows(rows):
                data = {}
                for row in rows:
                    week_str = str(row[0])
                    data[week_str] = {
                        "roas": float(row[1]) if row[1] is not None else 0.0,
                        "installs": int(float(row[2])) if row[2] is not None else 0,
                        "cost": float(row[3]) if row[3] is not None else 0.0,
                    }
                return data
                
            best_data = process_rows(best_result.rows)
            
        retention_data = None
        if retention_task_idx is not None:
            ret_result = results[retention_task_idx]

            e_dates = []
            convs = []
            conv_vals = []
            installs = []
            in_app_actions = []
            cpis = []
            cpas = []
            if ret_result.rows:
                for r in ret_result.rows:
                    d_val = r[0]
                    try:
                        parsed = parse_event_date(d_val)
                        d_str = parsed.strftime("%Y-%m-%d") if hasattr(parsed, "strftime") else str(parsed)
                    except Exception:
                        d_str = str(d_val)
                    e_dates.append(d_str)
                    convs.append(int(r[1]) if r[1] is not None else 0)
                    conv_vals.append(float(r[2]) if r[2] is not None else 0.0)
                    installs.append(int(float(r[3])) if r[3] is not None else 0)
                    in_app_actions.append(int(float(r[4])) if r[4] is not None else 0)
                    cpis.append(float(r[5]) if r[5] is not None else 0.0)
                    cpas.append(float(r[6]) if r[6] is not None else 0.0)
                    
            retention_data = {
                "event_dates": e_dates,
                "conversions": convs,
                "conversion_value": conv_vals,
                "installs": installs,
                "in_app_actions": in_app_actions,
                "cpi": cpis,
                "cpa": cpas
            }
            
        target_data = {}
        target_app_name = None
        if target_result.rows:
            target_app_name = str(target_result.rows[0][1])
            if target_app_name and target_app_name.lower() != 'null':
                target_app_name = target_app_name.split(':')[0].split('-')[0].strip()
            else:
                target_app_name = app_ids[0]
                
        for row in target_result.rows:
            week_str = str(row[0])
            target_data[week_str] = {
                "roas": float(row[2]) if row[2] is not None else 0.0,
                "installs": int(float(row[3])) if row[3] is not None else 0,
                "cost": float(row[4]) if row[4] is not None else 0.0,
            }
            
        def process_rows_avg(rows):
            data = {}
            for row in rows:
                week_str = str(row[0])
                data[week_str] = {
                    "roas": float(row[1]) if row[1] is not None else 0.0,
                    "installs": int(float(row[2])) if row[2] is not None else 0,
                    "cost": float(row[3]) if row[3] is not None else 0.0,
                }
            return data
            
        avg_data = process_rows_avg(avg_result.rows)
        
        best_app_name_short = None
        if not skip_market_best and 'best_app_name' in locals() and best_app_name:
            best_app_name_short = best_app_name.split(':')[0].split('-')[0].strip()
            
        all_weeks = sorted(list(set(target_data.keys()) | set(avg_data.keys()) | set(best_data.keys())))
        
        time_series_data = {
            "weeks": all_weeks,
            "target_app": {
                "roas": [target_data.get(w, {}).get("roas", 0.0) for w in all_weeks],
                "installs": [target_data.get(w, {}).get("installs", 0) for w in all_weeks],
                "cost": [target_data.get(w, {}).get("cost", 0.0) for w in all_weeks],
            },
            "market_average": {
                "roas": [avg_data.get(w, {}).get("roas", 0.0) for w in all_weeks],
                "installs": [avg_data.get(w, {}).get("installs", 0) for w in all_weeks],
                "cost": [avg_data.get(w, {}).get("cost", 0.0) for w in all_weeks],
            }
        }
        
        if not skip_market_best:
            time_series_data["market_best"] = {
                "roas": [best_data.get(w, {}).get("roas", 0.0) for w in all_weeks],
                "installs": [best_data.get(w, {}).get("installs", 0) for w in all_weeks],
                "cost": [best_data.get(w, {}).get("cost", 0.0) for w in all_weeks],
            }
            
        print("Generating AI insights with Gemini...", flush=True)
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["app_performance_status"] = "Generating AI insights..."
            
        import analysis_agent
        from . import utils
        
        model_name = utils.create_model()
        analyst = analysis_agent.AnalysisAgent(
            llm_agent.Agent(
                name="analyst",
                model=model_name,
                instruction=analysis_agent.ANALYSIS_AGENT_INSTRUCTION,
            )
        )
        
        question = f"Provide strategic insights for the app performance of {target_app_name or app_ids[0]} compared to market average and best app."
        if retention_data:
            question += f" Additionally, run a brief analysis of the following IAA D1 retention report data (conversions and conversion value over event dates): {json.dumps(retention_data)}."
        question += " Generate concise bullet points for UI and detailed analysis for chat."
        
        ui_insights = []
        detailed_analysis = ""
        try:
            analysis = await analyst.analyze(question, time_series_data)
            ui_insights = analysis.ui_insights if hasattr(analysis, 'ui_insights') else []
            detailed_analysis = analysis.detailed_analysis if hasattr(analysis, 'detailed_analysis') else ""
        except Exception as e:
            logging.exception("Analysis failed in app performance workflow: %s", e)
            detailed_analysis = "Failed to generate insights due to a model error."
            
        response_data = {
            "type": "app_performance_analysis",
            "is_iaa": is_iaa,
            "retention_data": retention_data,
            "app_id": app_ids if len(app_ids) > 1 else app_ids[0],
            "target_app_name": target_app_name,
            "best_app_name": best_app_name_short,
            "time_series_data": time_series_data,
            "ui_insights": ui_insights,
            "detailed_analysis": detailed_analysis
        }
        
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["app_performance_status"] = None
            
        return json.dumps(response_data)
        
    except Exception as e:
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["app_performance_status"] = None
        logging.exception("Error in app_performance_workflow_tool: %s", e)
        return f"Error during execution: {str(e)}"
