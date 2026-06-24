---
name: export-report-skill
description: Skill for compiling, structuring, and exporting charts and insights into a professional PDF report.
---
# Export Report Skill

This skill handles requests to "export report", "generate PDF", "print charts", or "save dashboard insights".

## Instructions

1.  **Collect Context**: Review the current canvas widgets (`canvasWidgets`) in the state. You are STRICTLY allowed to execute this skill and compile the report ONLY if the user has generated and added **at least 2 charts** to the canvas (i.e., `canvasWidgets` length >= 2). If there are fewer than 2 charts on the canvas, you MUST NOT invoke the `export_report_tool`. Instead, politely explain to the user that a professional executive report requires a comparative set of at least 2 active charts, and guide them step-by-step on how to query, generate, and click "Add" to add another chart.
2.  **Synthesize Advanced Analytical Insights**: Use your advanced analytical capabilities to synthesize the active widgets' metrics, percentage changes, and regional insights. Draft a comprehensive, executive-grade report tailored specifically for a non-technical sales team. Analyze the conversation history to identify what specific apps, themes, metrics, and creative attributes the user queried or was interested in, and use this context to formulate details for:
    - **Main Summary & Executive Summary**: An in-depth, professional narrative detailing core commercial opportunities and growth avenues.
    - **Strategic Takeaways (`strategic_takeaways`)**: A list of 3 to 5 highly specific, actionable key takeaways (e.g., theme performance shifts, specific recommendations).
    - **Industry & Market Positioning (`industry_comparison`)**: A thorough narrative context comparing the client's performance metrics against market averages or best-in-class benchmarks seen in the app performance or duration charts.
    - **Actionable Marketing Roadmap (`action_plan`)**: A list of exactly 3 roadmap bullet points corresponding to immediate creative modifications (Next 30 Days), mid-term campaign adjustments (Next 90 Days), and long-term strategic brand expansion.
    - **Sales Rep Playbook (`sales_playbook`)**: Dynamically draft customized sales representative talking points, client-facing script guidelines, pitch templates, and objection-handling tips based directly on the topics, regions, and apps explored in the user's chat history! Make it extremely actionable and contextual.
    - **Competitive Saturation & Threats (`competitive_threats`)**: Synthesize a list of exactly 3 distinct competitive risks, creative saturation warnings, or audience fatigue threats based on the conversation history (e.g., overspend warnings on specific tropes, competitor volume gains).
3.  **Structure the Report**: Formulate a compelling Title and Subtitle, and ensure you identify the exact list of active `canvasWidgets` to pass as `selected_widget_ids`.
4.  **Invoke Tool**: Invoke `export_report_tool` passing all the generated parameters (including `strategic_takeaways`, `industry_comparison`, `action_plan`, `sales_playbook`, and `competitive_threats`) to save the comprehensive report configuration.
5.  **Complete Interaction**: Confirm to the user that the report has been successfully compiled. Inform them that the "View Compiled Report" button is now active on their dashboard header where they can preview the pixel-perfect, multi-page PDF print layout complete with cover sheets, executive synthesis, strategic roadmaps, and sectioned visual playbooks.
