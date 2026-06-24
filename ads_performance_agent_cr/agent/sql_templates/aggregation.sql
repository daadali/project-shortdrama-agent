-- Template: Aggregated App Performance
-- Description: Summarizes cost, installs, and average CPI for an app or country in a specific month.
-- Placeholders: {TABLE_NAME}, YYYY-MM, [app_id = 'XX'], [country = 'XX']

SELECT 
  SUM(cost_usd) AS total_cost, 
  SUM(installs) AS total_installs, 
  SUM(cost_usd) / NULLIF(SUM(installs), 0) AS cpi,
  SUM(conversion_value) / NULLIF(SUM(cost_usd), 0) AS roas 
FROM {TABLE_NAME} 
WHERE year_month = 'YYYY-MM'
  -- Optional filters
  -- AND app_id = 'XX'
  -- AND country = 'XX'
;
