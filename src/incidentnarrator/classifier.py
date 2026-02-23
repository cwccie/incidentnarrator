"""Severity classification engine for incidents."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from incidentnarrator.models import (
    EntityType,
    EventType,
    ImpactAssessment,
    KnowledgeGraph,
    Severity,
    TimelineEvent,
)

logger = logging.getLogger(__name__)


@dataclass
class ClassificationResult:
    """Result of severity classification with reasoning."""

    severity: Severity
    confidence: float
    factors: list[str]
    score: float

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "severity": self.severity.value,
            "severity_label": self.severity.label,
            "confidence": round(self.confidence, 2),
            "factors": self.factors,
            "score": round(self.score, 2),
        }


def classify_severity(
    timeline: list[TimelineEvent],
    knowledge_graph: KnowledgeGraph,
    impact: ImpactAssessment | None = None,
) -> ClassificationResult:
    """Classify incident severity based on duration, blast radius, and impact.

    Scoring system:
        0-20:  SEV4 (Low)
        21-45: SEV3 (Moderate)
        46-70: SEV2 (High)
        71+:   SEV1 (Critical)

    Args:
        timeline: Sorted list of timeline events.
        knowledge_graph: Extracted entity knowledge graph.
        impact: Optional pre-computed impact assessment.

    Returns:
        ClassificationResult with severity, confidence, and reasoning.
    """
    score = 0.0
    factors: list[str] = []

    duration_score, duration_factors = _score_duration(timeline)
    score += duration_score
    factors.extend(duration_factors)

    blast_score, blast_factors = _score_blast_radius(knowledge_graph)
    score += blast_score
    factors.extend(blast_factors)

    escalation_score, escalation_factors = _score_escalation(timeline)
    score += escalation_score
    factors.extend(escalation_factors)

    if impact:
        impact_score, impact_factors = _score_impact(impact)
        score += impact_score
        factors.extend(impact_factors)

    event_score, event_factors = _score_event_types(timeline)
    score += event_score
    factors.extend(event_factors)

    severity = _score_to_severity(score)

    total_possible = 100.0
    confidence = min(score / total_possible, 1.0) if score > 0 else 0.1

    return ClassificationResult(
        severity=severity,
        confidence=confidence,
        factors=factors,
        score=score,
    )


def assess_impact(
    timeline: list[TimelineEvent],
    knowledge_graph: KnowledgeGraph,
) -> ImpactAssessment:
    """Build an impact assessment from timeline and knowledge graph data.

    Infers customer impact, affected services/regions, and blast radius
    from the extracted entities and event patterns.
    """
    affected_services: list[str] = []
    affected_regions: list[str] = []

    for entity in knowledge_graph.get_entities_by_type(EntityType.SERVICE):
        if entity.name not in affected_services:
            affected_services.append(entity.name)

    for entity in knowledge_graph.get_entities_by_type(EntityType.REGION):
        if entity.name not in affected_regions:
            affected_regions.append(entity.name)

    duration_minutes = _calculate_duration_minutes(timeline)

    customer_facing = _is_customer_facing(affected_services, timeline)

    if len(affected_services) >= 5 or len(affected_regions) >= 3:
        blast_radius = "wide"
    elif len(affected_services) >= 2 or len(affected_regions) >= 2:
        blast_radius = "moderate"
    elif len(affected_services) >= 1:
        blast_radius = "narrow"
    else:
        blast_radius = "unknown"

    sla_breach = duration_minutes > 60 and customer_facing

    return ImpactAssessment(
        customer_facing=customer_facing,
        affected_services=affected_services,
        affected_regions=affected_regions,
        duration_minutes=duration_minutes,
        blast_radius=blast_radius,
        sla_breach=sla_breach,
    )


def _calculate_duration_minutes(timeline: list[TimelineEvent]) -> float:
    """Calculate incident duration in minutes from timeline."""
    if not timeline:
        return 0.0
    first = timeline[0].timestamp
    last = timeline[-1].timestamp
    delta = last - first
    return max(delta.total_seconds() / 60.0, 0.0)


def _score_duration(
    timeline: list[TimelineEvent],
) -> tuple[float, list[str]]:
    """Score based on incident duration."""
    duration = _calculate_duration_minutes(timeline)
    factors: list[str] = []

    if duration >= 240:
        score = 25.0
        factors.append(f"Duration {duration:.0f}min (>=4h: +25)")
    elif duration >= 120:
        score = 20.0
        factors.append(f"Duration {duration:.0f}min (>=2h: +20)")
    elif duration >= 60:
        score = 15.0
        factors.append(f"Duration {duration:.0f}min (>=1h: +15)")
    elif duration >= 30:
        score = 10.0
        factors.append(f"Duration {duration:.0f}min (>=30m: +10)")
    elif duration >= 10:
        score = 5.0
        factors.append(f"Duration {duration:.0f}min (>=10m: +5)")
    else:
        score = 0.0

    return score, factors


def _score_blast_radius(
    knowledge_graph: KnowledgeGraph,
) -> tuple[float, list[str]]:
    """Score based on number of affected services, hosts, and regions."""
    factors: list[str] = []
    score = 0.0

    services = knowledge_graph.get_entities_by_type(EntityType.SERVICE)
    if len(services) >= 5:
        score += 20.0
        factors.append(f"{len(services)} services affected (>=5: +20)")
    elif len(services) >= 3:
        score += 12.0
        factors.append(f"{len(services)} services affected (>=3: +12)")
    elif len(services) >= 1:
        score += 5.0
        factors.append(f"{len(services)} service(s) affected (+5)")

    hosts = knowledge_graph.get_entities_by_type(EntityType.HOST)
    if len(hosts) >= 10:
        score += 10.0
        factors.append(f"{len(hosts)} hosts affected (>=10: +10)")
    elif len(hosts) >= 3:
        score += 5.0
        factors.append(f"{len(hosts)} hosts affected (>=3: +5)")

    regions = knowledge_graph.get_entities_by_type(EntityType.REGION)
    if len(regions) >= 3:
        score += 15.0
        factors.append(f"{len(regions)} regions affected (>=3: +15)")
    elif len(regions) >= 2:
        score += 8.0
        factors.append(f"{len(regions)} regions affected (>=2: +8)")

    return score, factors


def _score_escalation(
    timeline: list[TimelineEvent],
) -> tuple[float, list[str]]:
    """Score based on escalation events."""
    factors: list[str] = []
    score = 0.0
    escalations = sum(1 for e in timeline if e.event_type == EventType.ESCALATION)
    if escalations >= 3:
        score += 15.0
        factors.append(f"{escalations} escalations (>=3: +15)")
    elif escalations >= 1:
        score += 8.0
        factors.append(f"{escalations} escalation(s) (+8)")

    return score, factors


def _score_impact(
    impact: ImpactAssessment,
) -> tuple[float, list[str]]:
    """Score based on pre-computed impact assessment."""
    factors: list[str] = []
    score = 0.0

    if impact.customer_facing:
        score += 15.0
        factors.append("Customer-facing impact (+15)")

    if impact.data_loss:
        score += 20.0
        factors.append("Data loss detected (+20)")

    if impact.revenue_impact:
        score += 15.0
        factors.append("Revenue impact (+15)")

    if impact.sla_breach:
        score += 10.0
        factors.append("SLA breach (+10)")

    return score, factors


def _score_event_types(
    timeline: list[TimelineEvent],
) -> tuple[float, list[str]]:
    """Score based on types of events in the timeline."""
    factors: list[str] = []
    score = 0.0

    has_rollback = any(e.event_type == EventType.ROLLBACK for e in timeline)
    if has_rollback:
        score += 5.0
        factors.append("Rollback performed (+5)")

    alert_count = sum(1 for e in timeline if e.event_type == EventType.ALERT_FIRED)
    if alert_count >= 10:
        score += 10.0
        factors.append(f"{alert_count} alerts fired (>=10: +10)")
    elif alert_count >= 5:
        score += 5.0
        factors.append(f"{alert_count} alerts fired (>=5: +5)")

    return score, factors


def _score_to_severity(score: float) -> Severity:
    """Map a numeric score to a severity level."""
    if score >= 71:
        return Severity.SEV1
    if score >= 46:
        return Severity.SEV2
    if score >= 21:
        return Severity.SEV3
    return Severity.SEV4


def _is_customer_facing(services: list[str], timeline: list[TimelineEvent]) -> bool:
    """Infer whether the incident is customer-facing."""
    customer_keywords = {
        "api",
        "gateway",
        "frontend",
        "web",
        "cdn",
        "auth",
        "payment",
        "billing",
        "checkout",
        "login",
        "signup",
        "portal",
        "dashboard",
        "mobile",
        "public",
    }
    for svc in services:
        for keyword in customer_keywords:
            if keyword in svc.lower():
                return True

    for event in timeline:
        lower = event.summary.lower() + " " + event.details.lower()
        if any(
            phrase in lower
            for phrase in [
                "customer",
                "user-facing",
                "user facing",
                "client impact",
                "production",
                "public endpoint",
            ]
        ):
            return True

    return False
