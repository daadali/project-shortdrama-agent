"""SQL templates for ads performance queries."""

TEMPLATES = {
    "app_summary_by_country": {
        "sql": """
            SELECT 
              country,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SAFE_DIVIDE(SUM(cost_usd), SUM(installs)) as cpi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
            GROUP BY country
            ORDER BY total_installs DESC
        """,
        "description": "Aggregates performance metrics by country for specific apps.",
        "supported_params": ["app_ids"]
    },
    "app_monthly_trend": {
        "sql": """
            SELECT 
              year_month,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SAFE_DIVIDE(SUM(cost_usd), SUM(installs)) as cpi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
              AND (COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries))
            GROUP BY year_month
            ORDER BY year_month ASC
        """,
        "description": "Shows monthly trend of metrics for apps, optionally filtered by countries.",
        "supported_params": ["app_ids", "countries"]
    },
    "top_themes_by_app": {
        "sql": """
            SELECT 
              theme_genre,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SAFE_DIVIDE(SUM(cost_usd), SUM(installs)) as cpi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
              AND (COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries))
            GROUP BY theme_genre
            ORDER BY total_installs DESC
            LIMIT 10
        """,
        "description": "Identifies top performing video themes for apps.",
        "supported_params": ["app_ids", "countries"]
    },
    "top_themes_in_countries": {
        "sql": """
            SELECT 
              theme_genre,
              COUNT(video_id) AS video_count,
              AVG(ipm) AS avg_ipm
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries)
            GROUP BY theme_genre
            ORDER BY avg_ipm DESC
            LIMIT @limit
        """,
        "description": "Identifies top performing video themes in given countries.",
        "supported_params": ["countries", "limit"]
    },
    "top_videos_by_country": {
        "sql": """
            SELECT 
              video_id,
              country,
              {metric_expr} as sorted_metric,
              cost_usd,
              installs,
              cpi,
              ipm
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries))
            ORDER BY sorted_metric {direction}
            LIMIT @limit
        """,
        "description": "Gets top N videos filtered by countries, sorted by a specific metric.",
        "supported_params": ["countries", "limit"],
        "dynamic_fields": ["metric_expr", "direction"]
    },
    "fetch_videos_by_id": {
        "sql": """
            SELECT *
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE video_id IN UNNEST(@video_ids)
        """,
        "description": "Fetches full details for specific videos by their IDs.",
        "supported_params": ["video_ids"]
    },
    "weekly_campaign_trend": {
        "sql": """
            SELECT 
              DATE_TRUNC(date, WEEK) as week,
              {metric_expr} as sorted_metric,
              SUM(cost) as total_cost,
              SUM(installs) as total_installs,
              SUM(impressions) as total_impressions,
              AVG(roas) as avg_roas
            FROM `gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
            GROUP BY week
            ORDER BY sorted_metric {direction}
        """,
        "description": "Shows weekly trend of metrics for campaigns, sorted by a specific metric.",
        "supported_params": ["app_ids"],
        "dynamic_fields": ["metric_expr", "direction"]
    },
    "duration_distribution_performance": {
        "sql": """
            SELECT 
              country,
              CASE 
                WHEN video_length <= 30 THEN '<=30s'
                WHEN video_length <= 120 THEN '30-120s'
                WHEN video_length >= 300 THEN '>=5m'
                ELSE '120-300s'
              END as duration_bucket,
              COUNT(DISTINCT video_id) as video_count,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              AVG(ipm) as avg_ipm,
              SAFE_DIVIDE(SUM(conversion_value), SUM(cost_usd)) as roi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE video_length IS NOT NULL
              AND (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
              AND (ARRAY_LENGTH(@countries) = 0 OR country IN UNNEST(@countries))
            GROUP BY country, duration_bucket
            ORDER BY country, duration_bucket
        """,
        "description": "Shows duration distribution and performance (IPM, ROI) for video creatives in buckets, broken down by country.",
        "supported_params": ["app_ids", "countries"]
    },
    "duration_distribution_overall": {
        "sql": """
            SELECT 
              CASE 
                WHEN video_length <= 30 THEN '<=30s'
                WHEN video_length <= 120 THEN '30-120s'
                WHEN video_length >= 300 THEN '>=5m'
                ELSE '120-300s'
              END as duration_bucket,
              COUNT(DISTINCT video_id) as video_count,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              AVG(ipm) as avg_ipm,
              SAFE_DIVIDE(SUM(conversion_value), SUM(cost_usd)) as roi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE video_length IS NOT NULL
              AND (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
            GROUP BY duration_bucket
            ORDER BY duration_bucket
        """,
        "description": "Shows overall duration distribution and performance (IPM, ROI) for video creatives in buckets.",
        "supported_params": ["app_ids"]
    },
    "generic_breakdown_performance": {
        "sql": """
            SELECT 
              {select_exprs},
              COUNT(DISTINCT video_id) as video_count,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              AVG(ipm) as avg_ipm,
              SAFE_DIVIDE(SUM(conversion_value), SUM(cost_usd)) as roi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast`
            WHERE {filter_condition}
              AND (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
              AND (COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries))
            GROUP BY {group_by_exprs}
            ORDER BY {order_by_exprs}
        """,
        "description": "Shows performance breakdown by dynamic dimensions.",
        "supported_params": ["app_ids", "countries"],
        "dynamic_fields": ["select_exprs", "filter_condition", "group_by_exprs", "order_by_exprs"]
    },
    "app_summary_by_country_retention": {
        "sql": """
            SELECT 
              country,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SUM(in_app_actions) as total_in_app_actions,
              SUM(conversions) as total_conversions,
              SAFE_DIVIDE(SUM(conversions), SUM(installs)) as d1_retention_rate,
              SAFE_DIVIDE(SUM(cost_usd), SUM(installs)) as cpi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
            GROUP BY country
            ORDER BY total_installs DESC
        """,
        "description": "Aggregates performance and D1 retention metrics by country for specific IAA apps.",
        "supported_params": ["app_ids"]
    },
    "app_monthly_trend_retention": {
        "sql": """
            SELECT 
              year_month,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SUM(in_app_actions) as total_in_app_actions,
              SUM(conversions) as total_conversions,
              SAFE_DIVIDE(SUM(conversions), SUM(installs)) as d1_retention_rate,
              SAFE_DIVIDE(SUM(cost_usd), SUM(installs)) as cpi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
              AND (COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries))
            GROUP BY year_month
            ORDER BY year_month ASC
        """,
        "description": "Shows monthly trend of performance and D1 retention metrics for IAA apps, optionally filtered by countries.",
        "supported_params": ["app_ids", "countries"]
    },
    "top_themes_by_app_retention": {
        "sql": """
            SELECT 
              theme_genre,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SUM(in_app_actions) as total_in_app_actions,
              SUM(conversions) as total_conversions,
              SAFE_DIVIDE(SUM(conversions), SUM(installs)) as d1_retention_rate,
              SAFE_DIVIDE(SUM(cost_usd), SUM(installs)) as cpi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
              AND (COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries))
            GROUP BY theme_genre
            ORDER BY total_installs DESC
            LIMIT 10
        """,
        "description": "Identifies top performing video themes for IAA apps based on installs and retention.",
        "supported_params": ["app_ids", "countries"]
    },
    "top_themes_in_countries_retention": {
        "sql": """
            SELECT 
              theme_genre,
              COUNT(video_id) AS video_count,
              AVG(ipm) AS avg_ipm,
              AVG(SAFE_DIVIDE(conversions, installs)) as avg_d1_retention_rate
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries)
            GROUP BY theme_genre
            ORDER BY avg_ipm DESC
            LIMIT @limit
        """,
        "description": "Identifies top performing video themes in given countries for IAA apps.",
        "supported_params": ["countries", "limit"]
    },
    "top_videos_by_country_retention": {
        "sql": """
            SELECT 
              video_id,
              country,
              {metric_expr} as sorted_metric,
              cost_usd,
              installs,
              in_app_actions,
              conversions,
              SAFE_DIVIDE(conversions, installs) as d1_retention_rate,
              cpi,
              ipm
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE (COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries))
            ORDER BY sorted_metric {direction}
            LIMIT @limit
        """,
        "description": "Gets top N videos for IAA apps filtered by countries, sorted by a specific metric.",
        "supported_params": ["countries", "limit"],
        "dynamic_fields": ["metric_expr", "direction"]
    },
    "fetch_videos_by_id_retention": {
        "sql": """
            SELECT *
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE video_id IN UNNEST(@video_ids)
        """,
        "description": "Fetches full details for specific IAA retention videos by their IDs.",
        "supported_params": ["video_ids"]
    },
    "duration_distribution_performance_retention": {
        "sql": """
            SELECT 
              country,
              CASE 
                WHEN video_length <= 30 THEN '<=30s'
                WHEN video_length <= 120 THEN '30-120s'
                WHEN video_length >= 300 THEN '>=5m'
                ELSE '120-300s'
              END as duration_bucket,
              COUNT(DISTINCT video_id) as video_count,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SUM(in_app_actions) as total_in_app_actions,
              SUM(conversions) as total_conversions,
              SAFE_DIVIDE(SUM(conversions), SUM(installs)) as d1_retention_rate,
              AVG(ipm) as avg_ipm,
              SAFE_DIVIDE(SUM(conversion_value), SUM(cost_usd)) as roi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE video_length IS NOT NULL
              AND (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
              AND (ARRAY_LENGTH(@countries) = 0 OR country IN UNNEST(@countries))
            GROUP BY country, duration_bucket
            ORDER BY country, duration_bucket
        """,
        "description": "Shows duration distribution and performance (IPM, Retention) for IAA video creatives in buckets, broken down by country.",
        "supported_params": ["app_ids", "countries"]
    },
    "duration_distribution_overall_retention": {
        "sql": """
            SELECT 
              CASE 
                WHEN video_length <= 30 THEN '<=30s'
                WHEN video_length <= 120 THEN '30-120s'
                WHEN video_length >= 300 THEN '>=5m'
                ELSE '120-300s'
              END as duration_bucket,
              COUNT(DISTINCT video_id) as video_count,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SUM(in_app_actions) as total_in_app_actions,
              SUM(conversions) as total_conversions,
              SAFE_DIVIDE(SUM(conversions), SUM(installs)) as d1_retention_rate,
              AVG(ipm) as avg_ipm,
              SAFE_DIVIDE(SUM(conversion_value), SUM(cost_usd)) as roi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE video_length IS NOT NULL
              AND (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
            GROUP BY duration_bucket
            ORDER BY duration_bucket
        """,
        "description": "Shows overall duration distribution and performance (IPM, Retention) for IAA video creatives in buckets.",
        "supported_params": ["app_ids"]
    },
    "generic_breakdown_performance_retention": {
        "sql": """
            SELECT 
              {select_exprs},
              COUNT(DISTINCT video_id) as video_count,
              SUM(cost_usd) as total_cost, 
              SUM(installs) as total_installs,
              SUM(in_app_actions) as total_in_app_actions,
              SUM(conversions) as total_conversions,
              SAFE_DIVIDE(SUM(conversions), SUM(installs)) as d1_retention_rate,
              AVG(ipm) as avg_ipm,
              SAFE_DIVIDE(SUM(conversion_value), SUM(cost_usd)) as roi
            FROM `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`
            WHERE {filter_condition}
              AND (COALESCE(ARRAY_LENGTH(@app_ids), 0) = 0 OR app_id IN UNNEST(@app_ids))
              AND (COALESCE(ARRAY_LENGTH(@countries), 0) = 0 OR country IN UNNEST(@countries))
            GROUP BY {group_by_exprs}
            ORDER BY {order_by_exprs}
        """,
        "description": "Shows performance and retention breakdown by dynamic dimensions for IAA apps.",
        "supported_params": ["app_ids", "countries"],
        "dynamic_fields": ["select_exprs", "filter_condition", "group_by_exprs", "order_by_exprs"]
    }
}
