"""Tool for executing a strict trend analysis workflow."""

import json
import logging
import uuid
from datetime import datetime, date, timedelta
from typing import Optional
import asyncio

from google.adk.agents import llm_agent
import bq_executor
import analysis_agent
import visualizer_agent
import models as agent_models
import env
from . import utils
from .utils import parse_event_date

_analyst = None


async def trend_workflow_tool(
    country: str,
    metric: str = "ipm",
    is_iaa: bool = False,
    tool_context = None,
) -> str:
    """Executes a strict workflow for trend analysis questions.
    
    1. Fetches top themes/plot elements/settings by metric in country (from video_from_apps or video_retention if is_iaa).
    2. Calls analysis agent.
    3. Returns structured data in JSON format for UI canvas rendering.
    
    Args:
        country: The country code or name (e.g., 'US' or 'United States').
        metric: The metric to sort by (default 'ipm' for standard, 'conversions' for IAA).
        is_iaa: Whether to specifically analyze IAA app retention trends on shortdrama_video_retention_fast.
        tool_context: Tool context (automatically provided).
    """
    print(f"\n[TOOL CALL] trend_workflow_tool: country='{country}', metric='{metric}', is_iaa={is_iaa}", flush=True)
    import sys
    sys.stdout.flush()
    
    country_mapping = {
        "US": "United States",
        "JP": "Japan",
        "KR": "South Korea",
        "UK": "United Kingdom",
    }
    resolved_country = country_mapping.get(country.upper(), country)
    print(f"Resolved country '{country}' to '{resolved_country}'", flush=True)
    
    allowed_metrics = ["ipm", "installs", "cost", "cpi", "roi", "conversions", "conversion_value", "in_app_actions"]
    if metric not in allowed_metrics:
        return f"Error: Metric '{metric}' not allowed. Allowed metrics: {allowed_metrics}"
        
    table_name = "gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast" if is_iaa else "gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast"
    
    executor = bq_executor.BigQueryExecutor()
    from google.cloud import bigquery
    
    # Step 1: Get Max Date
    max_date_sql = f"""
        SELECT MAX(event_date) AS max_date 
        FROM `{table_name}`
        WHERE country = @country
          AND theme_genre IS NOT NULL 
          AND theme_genre != '' 
          AND LOWER(theme_genre) != 'null'
    """
    params = [bigquery.ScalarQueryParameter("country", "STRING", resolved_country)]
    
    try:
        max_date_result = executor.execute(max_date_sql, parameters=params)
        if not max_date_result.rows or not max_date_result.rows[0][0]:
            return f"No data found for country '{country}' (resolved as '{resolved_country}')."
            
        max_date_val = max_date_result.rows[0][0]
        print(f"Max date val found: {max_date_val}", flush=True)
        
        max_dt = parse_event_date(max_date_val)
        prev_dt = max_dt - timedelta(days=7)
        
        if isinstance(max_date_val, int) or str(max_date_val).isdigit():
            cur_val = int(max_date_val)
            if len(str(max_date_val)) == 8:
                prev_val = int(prev_dt.strftime("%Y%m%d"))
            else:
                prev_val = cur_val - 7
            cur_filter_sql = f"event_date = {cur_val}"
            prev_filter_sql = f"event_date = {prev_val}"
            evt_date_str = str(cur_val)
            prev_date_str = str(prev_val)
        else:
            cur_str = max_dt.strftime("%Y-%m-%d")
            prev_str = prev_dt.strftime("%Y-%m-%d")
            cur_filter_sql = f"event_date = '{cur_str}'"
            prev_filter_sql = f"event_date = '{prev_str}'"
            evt_date_str = cur_str
            prev_date_str = prev_str
            
        print(f"Current week filter: {cur_filter_sql}", flush=True)
        print(f"Previous week filter: {prev_filter_sql}", flush=True)
        
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["trend_status"] = "Constructing BigQuery queries..."
            
        def make_query(dimension, filter_sql):
            if is_iaa:
                metrics_sql = "SUM(SAFE_CAST(conversions AS INT64)) AS m1, SUM(SAFE_CAST(conversion_value AS FLOAT64)) AS m2"
            else:
                metrics_sql = "AVG(SAFE_CAST(ipm AS FLOAT64)) AS m1, SUM(SAFE_CAST(installs AS INT64)) AS m2"
            return f"""
                WITH candidate_set AS (
                  (SELECT 
                    {dimension} as label,
                    {metrics_sql}
                  FROM `{table_name}`
                  WHERE country = @country
                    AND {dimension} IS NOT NULL AND {dimension} != '' AND LOWER({dimension}) != 'null'
                    AND {filter_sql}
                  GROUP BY {dimension}
                  ORDER BY m1 DESC
                  LIMIT 15)
                  UNION DISTINCT
                  (SELECT 
                    {dimension} as label,
                    {metrics_sql}
                  FROM `{table_name}`
                  WHERE country = @country
                    AND {dimension} IS NOT NULL AND {dimension} != '' AND LOWER({dimension}) != 'null'
                    AND {filter_sql}
                  GROUP BY {dimension}
                  ORDER BY m2 DESC
                  LIMIT 15)
                )
                SELECT * FROM candidate_set
            """
            
        theme_current_sql = make_query("theme_genre", cur_filter_sql)
        theme_prev_sql = make_query("theme_genre", prev_filter_sql)
        plot_current_sql = make_query("plot_elements", cur_filter_sql)
        plot_prev_sql = make_query("plot_elements", prev_filter_sql)
        setting_current_sql = make_query("setting", cur_filter_sql)
        setting_prev_sql = make_query("setting", prev_filter_sql)
        
        if is_iaa:
            v_metrics = "SUM(SAFE_CAST(conversions AS INT64)) AS conversions, SUM(SAFE_CAST(conversion_value AS FLOAT64)) AS conversion_value"
            sort_metric = metric if metric in ("conversions", "conversion_value") else "conversions"
        else:
            v_metrics = "AVG(SAFE_CAST(ipm AS FLOAT64)) AS ipm, SUM(SAFE_CAST(installs AS INT64)) AS installs"
            sort_metric = metric if metric in ("ipm", "installs", "cost", "cpi", "roi") else "ipm"
            
        video_sql = f"""
            SELECT 
              video_id as external_video_id,
              theme_genre,
              plot_elements,
              setting,
              {v_metrics},
              CONCAT('https://i.ytimg.com/vi_webp/', video_id, '/maxresdefault.webp') as thumbnail_url
            FROM `{table_name}`
            WHERE country = @country
              AND {cur_filter_sql}
              AND video_id IS NOT NULL AND video_id != '' AND LOWER(video_id) != 'null'
            GROUP BY video_id, theme_genre, plot_elements, setting
            ORDER BY {sort_metric} DESC
            LIMIT 5
        """
        
        print("Executing queries in parallel...", flush=True)
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["trend_status"] = "Executing parallel BigQuery queries..."
            
        tasks = [
            asyncio.to_thread(executor.execute, theme_current_sql, parameters=params),
            asyncio.to_thread(executor.execute, theme_prev_sql, parameters=params),
            asyncio.to_thread(executor.execute, plot_current_sql, parameters=params),
            asyncio.to_thread(executor.execute, plot_prev_sql, parameters=params),
            asyncio.to_thread(executor.execute, setting_current_sql, parameters=params),
            asyncio.to_thread(executor.execute, setting_prev_sql, parameters=params),
            asyncio.to_thread(executor.execute, video_sql, parameters=params),
        ]
        retention_task_idx = None
        if is_iaa:
            retention_sql = f"""
                SELECT 
                  event_date,
                  SUM(SAFE_CAST(conversions AS INT64)) AS conversions,
                  SUM(SAFE_CAST(conversion_value AS FLOAT64)) AS conversion_value,
                  SUM(SAFE_CAST(installs AS INT64)) AS installs,
                  SUM(SAFE_CAST(in_app_actions AS INT64)) AS in_app_actions,
                  SUM(SAFE_CAST(cost_usd AS FLOAT64)) / NULLIF(SUM(SAFE_CAST(installs AS INT64)), 0) AS cpi,
                  SUM(SAFE_CAST(cost_usd AS FLOAT64)) / NULLIF(SUM(SAFE_CAST(in_app_actions AS INT64)), 0) AS cpa
                FROM `{table_name}`
                WHERE country = @country
                  AND event_date IS NOT NULL
                GROUP BY event_date
                ORDER BY event_date ASC
            """
            tasks.append(asyncio.to_thread(executor.execute, retention_sql, parameters=params))
            retention_task_idx = len(tasks) - 1

        results = await asyncio.gather(*tasks)
        
        theme_cur = results[0]
        theme_prev = results[1]
        plot_cur = results[2]
        plot_prev = results[3]
        setting_cur = results[4]
        setting_prev = results[5]
        video_res = results[6]
        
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
        print("Queries completed.", flush=True)
        
        def process_dimension_data(cur_res, prev_res):
            combined = {}
            
            def safe_float(val):
                if val is None: return 0.0
                val_str = str(val).strip().lower()
                if val_str in ('none', 'null', ''): return 0.0
                try: return float(val)
                except ValueError: return 0.0
                
            def safe_int(val):
                if val is None: return 0
                val_str = str(val).strip().lower()
                if val_str in ('none', 'null', ''): return 0
                try: return int(val)
                except ValueError: return 0
                
            for row in cur_res.rows:
                label = str(row[0])
                m1 = safe_float(row[1])
                m2 = safe_float(row[2]) if is_iaa else safe_int(row[2])
                combined[label] = {"cur1": m1, "cur2": m2, "prev1": 0.0, "prev2": 0.0 if is_iaa else 0}
                
            for row in prev_res.rows:
                label = str(row[0])
                m1 = safe_float(row[1])
                m2 = safe_float(row[2]) if is_iaa else safe_int(row[2])
                if label in combined:
                    combined[label]["prev1"] = m1
                    combined[label]["prev2"] = m2
                else:
                    combined[label] = {"cur1": 0.0, "cur2": 0.0 if is_iaa else 0, "prev1": m1, "prev2": m2}
                    
            all_items = []
            for label, vals in combined.items():
                growth1 = 0.0
                if vals["prev1"] > 0:
                    growth1 = (vals["cur1"] - vals["prev1"]) / vals["prev1"] * 100
                growth2 = 0.0
                if vals["prev2"] > 0:
                    growth2 = (vals["cur2"] - vals["prev2"]) / vals["prev2"] * 100
                    
                if is_iaa:
                    all_items.append({
                        "label": label,
                        "conversions": int(vals["cur1"]),
                        "conversion_value": float(vals["cur2"]),
                        "growth_conversions": growth1,
                        "growth_conversion_value": growth2,
                        "ipm": float(vals["cur1"]), # fallback mapping
                        "installs": int(vals["cur1"]), # fallback
                        "growth_ipm": growth1,
                        "is_new": vals["prev1"] == 0 and vals["prev2"] == 0
                    })
                else:
                    all_items.append({
                        "label": label,
                        "ipm": float(vals["cur1"]),
                        "installs": int(vals["cur2"]),
                        "growth_ipm": growth1,
                        "growth_installs": growth2,
                        "conversions": int(vals["cur2"]),
                        "conversion_value": float(vals["cur2"]),
                        "growth_conversions": growth2,
                        "is_new": vals["prev1"] == 0 and vals["prev2"] == 0
                    })
                    
            if is_iaa:
                top1 = sorted(all_items, key=lambda x: x["conversions"], reverse=True)[:10]
                top2 = sorted(all_items, key=lambda x: x["conversion_value"], reverse=True)[:10]
                return {"by_conversions": top1, "by_conversion_value": top2, "by_ipm": top1, "by_installs": top1}
            else:
                top1 = sorted(all_items, key=lambda x: x["ipm"], reverse=True)[:10]
                top2 = sorted(all_items, key=lambda x: x["installs"], reverse=True)[:10]
                return {"by_ipm": top1, "by_installs": top2, "by_conversions": top2, "by_conversion_value": top2}
                
        theme_data = process_dimension_data(theme_cur, theme_prev)
        plot_data = process_dimension_data(plot_cur, plot_prev)
        setting_data = process_dimension_data(setting_cur, setting_prev)
        
        top_videos = []
        for row in video_res.rows:
            v_dict = {
                "external_video_id": str(row[0]),
                "theme_genre": str(row[1]) if row[1] else "",
                "plot_elements": str(row[2]) if row[2] else "",
                "setting": str(row[3]) if row[3] else "",
                "thumbnail_url": str(row[6])
            }
            if is_iaa:
                v_dict["conversions"] = int(row[4]) if row[4] else 0
                v_dict["conversion_value"] = float(row[5]) if row[5] else 0.0
                v_dict["ipm"] = float(row[4]) if row[4] else 0.0
                v_dict["installs"] = int(row[4]) if row[4] else 0
            else:
                v_dict["ipm"] = float(row[4]) if row[4] else 0.0
                v_dict["installs"] = int(row[5]) if row[5] else 0
                v_dict["conversions"] = int(row[5]) if row[5] else 0
                v_dict["conversion_value"] = float(row[5]) if row[5] else 0.0
            top_videos.append(v_dict)
            
        analysis_input = {
            "theme": theme_data,
            "plot_elements": plot_data,
            "setting": setting_data
        }
        
        artifact_id = f"trend_result_{uuid.uuid4().hex[:8]}"
        if tool_context and hasattr(tool_context, 'state'):
            if "ads_in_memory_artifacts" not in tool_context.state:
                tool_context.state["ads_in_memory_artifacts"] = {}
            tool_context.state["ads_in_memory_artifacts"][artifact_id] = {
                "text": json.dumps(analysis_input),
                "mime_type": "application/json",
            }
            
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
        
        category_note = "IAA apps focusing on D1 retention conversions and conversion value" if is_iaa else "short drama apps"
        question = f"Provide strategic insights for {category_note} trends in {country} based on the provided data for themes, plot elements, and settings."
        if retention_data:
            question += f" Additionally, run a brief analysis of the following IAA D1 retention report data (conversions and conversion value over event dates): {json.dumps(retention_data)}."
        question += " Generate concise bullet points for UI and detailed analysis for chat."
        
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["trend_status"] = "Generating AI insights with Gemini..."
            
        from google.genai.errors import ServerError
        
        analysis = None
        for attempt in range(3):
            try:
                analysis = await analyst.analyze(question, analysis_input)
                break
            except ServerError as e:
                if "503" in str(e) or "high demand" in str(e):
                    print(f"Model busy (503), retrying in 1s... (Attempt {attempt+1}/3)", flush=True)
                    await asyncio.sleep(1)
                    if attempt == 2:
                        logging.exception("Analysis failed after 3 attempts due to 503: %s", e)
                        return f"Analysis failed: Model is currently experiencing high demand. Please try again later."
                else:
                    logging.exception("Analysis failed in workflow: %s", e)
                    return f"Analysis failed: {str(e)}"
            except Exception as e:
                logging.exception("Analysis failed in workflow: %s", e)
                return f"Analysis failed: {str(e)}"
                
        if not analysis:
            return "Analysis failed: Could not generate analysis."
            
        response_data = {
            "type": "trend_analysis",
            "is_iaa": is_iaa,
            "retention_data": retention_data,
            "country": country,
            "metric": metric,
            "ui_insights": analysis.ui_insights if hasattr(analysis, 'ui_insights') else [],
            "detailed_analysis": analysis.detailed_analysis if hasattr(analysis, 'detailed_analysis') else "",
            "theme_data": theme_data,
            "plot_data": plot_data,
            "setting_data": setting_data,
            "top_videos": top_videos,
            "artifact_id": artifact_id,
            "event_date": evt_date_str,
            "prev_date": prev_date_str
        }
        
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["trend_status"] = None
            
        json_resp = json.dumps(response_data)
        print(f"Full JSON Response for Verification: {json_resp}", flush=True)
        return json_resp
        
    except Exception as e:
        logging.exception("Error in trend_workflow_tool: %s", e)
        return f"Error during execution: {str(e)}"
