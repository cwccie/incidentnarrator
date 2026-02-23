"""Export incident reports to various formats."""

from __future__ import annotations

import json
import logging

from incidentnarrator.models import (
    ExportFormat,
    IncidentReport,
    PostMortem,
)

logger = logging.getLogger(__name__)


def export_report(
    report: IncidentReport,
    fmt: ExportFormat,
) -> str:
    """Export an incident report to the specified format.

    Args:
        report: The incident report to export.
        fmt: The desired output format.

    Returns:
        Formatted string of the report.
    """
    exporters = {
        ExportFormat.MARKDOWN: _export_report_markdown,
        ExportFormat.JSON: _export_report_json,
        ExportFormat.HTML: _export_report_html,
        ExportFormat.JIRA: _export_report_jira,
    }
    exporter = exporters.get(fmt)
    if exporter is None:
        msg = f"Unsupported export format: {fmt}"
        raise ValueError(msg)
    return exporter(report)


def export_postmortem(
    postmortem: PostMortem,
    fmt: ExportFormat,
) -> str:
    """Export a post-mortem to the specified format.

    Args:
        postmortem: The post-mortem to export.
        fmt: The desired output format.

    Returns:
        Formatted string of the post-mortem.
    """
    exporters = {
        ExportFormat.MARKDOWN: _export_postmortem_markdown,
        ExportFormat.JSON: _export_postmortem_json,
        ExportFormat.HTML: _export_postmortem_html,
        ExportFormat.JIRA: _export_postmortem_jira,
    }
    exporter = exporters.get(fmt)
    if exporter is None:
        msg = f"Unsupported export format: {fmt}"
        raise ValueError(msg)
    return exporter(postmortem)


