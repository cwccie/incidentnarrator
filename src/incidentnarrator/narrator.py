"""Narrative generation engine for incident reports and post-mortems."""

from __future__ import annotations

import logging

from incidentnarrator.classifier import ClassificationResult, assess_impact, classify_severity
from incidentnarrator.entities import extract_entities
from incidentnarrator.models import (
    ActionItem,
    EntityType,
    EventType,
    IncidentReport,
    KnowledgeGraph,
    PostMortem,
    RemediationStep,
    Severity,
    TimelineEvent,
)

logger = logging.getLogger(__name__)


def generate_report(
    timeline: list[TimelineEvent],
    incident_id: str = "",
    title: str = "",
) -> IncidentReport:
    """Generate a complete incident report from a unified timeline.

    Performs entity extraction, severity classification, impact assessment,
    and narrative generation to produce a structured report.

    Args:
        timeline: Chronologically sorted list of timeline events.
        incident_id: Optional incident identifier.
        title: Optional incident title.

    Returns:
        Complete IncidentReport with all sections populated.
    """
    if not timeline:
        return IncidentReport(
            title=title or "Empty Incident",
            incident_id=incident_id or "INC-000",
            severity=Severity.SEV4,
        )

    timeline = sorted(timeline, key=lambda e: e.timestamp)

    knowledge_graph = extract_entities(timeline)
    impact = assess_impact(timeline, knowledge_graph)
    classification = classify_severity(timeline, knowledge_graph, impact)

    if not incident_id:
        incident_id = _generate_incident_id(timeline)
    if not title:
        title = _generate_title(timeline, knowledge_graph)

    report = IncidentReport(
        title=title,
        incident_id=incident_id,
        severity=classification.severity,
        timeline=timeline,
        knowledge_graph=knowledge_graph,
        impact=impact,
    )

    report.executive_summary = _generate_executive_summary(report, classification)
    report.root_cause_analysis = _generate_root_cause_analysis(report, knowledge_graph)
    report.remediation_steps = _extract_remediation_steps(timeline)
    report.follow_up_actions = _generate_follow_up_actions(report, knowledge_graph)

    _set_milestone_times(report)

    return report


def generate_postmortem(report: IncidentReport) -> PostMortem:
    """Generate a blameless post-mortem from an incident report.

    Args:
        report: A completed incident report.

    Returns:
        PostMortem with all sections populated.
    """
    duration = report.impact.duration_minutes

    timeline_summary = [
        {"time": e.timestamp.strftime("%H:%M UTC"), "event": e.summary}
        for e in report.timeline[:20]
    ]

    what_happened = _generate_what_happened(report)
    root_cause = report.root_cause_analysis or "Root cause under investigation."
    contributing_factors = _identify_contributing_factors(report)
    detection_method = _identify_detection_method(report)
    response_summary = _generate_response_summary(report)
    what_went_well = _identify_what_went_well(report)
    what_went_poorly = _identify_what_went_poorly(report)
    where_we_got_lucky = _identify_where_we_got_lucky(report)
    lessons_learned = _generate_lessons_learned(report)
    action_items = _generate_postmortem_actions(report)

    return PostMortem(
        incident_id=report.incident_id,
        title=report.title,
        severity=report.severity,
        date=report.created_at.strftime("%Y-%m-%d"),
        duration_minutes=duration,
        what_happened=what_happened,
        root_cause=root_cause,
        contributing_factors=contributing_factors,
        detection_method=detection_method,
        response_summary=response_summary,
        what_went_well=what_went_well,
        what_went_poorly=what_went_poorly,
        where_we_got_lucky=where_we_got_lucky,
        action_items=action_items,
        lessons_learned=lessons_learned,
        timeline_summary=timeline_summary,
    )


def _generate_incident_id(timeline: list[TimelineEvent]) -> str:
    """Generate an incident ID from timeline data."""
    first = timeline[0]
    date_part = first.timestamp.strftime("%Y%m%d")
    return f"INC-{date_part}-001"


