---
name: trend-workflow-skill
description: Skill for executing a strict trend analysis workflow for short drama ads.
---
# Trend Workflow Skill

This skill handles generic questions about "trends" or "most popular themes" in a country without mentioning a specific app name.

## Instructions

1.  **When to use**: Use this skill if the user is asking generic questions about "trends" or "most popular themes" in a country without mentioning a specific app name (e.g., "what's the most popular trend in US?").
2.  **Parameter Resolution**: You MUST pass the full English country name (e.g., 'United States', not 'US') and optional metric to the `trend_workflow_tool` and `trend_deep_dive_tool`. For `trend_deep_dive_tool`, you MUST use the exact theme names as returned by `trend_workflow_tool` (which may be in Chinese), and NOT translate them to English.
3.  **Each Country Requests**: If the user asks for trending videos in "each country" or "all countries" without specifying which ones, you MUST default to querying for the following six countries: 'United States', 'Japan', 'South Korea','Brazil', 'Mexico' and 'Indonesia'. You MUST invoke `trend_workflow_tool` for each of these six countries (one by one) to gather the data before proceeding.
4.  **UI Rendering**: The UI will automatically render the result of this tool (table and chart). Do NOT summarize the data or generate simulated links in your text response.
5.  **Response Construction**: The tool returns a JSON response containing `detailed_analysis`, `theme_data`, `plot_data`, `setting_data`, and `top_videos`. You MUST use these fields to formulate a comprehensive, easy-to-read final response for the chat.
6.  **Deep Dive Follow-up**: After presenting the initial analysis, you **MUST** offer the user the option to perform a "top trend deep dive" for specific themes.
7.  **Deep Dive Defaults**: If the user requests a deep dive but does not specify details, default to the country (or countries) explored in the previous step, and the top 3 themes by IPM.
8.  **Deep Dive Invocation**: Use `trend_deep_dive_tool` to perform the deep dive when requested by the user.
9.  **IAA App Trend Option**: After presenting the initial trend analysis (or whenever the user asks for IAA app trends), you **MUST** ask the user whether they want to specifically understand trend performance for IAA apps. You can invoke `list_iaa_apps` to check which apps are supported.
10. **IAA App Trend Execution**: If the user confirms or asks for IAA app trend performance, you MUST invoke `trend_workflow_tool` passing `is_iaa=True` and default `metric='conversions'`. Note that for IAA trend analysis on table `gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast`, metrics like `conversions` and `conversion_value` are favored as the higher the better.
11. **CRITICAL - Termination**: After you receive the result from `trend_workflow_tool` or `trend_deep_dive_tool`, you MUST answer the user and stop execution unless they request a follow-up. Do NOT call other tools (such as `ads_query_tool`) automatically.

