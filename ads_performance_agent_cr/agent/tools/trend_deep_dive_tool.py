import asyncio
import json
import logging
from datetime import datetime, date, timedelta

import bq_executor
from google.cloud import bigquery
from . import utils

# Assume these are available
import analysis_agent
from google.adk.agents import llm_agent

from .utils import parse_event_date

logger = logging.getLogger(__name__)
_analyst = None


async def trend_deep_dive_tool(country, themes, metric="ipm", is_iaa=False, tool_context=None):
    """
    Performs a deep dive analysis on specific trends (themes).
    
    Args:
        country: A string or a list of strings representing countries.
        themes: A list of strings representing themes to deep dive into.
        metric: The target metric for ranking (e.g., 'ipm', 'installs', 'conversions').
        is_iaa: Whether to analyze IAA retention trends on shortdrama_video_retention_fast.
        tool_context: Tool context (automatically provided).
    """
    global _analyst
    
    if not themes:
        return "Error: No themes specified for deep dive."
        
    if isinstance(country, str):
        countries = [country]
    elif isinstance(country, list):
        countries = country
    else:
        return "Error: Invalid country format. Must be string or list of strings."
    
    country_map = {
        "US": "United States",
        "USA": "United States",
        "JP": "Japan",
        "KR": "South Korea",
        "BR": "Brazil",
        "MX": "Mexico",
        "ID": "Indonesia",
        "UK": "United Kingdom",
        "GB": "United Kingdom",
    }
    
    resolved_countries = []
    for c in countries:
        c_upper = c.upper()
        if c_upper in country_map:
            resolved_countries.append(country_map[c_upper])
        else:
            resolved_countries.append(c)
            
    logger.info(f"Original countries: {countries}, Resolved countries: {resolved_countries}")
    countries = resolved_countries
    allowed_metrics = ["ipm", "installs", "conversions", "conversion_value"]
    if metric not in allowed_metrics:
        return f"Error: Metric '{metric}' not allowed. Allowed metrics: {allowed_metrics}"
        
    logger.info(f"Starting deep dive for countries: {countries}, themes: {themes}, metric: {metric}, is_iaa: {is_iaa}")
        
    table_name = "gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast" if is_iaa else "gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast"
    executor = bq_executor.BigQueryExecutor()
    
    max_date_sql = f"""
        SELECT MAX(event_date) AS max_date 
        FROM `{table_name}`
        WHERE country IN UNNEST(@countries)
    """
    params = [bigquery.ArrayQueryParameter("countries", "STRING", countries)]
    
    try:
        max_date_result = executor.execute(max_date_sql, parameters=params)
        if not max_date_result.rows or max_date_result.rows[0][0] is None or str(max_date_result.rows[0][0]) == 'None':
            return f"No data found for countries {countries}."
            
        max_date_val = max_date_result.rows[0][0]
        max_date_dt = parse_event_date(max_date_val)
        start_date_dt = max_date_dt - timedelta(days=28)
        
        if isinstance(max_date_val, int) or str(max_date_val).isdigit():
            cur_val = int(max_date_val)
            if len(str(max_date_val)) == 8:
                start_val = int(start_date_dt.strftime("%Y%m%d"))
            else:
                start_val = cur_val - 28
            max_filter_sql = f"event_date = {cur_val}"
            range_filter_sql = f"event_date >= {start_val} AND event_date <= {cur_val}"
        else:
            max_str = max_date_dt.strftime("%Y-%m-%d")
            start_str = start_date_dt.strftime("%Y-%m-%d")
            max_filter_sql = f"event_date = '{max_str}'"
            range_filter_sql = f"event_date >= '{start_str}' AND event_date <= '{max_str}'"
            
        if is_iaa:
            v_metrics = "SUM(SAFE_CAST(conversions AS INT64)) AS conversions, SUM(SAFE_CAST(conversion_value AS FLOAT64)) AS conversion_value"
            sort_metric = metric if metric in ("conversions", "conversion_value") else "conversions"
        else:
            v_metrics = "AVG(SAFE_CAST(ipm AS FLOAT64)) AS ipm, SUM(SAFE_CAST(installs AS INT64)) AS installs"
            sort_metric = metric if metric in ("ipm", "installs") else "ipm"
            
        video_sql = f"""
            WITH ranked_videos AS (
                SELECT 
                  video_id as external_video_id,
                  theme_genre,
                  plot_elements,
                  setting,
                  {v_metrics},
                  CONCAT('https://i.ytimg.com/vi_webp/', video_id, '/maxresdefault.webp') as thumbnail_url,
                  country,
                  ROW_NUMBER() OVER(PARTITION BY theme_genre ORDER BY {sort_metric} DESC) as rank
                FROM `{table_name}`
                WHERE country IN UNNEST(@countries)
                  AND theme_genre IN UNNEST(@themes)
                  AND {max_filter_sql}
                  AND video_id IS NOT NULL AND video_id != '' AND LOWER(video_id) != 'null'
                GROUP BY video_id, theme_genre, plot_elements, setting, country
            )
            SELECT * FROM ranked_videos WHERE rank <= 5
        """
        
        if is_iaa:
            ts_metrics = "SUM(SAFE_CAST(conversions AS INT64)) AS m1, SUM(SAFE_CAST(conversion_value AS FLOAT64)) AS m2"
        else:
            ts_metrics = "AVG(SAFE_CAST(ipm AS FLOAT64)) AS m1, SUM(SAFE_CAST(installs AS INT64)) AS m2"
            
        time_series_sql = f"""
            SELECT 
              event_date,
              theme_genre,
              {ts_metrics}
            FROM `{table_name}`
            WHERE country IN UNNEST(@countries)
              AND theme_genre IN UNNEST(@themes)
              AND {range_filter_sql}
            GROUP BY event_date, theme_genre
            ORDER BY event_date ASC
        """
        
        params.append(bigquery.ArrayQueryParameter("themes", "STRING", themes))
        
        print("Executing deep dive queries...", flush=True)
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["trend_status"] = "Executing deep dive queries..."
            
        results = await asyncio.gather(
            asyncio.to_thread(executor.execute, video_sql, parameters=params),
            asyncio.to_thread(executor.execute, time_series_sql, parameters=params)
        )
        
        video_res = results[0]
        time_series_res = results[1]
        
        logger.info(f"Video query returned {len(video_res.rows) if video_res.rows else 0} rows.")
        logger.info(f"Time series query returned {len(time_series_res.rows) if time_series_res.rows else 0} rows.")
        
        top_videos = []
        for row in video_res.rows:
            v_dict = {
                "external_video_id": str(row[0]),
                "theme_genre": str(row[1]),
                "plot_elements": str(row[2]),
                "setting": str(row[3]),
                "thumbnail_url": str(row[6]),
                "country": str(row[7])
            }
            if is_iaa:
                v_dict["conversions"] = int(row[4]) if row[4] else 0
                v_dict["conversion_value"] = float(row[5]) if row[5] else 0.0
                v_dict["ipm"] = float(row[4]) if row[4] else 0.0
                v_dict["installs"] = int(row[4]) if row[4] else 0
            else:
                v_dict["ipm"] = float(row[4]) if row[4] else 0.0
                v_dict["installs"] = int(row[5]) if row[5] else 0
            top_videos.append(v_dict)
            
        time_series_data = []
        for row in time_series_res.rows:
            dt_val = row[0]
            try:
                dt_str = parse_event_date(dt_val).strftime("%Y-%m-%d")
            except Exception:
                dt_str = str(dt_val)
                
            t_item = {
                "event_date": dt_str,
                "theme_genre": str(row[1])
            }
            if is_iaa:
                t_item["conversions"] = int(row[2]) if row[2] else 0
                t_item["conversion_value"] = float(row[3]) if row[3] else 0.0
                t_item["ipm"] = float(row[2]) if row[2] else 0.0
                t_item["installs"] = int(row[2]) if row[2] else 0
            else:
                t_item["ipm"] = float(row[2]) if row[2] else 0.0
                t_item["installs"] = int(row[3]) if row[3] else 0
            time_series_data.append(t_item)
            
        analysis_input = {
            "top_videos": top_videos,
            "time_series": time_series_data
        }
        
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
        
        category_note = "IAA retention conversions" if is_iaa else "short drama"
        question = f"Provide strategic insights for {category_note} trends deep dive on themes {themes} in countries {countries}. Generate concise bullet points for UI and detailed analysis for chat."
        
        logger.info(f"Calling AnalysisAgent with {len(top_videos)} videos and {len(time_series_data)} time series points.")
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["trend_status"] = "Generating AI insights for deep dive..."
            
        max_retries = 3
        retry_delay = 1
        for attempt in range(max_retries):
            try:
                analysis = await analyst.analyze(question, analysis_input)
                break
            except Exception as e:
                if "503" in str(e) or "high demand" in str(e):
                    if attempt < max_retries - 1:
                        logger.warning(f"Model busy (503), retrying in {retry_delay}s... (Attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(retry_delay)
                        continue
                raise e
        
        response_data = {
            "type": "trend_deep_dive",
            "is_iaa": is_iaa,
            "countries": countries,
            "themes": themes,
            "metric": metric,
            "ui_insights": analysis.ui_insights if hasattr(analysis, 'ui_insights') else [],
            "detailed_analysis": analysis.detailed_analysis if hasattr(analysis, 'detailed_analysis') else "",
            "top_videos": top_videos,
            "time_series_data": time_series_data
        }
        
        if tool_context and hasattr(tool_context, 'state'):
            tool_context.state["trend_status"] = None
            
        return json.dumps(response_data)
        
    except Exception as e:
        logging.exception("Error in trend_deep_dive_tool: %s", e)
        return f"Error during execution: {str(e)}"