def _generate_title(timeline: list[TimelineEvent], graph: KnowledgeGraph) -> str:
    """Generate a descriptive incident title."""
    services = graph.get_entities_by_type(EntityType.SERVICE)
    service_str = services[0].name if services else "System"

    first_alert = next(
        (e for e in timeline if e.event_type == EventType.ALERT_FIRED),
        None,
    )
    if first_alert:
        return f"{service_str} - {first_alert.summary[:80]}"
    ts_str = timeline[0].timestamp.strftime("%Y-%m-%d %H:%M UTC")
    return f"{service_str} - Incident detected at {ts_str}"


def _generate_executive_summary(
    report: IncidentReport,
    classification: ClassificationResult,
) -> str:
    """Generate an executive summary paragraph."""
    sev = report.severity
    duration = report.impact.duration_minutes
    services = report.impact.affected_services

    services_str = ", ".join(services[:5]) if services else "multiple services"

    parts = [
        f"A {sev.label.lower()}-severity ({sev.value}) incident was detected "
        f"affecting {services_str}.",
    ]

    if duration > 0:
        if duration >= 60:
            hours = duration / 60
            parts.append(f"The incident lasted approximately {hours:.1f} hours.")
        else:
            parts.append(f"The incident lasted approximately {duration:.0f} minutes.")

    if report.impact.customer_facing:
        parts.append("This was a customer-facing incident with direct user impact.")

    if report.impact.sla_breach:
        parts.append("The incident duration exceeded SLA thresholds.")

    classification_detail = (
        f"Severity was classified as {sev.value} based on: "
        + "; ".join(classification.factors[:3])
        + "."
    )
    parts.append(classification_detail)

    responders = report.knowledge_graph.get_entities_by_type(EntityType.PERSON)
    if responders:
        names = [r.name for r in responders[:5]]
        parts.append(f"Responders involved: {', '.join(names)}.")

    return " ".join(parts)


def _generate_root_cause_analysis(
    report: IncidentReport,
    graph: KnowledgeGraph,
) -> str:
    """Generate root cause analysis text (mock LLM output)."""
    services = graph.get_entities_by_type(EntityType.SERVICE)
    errors = graph.get_entities_by_type(EntityType.ERROR_CODE)

    parts: list[str] = []

    has_deployment = any(e.event_type == EventType.DEPLOYMENT for e in report.timeline)
    has_rollback = any(e.event_type == EventType.ROLLBACK for e in report.timeline)

    if has_deployment and has_rollback:
        parts.append(
            "A deployment was identified as the triggering event, "
            "which was subsequently rolled back as part of mitigation."
        )
    elif has_deployment:
        parts.append(
            "A deployment event was detected in the timeline, which may have "
            "contributed to or triggered the incident."
        )

    if errors:
        error_names = [e.name for e in errors[:5]]
        parts.append(f"The following error codes were observed: {', '.join(error_names)}.")

    if services:
        svc_names = [s.name for s in services[:5]]
        parts.append(f"Affected services included: {', '.join(svc_names)}.")

    if not parts:
        parts.append(
            "Root cause analysis requires further investigation. "
            "No clear triggering event was identified from the available data."
        )

    parts.append(
        "A thorough review of the contributing factors and failure modes "
        "is recommended to prevent recurrence."
    )

    return " ".join(parts)


def _extract_remediation_steps(
    timeline: list[TimelineEvent],
) -> list[RemediationStep]:
    """Extract remediation steps from the timeline."""
    action_types = {
        EventType.ACTION_TAKEN,
        EventType.ROLLBACK,
        EventType.MITIGATION,
        EventType.RESOLUTION,
    }
    steps: list[RemediationStep] = []
    for event in timeline:
        if event.event_type in action_types:
            steps.append(
                RemediationStep(
                    timestamp=event.timestamp,
                    action=event.summary,
                    actor=event.actor,
                    result=event.details[:200] if event.details else "",
                )
            )
    return steps


