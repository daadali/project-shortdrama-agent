"""Tool to retrieve the list of configured IAA (In-App Advertising) apps."""

import json
from prompts import data_configs

async def list_iaa_apps(tool_context = None) -> str:
    """Retrieves the single source of truth list of supported IAA (In-App Advertising) apps.
    
    Returns:
        A JSON string containing the list of IAA apps with app_name and app_id.
    """
    print("\n[TOOL CALL] list_iaa_apps", flush=True)
    return json.dumps(data_configs.IAA_APP_LIST)
