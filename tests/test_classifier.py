"""Tests for severity classification."""

from __future__ import annotations

from typing import Any

from incidentnarrator.classifier import (
    ClassificationResult,
    assess_impact,
    classify_severity,
)
from incidentnarrator.entities import extract_entities
from incidentnarrator.models import (
    ImpactAssessment,
    Severity,
    TimelineEvent,
)
from incidentnarrator.parsers import parse_alert_timeline


class TestClassifySeverity:
    """Tests for severity classification."""

    def test_moderate_incident(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        result = classify_severity(sample_timeline, graph)
        assert isinstance(result, ClassificationResult)
        assert result.severity in (Severity.SEV3, Severity.SEV4, Severity.SEV2)
        assert result.confidence > 0
        assert len(result.factors) > 0

    def test_sev1_large_incident(self, large_incident_data: list[dict[str, Any]]) -> None:
        events = parse_alert_timeline(large_incident_data)
        graph = extract_entities(events)
        impact = assess_impact(events, graph)
        result = classify_severity(events, graph, impact)
        assert result.severity in (Severity.SEV1, Severity.SEV2)
        assert result.score >= 46

    def test_sev4_minimal_incident(self) -> None:
        events = parse_alert_timeline(
            [
                {
                    "timestamp": "2026-01-15T14:30:00Z",
                    "type": "alert_fired",
                    "summary": "Minor disk usage warning",
                    "service": "backup-service",
                },
                {
                    "timestamp": "2026-01-15T14:32:00Z",
                    "type": "resolved",
                    "summary": "Disk usage back to normal",
                    "service": "backup-service",
                },
            ]
        )
        graph = extract_entities(events)
        result = classify_severity(events, graph)
        assert result.severity == Severity.SEV4

    def test_classification_result_to_dict(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        result = classify_severity(sample_timeline, graph)
        d = result.to_dict()
        assert "severity" in d
        assert "confidence" in d
        assert "factors" in d
        assert "score" in d

    def test_empty_timeline(self) -> None:
        from incidentnarrator.models import KnowledgeGraph

        graph = KnowledgeGraph()
        result = classify_severity([], graph)
        assert result.severity == Severity.SEV4


class TestAssessImpact:
    """Tests for impact assessment."""

    def test_basic_assessment(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        impact = assess_impact(sample_timeline, graph)
        assert isinstance(impact, ImpactAssessment)
        assert impact.duration_minutes > 0
        assert len(impact.affected_services) > 0

    def test_customer_facing_detection(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        impact = assess_impact(sample_timeline, graph)
        assert isinstance(impact.customer_facing, bool)

    def test_to_dict(self, sample_timeline: list[TimelineEvent]) -> None:
        graph = extract_entities(sample_timeline)
        impact = assess_impact(sample_timeline, graph)
        d = impact.to_dict()
        assert "customer_facing" in d
        assert "duration_minutes" in d
        assert "blast_radius" in d