def _generate_follow_up_actions(
    report: IncidentReport,
    graph: KnowledgeGraph,
) -> list[ActionItem]:
    """Generate follow-up action items based on incident analysis."""
    actions: list[ActionItem] = []

    has_deployment = any(e.event_type == EventType.DEPLOYMENT for e in report.timeline)
    if has_deployment:
        actions.append(
            ActionItem(
                title="Review deployment pipeline",
                description=(
                    "Review the deployment that triggered this incident. "
                    "Add additional pre-deployment checks and canary stages."
                ),
                priority="high",
                category="prevention",
            )
        )

    if report.impact.customer_facing:
        actions.append(
            ActionItem(
                title="Improve monitoring for customer-facing services",
                description=(
                    "Add or enhance alerting rules for the affected "
                    "customer-facing services to reduce detection time."
                ),
                priority="high",
                category="detection",
            )
        )

    if report.impact.duration_minutes > 60:
        actions.append(
            ActionItem(
                title="Create runbook for faster resolution",
                description=(
                    "Document the resolution steps from this incident into "
                    "a runbook to reduce MTTR for similar future incidents."
                ),
                priority="medium",
                category="response",
            )
        )

    if report.severity in (Severity.SEV1, Severity.SEV2):
        actions.append(
            ActionItem(
                title="Schedule post-mortem review meeting",
                description=(
                    "Schedule a blameless post-mortem with all responders "
                    "within 5 business days of resolution."
                ),
                priority="high",
                category="process",
            )
        )

    actions.append(
        ActionItem(
            title="Update incident response documentation",
            description=(
                "Update the incident response playbook with lessons learned from this incident."
            ),
            priority="medium",
            category="documentation",
        )
    )

    return actions


def _set_milestone_times(report: IncidentReport) -> None:
    """Set detection, acknowledgment, mitigation, and resolution times."""
    for event in report.timeline:
        if event.event_type == EventType.ALERT_FIRED and not report.detection_time:
            report.detection_time = event.timestamp
        elif event.event_type == EventType.ACKNOWLEDGMENT and not report.acknowledgment_time:
            report.acknowledgment_time = event.timestamp
        elif event.event_type == EventType.MITIGATION and not report.mitigation_time:
            report.mitigation_time = event.timestamp
        elif event.event_type in (EventType.RESOLUTION, EventType.ALERT_RESOLVED):
            report.resolution_time = event.timestamp
            report.resolved_at = event.timestamp


def _generate_what_happened(report: IncidentReport) -> str:
    """Generate the 'what happened' section for post-mortem."""
    parts: list[str] = []
    first = report.timeline[0] if report.timeline else None
    last = report.timeline[-1] if report.timeline else None

    if first:
        parts.append(
            f"At {first.timestamp.strftime('%H:%M UTC on %Y-%m-%d')}, "
            f"the incident began with: {first.summary}."
        )

    if report.impact.affected_services:
        svc_list = ", ".join(report.impact.affected_services[:5])
        parts.append(f"The following services were impacted: {svc_list}.")

    if report.impact.customer_facing:
        parts.append("The incident had direct customer-facing impact.")

    if last and first and last != first:
        parts.append(
            f"The incident concluded at {last.timestamp.strftime('%H:%M UTC')} "
            f"with: {last.summary}."
        )

    return " ".join(parts) if parts else "Incident details under investigation."


def _identify_contributing_factors(report: IncidentReport) -> list[str]:
    """Identify contributing factors from the incident data."""
    factors: list[str] = []
    has_deployment = any(e.event_type == EventType.DEPLOYMENT for e in report.timeline)
    if has_deployment:
        factors.append("Recent deployment may have introduced the issue")

    errors = report.knowledge_graph.get_entities_by_type(EntityType.ERROR_CODE)
    if errors:
        factors.append(f"Error codes observed: {', '.join(e.name for e in errors[:3])}")

    if report.impact.duration_minutes > 60:
        factors.append("Extended incident duration suggests detection or response gaps")

    if not factors:
        factors.append("No clear contributing factors identified from available data")

    return factors


