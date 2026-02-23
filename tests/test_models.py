"""Tests for data models."""

from __future__ import annotations

from datetime import datetime

from incidentnarrator.models import (
    Entity,
    EntityType,
    EventSource,
    EventType,
    IncidentReport,
    KnowledgeGraph,
    Severity,
    TimelineEvent,
)


class TestSeverity:
    """Tests for Severity enum."""

    def test_severity_values(self) -> None:
        assert Severity.SEV1.value == "SEV1"
        assert Severity.SEV4.value == "SEV4"

    def test_severity_labels(self) -> None:
        assert Severity.SEV1.label == "Critical"
        assert Severity.SEV2.label == "High"
        assert Severity.SEV3.label == "Moderate"
        assert Severity.SEV4.label == "Low"


class TestTimelineEvent:
    """Tests for TimelineEvent model."""

    def test_to_dict(self) -> None:
        event = TimelineEvent(
            timestamp=datetime(2026, 1, 15, 14, 30, 0),
            source=EventSource.ALERT,
            event_type=EventType.ALERT_FIRED,
            summary="High CPU alert",
            actor="alice",
            service="api-gateway",
        )
        result = event.to_dict()
        assert result["timestamp"] == "2026-01-15T14:30:00"
        assert result["source"] == "alert"
        assert result["event_type"] == "alert_fired"
        assert result["summary"] == "High CPU alert"
        assert result["actor"] == "alice"
        assert result["service"] == "api-gateway"

    def test_default_fields(self) -> None:
        event = TimelineEvent(
            timestamp=datetime(2026, 1, 15),
            source=EventSource.MANUAL,
            event_type=EventType.UNKNOWN,
            summary="Test",
        )
        assert event.details == ""
        assert event.actor == ""
        assert event.service == ""
        assert event.raw_data == {}


class TestKnowledgeGraph:
    """Tests for KnowledgeGraph model."""

    def test_add_entity(self) -> None:
        graph = KnowledgeGraph()
        entity = Entity(entity_type=EntityType.SERVICE, name="api-gateway")
        graph.add_entity(entity)
        assert len(graph.entities) == 1
        assert graph.entities[0].name == "api-gateway"

    def test_merge_duplicate_entity(self) -> None:
        graph = KnowledgeGraph()
        ts1 = datetime(2026, 1, 15, 14, 0)
        ts2 = datetime(2026, 1, 15, 15, 0)
        graph.add_entity(
            Entity(
                entity_type=EntityType.SERVICE,
                name="api-gateway",
                occurrences=1,
                first_seen=ts1,
                last_seen=ts1,
                context=["first"],
            )
        )
        graph.add_entity(
            Entity(
                entity_type=EntityType.SERVICE,
                name="api-gateway",
                occurrences=1,
                first_seen=ts2,
                last_seen=ts2,
                context=["second"],
            )
        )
        assert len(graph.entities) == 1
        assert graph.entities[0].occurrences == 2
        assert graph.entities[0].first_seen == ts1
        assert graph.entities[0].last_seen == ts2
        assert len(graph.entities[0].context) == 2

    def test_add_relationship(self) -> None:
        graph = KnowledgeGraph()
        graph.add_relationship("alice", "responded_to", "api-gateway")
        assert len(graph.relationships) == 1
        assert graph.relationships[0] == ("alice", "responded_to", "api-gateway")

    def test_no_duplicate_relationships(self) -> None:
        graph = KnowledgeGraph()
        graph.add_relationship("alice", "responded_to", "api-gateway")
        graph.add_relationship("alice", "responded_to", "api-gateway")
        assert len(graph.relationships) == 1

    def test_get_entities_by_type(self) -> None:
        graph = KnowledgeGraph()
        graph.add_entity(Entity(entity_type=EntityType.SERVICE, name="svc-a"))
        graph.add_entity(Entity(entity_type=EntityType.HOST, name="host-1"))
        graph.add_entity(Entity(entity_type=EntityType.SERVICE, name="svc-b"))
        services = graph.get_entities_by_type(EntityType.SERVICE)
        assert len(services) == 2

    def test_to_dict(self) -> None:
        graph = KnowledgeGraph()
        graph.add_entity(Entity(entity_type=EntityType.SERVICE, name="svc"))
        graph.add_relationship("a", "rel", "b")
        result = graph.to_dict()
        assert "entities" in result
        assert "relationships" in result
        assert len(result["entities"]) == 1
        assert result["relationships"][0]["source"] == "a"


class TestIncidentReport:
    """Tests for IncidentReport model."""

    def test_to_dict_minimal(self) -> None:
        report = IncidentReport(
            title="Test Incident",
            incident_id="INC-001",
            severity=Severity.SEV3,
        )
        result = report.to_dict()
        assert result["title"] == "Test Incident"
        assert result["incident_id"] == "INC-001"
        assert result["severity"] == "SEV3"
        assert result["severity_label"] == "Moderate"
        assert result["timeline"] == []
        assert result["resolved_at"] is None
