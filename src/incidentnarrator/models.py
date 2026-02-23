"""Data models for incident timelines, entities, and reports."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


class Severity(enum.Enum):
    """Incident severity classification."""

    SEV1 = "SEV1"
    SEV2 = "SEV2"
    SEV3 = "SEV3"
    SEV4 = "SEV4"

    @property
    def label(self) -> str:
        """Human-readable label for the severity level."""
        labels = {
            Severity.SEV1: "Critical",
            Severity.SEV2: "High",
            Severity.SEV3: "Moderate",
            Severity.SEV4: "Low",
        }
        return labels[self]


class EventSource(enum.Enum):
    """Source type for timeline events."""

    ALERT = "alert"
    PAGERDUTY = "pagerduty"
    SLACK = "slack"
    TEAMS = "teams"
    METRICS = "metrics"
    MANUAL = "manual"


class EventType(enum.Enum):
    """Classification of timeline event types."""

    ALERT_FIRED = "alert_fired"
    ALERT_RESOLVED = "alert_resolved"
    ESCALATION = "escalation"
    ACKNOWLEDGMENT = "acknowledgment"
    ACTION_TAKEN = "action_taken"
    COMMUNICATION = "communication"
    METRIC_ANOMALY = "metric_anomaly"
    STATUS_CHANGE = "status_change"
    DEPLOYMENT = "deployment"
    ROLLBACK = "rollback"
    INVESTIGATION = "investigation"
    MITIGATION = "mitigation"
    RESOLUTION = "resolution"
    UNKNOWN = "unknown"


class EntityType(enum.Enum):
    """Types of entities extracted from incident data."""

    SERVICE = "service"
    HOST = "host"
    ERROR_CODE = "error_code"
    PERSON = "person"
    ACTION = "action"
    METRIC = "metric"
    REGION = "region"
    TEAM = "team"


class ExportFormat(enum.Enum):
    """Supported export formats."""

    MARKDOWN = "markdown"
    JSON = "json"
    HTML = "html"
    JIRA = "jira"


@dataclass
class TimelineEvent:
    """A single event in the incident timeline."""

    timestamp: datetime
    source: EventSource
    event_type: EventType
    summary: str
    details: str = ""
    raw_data: dict[str, Any] = field(default_factory=dict)
    actor: str = ""
    service: str = ""
    severity_hint: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize event to dictionary."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "source": self.source.value,
            "event_type": self.event_type.value,
            "summary": self.summary,
            "details": self.details,
            "actor": self.actor,
            "service": self.service,
            "severity_hint": self.severity_hint,
        }


@dataclass
class Entity:
    """An extracted entity from incident data."""

    entity_type: EntityType
    name: str
    occurrences: int = 1
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    context: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize entity to dictionary."""
        return {
            "entity_type": self.entity_type.value,
            "name": self.name,
            "occurrences": self.occurrences,
            "first_seen": self.first_seen.isoformat() if self.first_seen else None,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "context": self.context,
        }


@dataclass
class KnowledgeGraph:
    """Incident knowledge graph built from extracted entities."""

    entities: list[Entity] = field(default_factory=list)
    relationships: list[tuple[str, str, str]] = field(default_factory=list)

    def add_entity(self, entity: Entity) -> None:
        """Add or merge an entity into the graph."""
        for existing in self.entities:
            if existing.entity_type == entity.entity_type and existing.name == entity.name:
                existing.occurrences += entity.occurrences
                if entity.first_seen and (
                    not existing.first_seen or entity.first_seen < existing.first_seen
                ):
                    existing.first_seen = entity.first_seen
                if entity.last_seen and (
                    not existing.last_seen or entity.last_seen > existing.last_seen
                ):
                    existing.last_seen = entity.last_seen
                existing.context.extend(entity.context)
                return
        self.entities.append(entity)

    def add_relationship(self, source: str, relation: str, target: str) -> None:
        """Add a relationship between two entities."""
        rel = (source, relation, target)
        if rel not in self.relationships:
            self.relationships.append(rel)

    def get_entities_by_type(self, entity_type: EntityType) -> list[Entity]:
        """Return all entities of a given type."""
        return [e for e in self.entities if e.entity_type == entity_type]

    def to_dict(self) -> dict[str, Any]:
        """Serialize knowledge graph to dictionary."""
        return {
            "entities": [e.to_dict() for e in self.entities],
            "relationships": [
                {"source": s, "relation": r, "target": t} for s, r, t in self.relationships
            ],
        }


