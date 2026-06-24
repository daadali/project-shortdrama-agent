-- Template: Top Creatives by Metric
-- Description: Retrieves the top performing creative assets for a specific month, optionally filtered by country or app.
-- Placeholders: {TABLE_NAME}, YYYY-MM, [country = 'XX'], [app_id = 'XX']

SELECT 
  external_video_id, 
  cpi, 
  cost_usd, 
  installs,
  beginning_describe,
  beginning_label,
  character_nationality,
  dialog_language,
  ending_describe,
  ending_label,
  female_main_character_archetypes,
  gender_oriented,
  main_actor_name,
  main_actress_name,
  male_main_character_archetypes,
  music_tone,
  pace_editing,
  plot_elements,
  setting,
  shortdrama_tile,
  top_genre,
  theme_genre,
  video_target_audience
FROM {TABLE_NAME} 
WHERE year_month = 'YYYY-MM' 
  -- Optional filters
  -- AND country = 'XX'
  -- AND app_id = 'XX'
ORDER BY cpi ASC 
LIMIT 5;
