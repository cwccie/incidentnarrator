"""Tests for entity extraction."""

from __future__ import annotations

from datetime import datetime

from incidentnarrator.entities import extract_entities
from incidentnarrator.models import (
    EntityType,
    EventSource,
    EventType,
    TimelineEvent,
)


class TestExtractEntities:
    """Tests for entity extraction from timeline events."""

    def test_extract_services(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        services = graph.get_entities_by_type(EntityType.SERVICE)
        service_names = [s.name for s in services]
        assert "api-gateway" in service_names

    def test_extract_people(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        people = graph.get_entities_by_type(EntityType.PERSON)
        person_names = [p.name for p in people]
        assert "alice" in person_names
        assert "bob" in person_names

    def test_extract_actions(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        actions = graph.get_entities_by_type(EntityType.ACTION)
        action_names = [a.name.lower() for a in actions]
        assert any("rollback" in name or "rolled back" in name for name in action_names)

    def test_extract_hosts_from_text(self) -> None:
        events = [
            TimelineEvent(
                timestamp=datetime(2026, 1, 15, 14, 0),
                source=EventSource.ALERT,
                event_type=EventType.ALERT_FIRED,
                summary="Alert on web-prod-1.example.com",
            ),
        ]
        graph = extract_entities(events)
        hosts = graph.get_entities_by_type(EntityType.HOST)
        host_names = [h.name for h in hosts]
        assert any("web-prod-1.example.com" in name for name in host_names)

    def test_extract_error_codes(self) -> None:
        events = [
            TimelineEvent(
                timestamp=datetime(2026, 1, 15, 14, 0),
                source=EventSource.ALERT,
                event_type=EventType.ALERT_FIRED,
                summary="HTTP 503 errors on gateway, ERR_5001 detected",
            ),
        ]
        graph = extract_entities(events)
        errors = graph.get_entities_by_type(EntityType.ERROR_CODE)
        error_names = [e.name for e in errors]
        assert "503" in error_names
        assert "ERR_5001" in error_names

    def test_extract_regions(self) -> None:
        events = [
            TimelineEvent(
                timestamp=datetime(2026, 1, 15, 14, 0),
                source=EventSource.ALERT,
                event_type=EventType.ALERT_FIRED,
                summary="Outage in us-east-1 and eu-west-1",
            ),
        ]
        graph = extract_entities(events)
        regions = graph.get_entities_by_type(EntityType.REGION)
        region_names = [r.name for r in regions]
        assert "us-east-1" in region_names
        assert "eu-west-1" in region_names

    def test_build_relationships(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        assert len(graph.relationships) > 0
        rel_strings = [f"{s}-{r}-{t}" for s, r, t in graph.relationships]
        assert any("responded_to" in r for r in rel_strings)

    def test_empty_timeline(self) -> None:
        graph = extract_entities([])
        assert len(graph.entities) == 0
        assert len(graph.relationships) == 0

    def test_entity_occurrence_counting(self) -> None:
        events = [
            TimelineEvent(
                timestamp=datetime(2026, 1, 15, 14, 0),
                source=EventSource.ALERT,
                event_type=EventType.ALERT_FIRED,
                summary="Alert on api-gateway",
                service="api-gateway",
            ),
            TimelineEvent(
                timestamp=datetime(2026, 1, 15, 14, 5),
                source=EventSource.ALERT,
                event_type=EventType.ALERT_FIRED,
                summary="Another alert on api-gateway",
                service="api-gateway",
            ),
        ]
        graph = extract_entities(events)
        gw_entities = [
            e for e in graph.get_entities_by_type(EntityType.SERVICE) if e.name == "api-gateway"
        ]
        assert len(gw_entities) == 1
        assert gw_entities[0].occurrences >= 2
