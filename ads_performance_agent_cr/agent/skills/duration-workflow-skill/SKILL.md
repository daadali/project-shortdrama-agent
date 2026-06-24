---
name: duration-workflow-skill
description: Skill for executing a generic performance breakdown analysis workflow for short drama ads.
---
# Breakdown Workflow Skill

This skill handles questions about breaking down performance metrics (IPM, ROI) by specific dimensions (pillars) like video duration, country, or theme.

## Instructions

1.  **When to use**: Use this skill if the user is asking about the distribution or performance of video creatives broken down by one or more dimensions (e.g., duration, country, theme).
2.  **Parameter Resolution**:
    - You MUST pass the `pillars` parameter to `duration_workflow_tool`.
    - `pillars` can be a single string or a list of strings (or comma-separated string).
    - Supported presets for `pillars` include: `'duration'`, `'country'`, `'theme'`. You can also use raw column names from the table (e.g., `'visual_style'`, `'pace_editing'`).
    - By default, if the user asks about duration distribution, use `pillars='duration'`.
    - If the user asks for country breakdown, add `'country'` to the pillars (e.g., `pillars='duration,country'`).
3.  **Interaction Flow**:
    - First, run the query with the default or requested pillars (e.g., `pillars='duration'`).
    - Present the high-level summarization and insights.
    - **CRITICAL**: If you started with a single pillar like 'duration', offer the user an option to break it down by another pillar like 'country' (e.g., "Would you like to see this broken down by country?").
    - If the user agrees, invoke the tool again with both pillars (e.g., `pillars='duration,country'`) and provide the summarization.
4.  **UI Rendering**: The UI will render the result of this tool. Do NOT summarize the data or generate simulated links in your text response if the UI handles it, but you MUST use the insights returned by the tool to answer the user.
5.  **Response Construction**: The tool returns a JSON response containing `detailed_analysis` and `ui_insights`. You MUST use these fields to formulate a comprehensive response for the chat.
