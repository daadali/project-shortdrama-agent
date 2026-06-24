-- Template: Trend over Time
-- Description: Shows the performance trend of an app across all available months.
-- Use this for 'trend', 'history', or 'performance over time'.
-- Placeholders: {TABLE_NAME}, app_id = 'XX'

SELECT
  year_month,
  SUM(cost_usd) AS total_cost,
  SUM(installs) AS total_installs,
  SUM(cost_usd) / NULLIF(SUM(installs), 0) AS cpi,
  SUM(conversion_value) / NULLIF(SUM(cost_usd), 0) AS roas
FROM {TABLE_NAME}
WHERE app_id = 'XX'
GROUP BY year_month
ORDER BY year_month ASC;
