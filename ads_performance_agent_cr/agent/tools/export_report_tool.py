"""Tool for compiling and exporting formatted reports."""

import datetime
from typing import Optional
from google.adk.tools import ToolContext

async def export_report_tool(
    title: str,
    subtitle: str,
    executive_summary: str,
    selected_widget_ids: list[str],
    strategic_takeaways: list[str] = None,
    industry_comparison: str = "",
    action_plan: list[str] = None,
    sales_playbook: str = "",
    competitive_threats: list[str] = None,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Compiles an exportable executive PDF report with selected charts and insights.

    Args:
        title: Main title of the report.
        subtitle: Subtitle or date range description.
        executive_summary: A thorough, professionally written executive summary of the findings.
        selected_widget_ids: A list of IDs of the widgets currently on the canvas to include in the report.
        strategic_takeaways: Optional list of key strategic takeaways.
        industry_comparison: Optional market average/best-in-class positioning description.
        action_plan: Optional marketing roadmap (immediate, mid-term, long-term actions).
        sales_playbook: Customized rep talking points and script pitches based on the chat.
        competitive_threats: Dynamic list of competitor activities or market risks explored in the conversation.
        tool_context: Automated tool context.
    """
    if not tool_context:
        return "Error: Tool context is missing."

    # Check active canvasWidgets count
    canvas_widgets = tool_context.state.get("canvasWidgets", [])
    if not canvas_widgets or len(canvas_widgets) < 2:
        return (
            "Error: Cannot compile executive report. A minimum of 2 active charts must be "
            "added to your dashboard canvas to generate a comprehensive comparative report. "
            "Please query and generate another chart, then click 'Add' before compiling."
        )

    # Store report configuration in shared session state
    tool_context.state["reportData"] = {
        "title": title,
        "subtitle": subtitle,
        "executive_summary": executive_summary,
        "selected_widget_ids": selected_widget_ids,
        "strategic_takeaways": strategic_takeaways or [],
        "industry_comparison": industry_comparison,
        "action_plan": action_plan or [],
        "sales_playbook": sales_playbook,
        "competitive_threats": competitive_threats or [],
        "timestamp": datetime.datetime.now().isoformat(),
    }

    return (
        "Report successfully compiled! A print preview is ready. "
        "Inform the user that their dashboard now has a 'View Compiled Report' button "
        "where they can view the WYSIWYG preview and print/save the PDF."
    )
