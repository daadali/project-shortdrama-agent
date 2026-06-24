"""Tool to resolve fuzzy app names to exact app_ids."""

import json
import logging
import bq_executor

preset_matches = {
  'DramaWave': [
    'com.dramawave.app',
    '6670430706'
  ],
  'Chapters': [
    'com.mars.avgchapters',
    '1277029359'
  ],
  'DramaBox': [
    'com.storymatrix.drama',
    '6445905219'
  ],
  'FreeReels': [
    'com.freereels.app'
  ],
  'MaxDrama': [
    'com.b25drama.android.app'
  ],
  'Melolo': [
    'com.worldance.drama'
  ],
  'PineDrama': [
    'com.ss.android.ttmd.video'
  ],
  'ReelShort': [
    'com.newleaf.app.android.victor',
    '1636235979'
  ],
  'Reelife': [
    'com.miniframe.hippo'
  ],
  'Webfic': [
    'com.webfic.novel'
  ]
}


async def app_lookup_tool(
    app_name: str,
    tool_context = None,
) -> str:
  """Resolves a fuzzy app name to its exact unique app_id.

  Args:
    app_name: The fuzzy or partial name of the app to look up (e.g., 'ReelShort', 'DramaWave').
    tool_context: Tool context (automatically provided).

  Returns:
    A JSON string containing the resolved app (or list of candidates) or an error message.
  """
  print(f"\n[TOOL CALL] app_lookup_tool: app_name='{app_name}'", flush=True)
  import sys
  sys.stdout.flush()
  
  # Check preset matches first
  preset_key = None
  for k in preset_matches.keys():
    if k.lower() == app_name.lower():
      preset_key = k
      break
      
  if preset_key:
    print(f"Found preset match for '{app_name}': {preset_matches[preset_key]}", flush=True)
    matches = [{"app_id": id, "app_name": preset_key} for id in preset_matches[preset_key]]
    if len(matches) == 1:
      return json.dumps(matches[0])
    return json.dumps(matches)
  
  executor = bq_executor.BigQueryExecutor()
  # Fixed table name as requested by user
  table_name = "gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast"
  
  # Use LIKE query to find candidates
  sql = f"""
      SELECT DISTINCT app_id, app_name
      FROM `{table_name}`
      WHERE LOWER(app_name) LIKE LOWER('%{app_name}%')
  """
  
  try:
    result = executor.execute(sql)
    if not result.rows:
      return f"Error: Could not find any app matching '{app_name}'."
      
    matches = [{"app_id": row[0], "app_name": row[1]} for row in result.rows]
    
    # Python logic: Check for exact match first
    for m in matches:
      if m["app_name"].lower() == app_name.lower():
        return json.dumps(m)
        
    # If only one match (but not exact string match), return it
    if len(matches) == 1:
      return json.dumps(matches[0])
      
    # If multiple matches, return all candidates for the agent/user to decide
    return json.dumps(matches)
    
  except Exception as e:
    logging.error("Error in app_lookup_tool: %s", e)
    return f"Error during app lookup: {str(e)}"
