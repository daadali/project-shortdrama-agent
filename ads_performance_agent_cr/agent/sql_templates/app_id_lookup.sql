SELECT DISTINCT
  app_id,
  app_name
FROM gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast
-- Insert ambiguous APP_NAME here
WHERE app_name LIKE "%${APP_NAME}%";