def _identify_detection_method(report: IncidentReport) -> str:
    """Identify how the incident was detected."""
    first_alert = next(
        (e for e in report.timeline if e.event_type == EventType.ALERT_FIRED),
        None,
    )
    if first_alert:
        return f"Automated alerting: {first_alert.summary}"

    first_comm = next(
        (e for e in report.timeline if e.event_type == EventType.COMMUNICATION),
        None,
    )
    if first_comm:
        return f"Reported via team communication by {first_comm.actor or 'team member'}"

    return "Detection method not clearly identified from timeline data"


def _generate_response_summary(report: IncidentReport) -> str:
    """Generate a summary of the incident response."""
    responders = report.knowledge_graph.get_entities_by_type(EntityType.PERSON)
    steps = report.remediation_steps

    parts: list[str] = []
    if responders:
        names = [r.name for r in responders[:5]]
        parts.append(f"Responders: {', '.join(names)}.")

    if steps:
        parts.append(f"{len(steps)} remediation actions were taken.")
        for step in steps[:3]:
            parts.append(f"- {step.action}")

    return " ".join(parts) if parts else "Response details not available."


def _identify_what_went_well(report: IncidentReport) -> list[str]:
    """Identify what went well during incident response."""
    items: list[str] = []

    if report.detection_time and report.acknowledgment_time:
        delta = (report.acknowledgment_time - report.detection_time).total_seconds()
        if delta < 300:
            items.append(f"Fast acknowledgment ({delta / 60:.1f} minutes after detection)")

    if report.remediation_steps:
        items.append("Clear remediation steps were identified and executed")

    responders = report.knowledge_graph.get_entities_by_type(EntityType.PERSON)
    if len(responders) >= 2:
        items.append("Multiple team members collaborated on the response")

    if not items:
        items.append("Areas of strength to be discussed in post-mortem meeting")

    return items


def _identify_what_went_poorly(report: IncidentReport) -> list[str]:
    """Identify what went poorly during incident response."""
    items: list[str] = []

    if report.impact.duration_minutes > 120:
        items.append(
            f"Incident lasted {report.impact.duration_minutes:.0f} minutes, "
            "indicating room for faster resolution"
        )

    if report.detection_time and report.acknowledgment_time:
        delta = (report.acknowledgment_time - report.detection_time).total_seconds()
        if delta > 600:
            items.append(f"Acknowledgment took {delta / 60:.1f} minutes after detection")

    escalations = sum(1 for e in report.timeline if e.event_type == EventType.ESCALATION)
    if escalations >= 2:
        items.append(f"Required {escalations} escalations before resolution")

    if not items:
        items.append("Areas for improvement to be discussed in post-mortem meeting")

    return items


def _identify_where_we_got_lucky(report: IncidentReport) -> list[str]:
    """Identify where luck played a role."""
    items: list[str] = []

    if not report.impact.data_loss:
        items.append("No data loss occurred despite the incident")

    if report.impact.blast_radius in ("narrow", "unknown"):
        items.append("Impact was contained to a limited blast radius")

    if not items:
        items.append("Lucky factors to be discussed in post-mortem meeting")

    return items


def _generate_lessons_learned(report: IncidentReport) -> list[str]:
    """Generate lessons learned from the incident."""
    lessons: list[str] = []

    if report.impact.customer_facing:
        lessons.append("Customer-facing services need enhanced monitoring and faster failover")

    has_deployment = any(e.event_type == EventType.DEPLOYMENT for e in report.timeline)
    if has_deployment:
        lessons.append(
            "Deployment-related incidents highlight the need for canary deployments "
            "and automated rollback triggers"
        )

    if report.impact.duration_minutes > 60:
        lessons.append(
            "Extended incident duration suggests the need for better runbooks "
            "and automated remediation"
        )

    if report.severity in (Severity.SEV1, Severity.SEV2):
        lessons.append(
            "High-severity incidents require regular game day exercises to improve team readiness"
        )

    if not lessons:
        lessons.append("Lessons to be identified during post-mortem discussion")

    return lessons


def _generate_postmortem_actions(report: IncidentReport) -> list[ActionItem]:
    """Generate post-mortem specific action items."""
    return report.follow_up_actions
