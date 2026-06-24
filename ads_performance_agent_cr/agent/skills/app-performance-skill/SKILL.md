---
name: app-performance-skill
description: Skill for analyzing the performance of a specific app (e.g., DramaWave, Melolo, ReelShort, MeloShort, Kalos) against market baselines.
---
# App Performance Skill

This skill handles questions about the performance of a specific app or client, such as "How's this app doing?" or "How is DramaWave doing?". Common examples of apps include DramaWave, Melolo, ReelShort, MeloShort, and Kalos.

## Instructions

1.  **App Resolution**: Check if the user provided an app name or app ID. If not, ask the user which app they are interested in. If it is an app name, you MUST invoke `app_lookup_tool` to identify the correct app ID, and ask the user to confirm. The user can pick one ID, or tell you to choose all of them.
2.  **Workflow Execution**: Once you have the confirmed `app_id` (or list of `app_ids`), you MUST invoke `app_performance_workflow_tool` passing the ID or list of IDs. Note: If the requested app is an IAA app (use `list_iaa_apps` to verify), the tool will additionally fetch retention report data (`conversions` and `conversion_value` over `event_date`).
3.  **UI Rendering**: The UI will automatically render the result of this tool (time series chart with tabs, and for IAA apps, an additional dual-axis time series chart of `SUM(conversions)` and `SUM(conversion_value)` over `event_date`). Do NOT summarize the raw time series data numbers or generate simulated links in your text response.
4.  **Response Construction**: The tool returns a JSON response. You MUST use the fields in the response (including analysis of retention data if present) to formulate a comprehensive, easy-to-read final response for the chat, rephrasing and structuring it for better readability.
5.  **Termination**: After you receive the result from `app_performance_workflow_tool`, you MUST STOP execution and answer the user. Do NOT call any more tools. The workflow is complete.