@dataclass
class ImpactAssessment:
    """Assessment of incident impact."""

    customer_facing: bool = False
    affected_services: list[str] = field(default_factory=list)
    affected_regions: list[str] = field(default_factory=list)
    estimated_users_affected: int = 0
    data_loss: bool = False
    revenue_impact: bool = False
    sla_breach: bool = False
    duration_minutes: float = 0.0
    blast_radius: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        """Serialize impact assessment to dictionary."""
        return {
            "customer_facing": self.customer_facing,
            "affected_services": self.affected_services,
            "affected_regions": self.affected_regions,
            "estimated_users_affected": self.estimated_users_affected,
            "data_loss": self.data_loss,
            "revenue_impact": self.revenue_impact,
            "sla_breach": self.sla_breach,
            "duration_minutes": self.duration_minutes,
            "blast_radius": self.blast_radius,
        }


@dataclass
class RemediationStep:
    """A remediation step taken during the incident."""

    timestamp: datetime | None
    action: str
    actor: str = ""
    result: str = ""
    automated: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize remediation step to dictionary."""
        return {
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "action": self.action,
            "actor": self.actor,
            "result": self.result,
            "automated": self.automated,
        }


@dataclass
class ActionItem:
    """A follow-up action item from the incident."""

    title: str
    description: str
    owner: str = ""
    priority: str = "medium"
    due_date: str = ""
    status: str = "open"
    category: str = "prevention"

    def to_dict(self) -> dict[str, Any]:
        """Serialize action item to dictionary."""
        return {
            "title": self.title,
            "description": self.description,
            "owner": self.owner,
            "priority": self.priority,
            "due_date": self.due_date,
            "status": self.status,
            "category": self.category,
        }


@dataclass
class IncidentReport:
    """Complete incident report."""

    title: str
    incident_id: str
    severity: Severity
    timeline: list[TimelineEvent] = field(default_factory=list)
    knowledge_graph: KnowledgeGraph = field(default_factory=KnowledgeGraph)
    impact: ImpactAssessment = field(default_factory=ImpactAssessment)
    executive_summary: str = ""
    root_cause_analysis: str = ""
    remediation_steps: list[RemediationStep] = field(default_factory=list)
    follow_up_actions: list[ActionItem] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC).replace(tzinfo=None))
    resolved_at: datetime | None = None
    detection_time: datetime | None = None
    acknowledgment_time: datetime | None = None
    mitigation_time: datetime | None = None
    resolution_time: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize incident report to dictionary."""
        return {
            "title": self.title,
            "incident_id": self.incident_id,
            "severity": self.severity.value,
            "severity_label": self.severity.label,
            "timeline": [e.to_dict() for e in self.timeline],
            "knowledge_graph": self.knowledge_graph.to_dict(),
            "impact": self.impact.to_dict(),
            "executive_summary": self.executive_summary,
            "root_cause_analysis": self.root_cause_analysis,
            "remediation_steps": [s.to_dict() for s in self.remediation_steps],
            "follow_up_actions": [a.to_dict() for a in self.follow_up_actions],
            "created_at": self.created_at.isoformat(),
            "resolved_at": (self.resolved_at.isoformat() if self.resolved_at else None),
            "detection_time": (self.detection_time.isoformat() if self.detection_time else None),
            "acknowledgment_time": (
                self.acknowledgment_time.isoformat() if self.acknowledgment_time else None
            ),
            "mitigation_time": (self.mitigation_time.isoformat() if self.mitigation_time else None),
            "resolution_time": (self.resolution_time.isoformat() if self.resolution_time else None),
        }


@dataclass
class PostMortem:
    """Blameless post-mortem report."""

    incident_id: str
    title: str
    severity: Severity
    date: str
    duration_minutes: float
    what_happened: str
    root_cause: str
    contributing_factors: list[str] = field(default_factory=list)
    detection_method: str = ""
    response_summary: str = ""
    what_went_well: list[str] = field(default_factory=list)
    what_went_poorly: list[str] = field(default_factory=list)
    where_we_got_lucky: list[str] = field(default_factory=list)
    action_items: list[ActionItem] = field(default_factory=list)
    lessons_learned: list[str] = field(default_factory=list)
    timeline_summary: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize post-mortem to dictionary."""
        return {
            "incident_id": self.incident_id,
            "title": self.title,
            "severity": self.severity.value,
            "severity_label": self.severity.label,
            "date": self.date,
            "duration_minutes": self.duration_minutes,
            "what_happened": self.what_happened,
            "root_cause": self.root_cause,
            "contributing_factors": self.contributing_factors,
            "detection_method": self.detection_method,
            "response_summary": self.response_summary,
            "what_went_well": self.what_went_well,
            "what_went_poorly": self.what_went_poorly,
            "where_we_got_lucky": self.where_we_got_lucky,
            "action_items": [a.to_dict() for a in self.action_items],
            "lessons_learned": self.lessons_learned,
            "timeline_summary": self.timeline_summary,
        }