def _export_report_markdown(report: IncidentReport) -> str:
    """Export incident report as Markdown."""
    lines: list[str] = []
    lines.append(f"# Incident Report: {report.title}")
    lines.append("")
    lines.append(f"**Incident ID:** {report.incident_id}")
    lines.append(f"**Severity:** {report.severity.value} ({report.severity.label})")
    lines.append(f"**Created:** {report.created_at.strftime('%Y-%m-%d %H:%M UTC')}")
    if report.resolved_at:
        lines.append(f"**Resolved:** {report.resolved_at.strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append(f"**Duration:** {report.impact.duration_minutes:.0f} minutes")
    lines.append("")

    lines.append("## Executive Summary")
    lines.append("")
    lines.append(report.executive_summary)
    lines.append("")

    lines.append("## Impact Assessment")
    lines.append("")
    lines.append(f"- **Customer Facing:** {'Yes' if report.impact.customer_facing else 'No'}")
    lines.append(f"- **Affected Services:** {', '.join(report.impact.affected_services) or 'N/A'}")
    lines.append(f"- **Affected Regions:** {', '.join(report.impact.affected_regions) or 'N/A'}")
    lines.append(f"- **Blast Radius:** {report.impact.blast_radius}")
    lines.append(f"- **SLA Breach:** {'Yes' if report.impact.sla_breach else 'No'}")
    lines.append("")

    lines.append("## Timeline")
    lines.append("")
    lines.append("| Time | Source | Type | Summary |")
    lines.append("|------|--------|------|---------|")
    for event in report.timeline:
        time_str = event.timestamp.strftime("%H:%M:%S")
        lines.append(
            f"| {time_str} | {event.source.value} | "
            f"{event.event_type.value} | {event.summary[:80]} |"
        )
    lines.append("")

    lines.append("## Root Cause Analysis")
    lines.append("")
    lines.append(report.root_cause_analysis)
    lines.append("")

    if report.remediation_steps:
        lines.append("## Remediation Steps")
        lines.append("")
        for step in report.remediation_steps:
            time_str = step.timestamp.strftime("%H:%M:%S") if step.timestamp else "N/A"
            actor_str = f" ({step.actor})" if step.actor else ""
            lines.append(f"- **{time_str}**{actor_str}: {step.action}")
        lines.append("")

    if report.follow_up_actions:
        lines.append("## Follow-up Actions")
        lines.append("")
        for action in report.follow_up_actions:
            lines.append(f"- [{action.priority.upper()}] {action.title}: {action.description}")
        lines.append("")

    if report.knowledge_graph.entities:
        lines.append("## Entities Involved")
        lines.append("")
        by_type: dict[str, list[str]] = {}
        for entity in report.knowledge_graph.entities:
            key = entity.entity_type.value.replace("_", " ").title()
            by_type.setdefault(key, []).append(entity.name)
        for entity_type, names in by_type.items():
            unique = sorted(set(names))
            lines.append(f"- **{entity_type}:** {', '.join(unique)}")
        lines.append("")

    _append_key_metrics(lines, report)

    return "\n".join(lines)


def _append_key_metrics(lines: list[str], report: IncidentReport) -> None:
    """Append key metrics section to markdown lines."""
    lines.append("## Key Metrics")
    lines.append("")
    if report.detection_time:
        lines.append(
            f"- **Time to Detect (TTD):** {report.detection_time.strftime('%H:%M:%S UTC')}"
        )
    if report.detection_time and report.acknowledgment_time:
        tta = (report.acknowledgment_time - report.detection_time).total_seconds() / 60
        lines.append(f"- **Time to Acknowledge (TTA):** {tta:.1f} minutes")
    if report.detection_time and report.mitigation_time:
        ttm = (report.mitigation_time - report.detection_time).total_seconds() / 60
        lines.append(f"- **Time to Mitigate (TTM):** {ttm:.1f} minutes")
    if report.detection_time and report.resolution_time:
        ttr = (report.resolution_time - report.detection_time).total_seconds() / 60
        lines.append(f"- **Time to Resolve (TTR):** {ttr:.1f} minutes")
    lines.append("")


def _export_report_json(report: IncidentReport) -> str:
    """Export incident report as JSON."""
    return json.dumps(report.to_dict(), indent=2, default=str)


def _export_report_html(report: IncidentReport) -> str:
    """Export incident report as HTML."""
    md = _export_report_markdown(report)
    escaped = _html_escape(md)
    return _wrap_html(
        f"Incident Report: {report.incident_id}",
        f"<pre>{escaped}</pre>",
        report,
    )


def _export_report_jira(report: IncidentReport) -> str:
    """Export incident report as a Jira ticket stub."""
    lines: list[str] = []
    lines.append(f"h1. {report.title}")
    lines.append("")
    lines.append(f"*Incident ID:* {report.incident_id}")
    lines.append(f"*Severity:* {report.severity.value} ({report.severity.label})")
    lines.append(f"*Duration:* {report.impact.duration_minutes:.0f} minutes")
    lines.append("")
    lines.append("h2. Summary")
    lines.append(report.executive_summary)
    lines.append("")
    lines.append("h2. Impact")
    lines.append(f"* Customer Facing: {'Yes' if report.impact.customer_facing else 'No'}")
    lines.append(f"* Affected Services: {', '.join(report.impact.affected_services) or 'N/A'}")
    lines.append(f"* Blast Radius: {report.impact.blast_radius}")
    lines.append("")
    lines.append("h2. Root Cause")
    lines.append(report.root_cause_analysis)
    lines.append("")

    if report.follow_up_actions:
        lines.append("h2. Action Items")
        for action in report.follow_up_actions:
            lines.append(f"* [{action.priority.upper()}] {action.title} - {action.description}")
    lines.append("")
    lines.append(f"*Labels:* incident, {report.severity.value.lower()}, postmortem")
    priority_map = {
        "SEV1": "Blocker",
        "SEV2": "Critical",
        "SEV3": "Major",
        "SEV4": "Minor",
    }
    jira_priority = priority_map.get(report.severity.value, "Minor")
    lines.append(f"*Priority:* {jira_priority}")

    return "\n".join(lines)


def _export_postmortem_markdown(postmortem: PostMortem) -> str:
    """Export post-mortem as Markdown."""
    lines: list[str] = []
    lines.append(f"# Post-Mortem: {postmortem.title}")
    lines.append("")
    lines.append(f"**Incident ID:** {postmortem.incident_id}")
    lines.append(f"**Severity:** {postmortem.severity.value} ({postmortem.severity.label})")
    lines.append(f"**Date:** {postmortem.date}")
    lines.append(f"**Duration:** {postmortem.duration_minutes:.0f} minutes")
    lines.append("")

    lines.append("## What Happened")
    lines.append("")
    lines.append(postmortem.what_happened)
    lines.append("")

    lines.append("## Root Cause")
    lines.append("")
    lines.append(postmortem.root_cause)
    lines.append("")

    if postmortem.contributing_factors:
        lines.append("## Contributing Factors")
        lines.append("")
        for factor in postmortem.contributing_factors:
            lines.append(f"- {factor}")
        lines.append("")

    lines.append("## Detection")
    lines.append("")
    lines.append(postmortem.detection_method)
    lines.append("")

    lines.append("## Response Summary")
    lines.append("")
    lines.append(postmortem.response_summary)
    lines.append("")

    if postmortem.timeline_summary:
        lines.append("## Timeline")
        lines.append("")
        lines.append("| Time | Event |")
        lines.append("|------|-------|")
        for entry in postmortem.timeline_summary:
            lines.append(f"| {entry.get('time', '')} | {entry.get('event', '')} |")
        lines.append("")

    lines.append("## What Went Well")
    lines.append("")
    for item in postmortem.what_went_well:
        lines.append(f"- {item}")
    lines.append("")

    lines.append("## What Went Poorly")
    lines.append("")
    for item in postmortem.what_went_poorly:
        lines.append(f"- {item}")
    lines.append("")

    lines.append("## Where We Got Lucky")
    lines.append("")
    for item in postmortem.where_we_got_lucky:
        lines.append(f"- {item}")
    lines.append("")

    if postmortem.action_items:
        lines.append("## Action Items")
        lines.append("")
        lines.append("| Priority | Title | Description | Owner | Status |")
        lines.append("|----------|-------|-------------|-------|--------|")
        for action in postmortem.action_items:
            lines.append(
                f"| {action.priority} | {action.title} | "
                f"{action.description[:60]} | {action.owner or 'TBD'} | "
                f"{action.status} |"
            )
        lines.append("")

    if postmortem.lessons_learned:
        lines.append("## Lessons Learned")
        lines.append("")
        for lesson in postmortem.lessons_learned:
            lines.append(f"- {lesson}")
        lines.append("")

    return "\n".join(lines)


def _export_postmortem_json(postmortem: PostMortem) -> str:
    """Export post-mortem as JSON."""
    return json.dumps(postmortem.to_dict(), indent=2, default=str)


def _export_postmortem_html(postmortem: PostMortem) -> str:
    """Export post-mortem as HTML."""
    md = _export_postmortem_markdown(postmortem)
    escaped = _html_escape(md)
    return _wrap_html(
        f"Post-Mortem: {postmortem.incident_id}",
        f"<pre>{escaped}</pre>",
    )


def _export_postmortem_jira(postmortem: PostMortem) -> str:
    """Export post-mortem as Jira markup."""
    lines: list[str] = []
    lines.append(f"h1. Post-Mortem: {postmortem.title}")
    lines.append("")
    lines.append(f"*Incident ID:* {postmortem.incident_id}")
    lines.append(f"*Severity:* {postmortem.severity.value} ({postmortem.severity.label})")
    lines.append(f"*Date:* {postmortem.date}")
    lines.append(f"*Duration:* {postmortem.duration_minutes:.0f} minutes")
    lines.append("")
    lines.append("h2. What Happened")
    lines.append(postmortem.what_happened)
    lines.append("")
    lines.append("h2. Root Cause")
    lines.append(postmortem.root_cause)
    lines.append("")

    if postmortem.action_items:
        lines.append("h2. Action Items")
        for action in postmortem.action_items:
            lines.append(f"* [{action.priority.upper()}] {action.title} - {action.description}")
    lines.append("")
    lines.append(f"*Labels:* postmortem, {postmortem.severity.value.lower()}")

    return "\n".join(lines)


def _html_escape(text: str) -> str:
    """Escape HTML special characters."""
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def _wrap_html(
    title: str,
    body: str,
    report: IncidentReport | None = None,
) -> str:
    """Wrap content in a complete HTML document."""
    severity_colors = {
        "SEV1": "#dc3545",
        "SEV2": "#fd7e14",
        "SEV3": "#ffc107",
        "SEV4": "#28a745",
    }
    sev_color = "#666"
    if report:
        sev_color = severity_colors.get(report.severity.value, "#666")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{_html_escape(title)}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            line-height: 1.6;
            max-width: 900px;
            margin: 0 auto;
            padding: 20px;
            color: #333;
            background: #f8f9fa;
        }}
        pre {{
            background: #fff;
            border: 1px solid #dee2e6;
            border-radius: 4px;
            padding: 20px;
            overflow-x: auto;
            white-space: pre-wrap;
            word-wrap: break-word;
        }}
        h1 {{
            border-bottom: 3px solid {sev_color};
            padding-bottom: 10px;
        }}
    </style>
</head>
<body>
    <h1>{_html_escape(title)}</h1>
    {body}
</body>
</html>"""
