"""Tests for narrative generation."""

from __future__ import annotations

from incidentnarrator.models import (
    IncidentReport,
    PostMortem,
    Severity,
    TimelineEvent,
)
from incidentnarrator.narrator import generate_postmortem, generate_report


class TestGenerateReport:
    """Tests for incident report generation."""

    def test_generates_complete_report(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        assert isinstance(report, IncidentReport)
        assert report.title
        assert report.incident_id
        assert report.severity in Severity
        assert len(report.timeline) > 0
        assert report.executive_summary
        assert report.root_cause_analysis

    def test_custom_incident_id_and_title(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(
            sample_timeline,
            incident_id="INC-CUSTOM-001",
            title="Custom Incident Title",
        )
        assert report.incident_id == "INC-CUSTOM-001"
        assert report.title == "Custom Incident Title"

    def test_empty_timeline_returns_minimal_report(self) -> None:
        report = generate_report([])
        assert report.severity == Severity.SEV4
        assert report.title == "Empty Incident"

    def test_milestone_times_set(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        assert report.detection_time is not None
        assert report.acknowledgment_time is not None

    def test_remediation_steps_extracted(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        assert len(report.remediation_steps) > 0

    def test_follow_up_actions_generated(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        assert len(report.follow_up_actions) > 0

    def test_knowledge_graph_populated(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        assert len(report.knowledge_graph.entities) > 0


class TestGeneratePostMortem:
    """Tests for post-mortem generation."""

    def test_generates_postmortem(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        pm = generate_postmortem(report)
        assert isinstance(pm, PostMortem)
        assert pm.incident_id == report.incident_id
        assert pm.what_happened
        assert pm.root_cause
        assert len(pm.what_went_well) > 0
        assert len(pm.what_went_poorly) > 0
        assert len(pm.where_we_got_lucky) > 0

    def test_postmortem_timeline_summary(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        pm = generate_postmortem(report)
        assert len(pm.timeline_summary) > 0
        assert "time" in pm.timeline_summary[0]
        assert "event" in pm.timeline_summary[0]

    def test_postmortem_to_dict(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        pm = generate_postmortem(report)
        d = pm.to_dict()
        assert "what_happened" in d
        assert "root_cause" in d
        assert "lessons_learned" in d
        assert "action_items" in d
