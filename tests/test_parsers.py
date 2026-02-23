"""Tests for timeline parsers."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from incidentnarrator.models import EventSource, EventType
from incidentnarrator.parsers import (
    build_unified_timeline,
    load_and_parse_file,
    parse_alert_timeline,
    parse_metrics_snapshot,
    parse_pagerduty_incidents,
    parse_slack_log,
    parse_teams_log,
)


class TestParseAlertTimeline:
    """Tests for alert timeline parsing."""

    def test_basic_parsing(self, sample_alert_data: list[dict[str, Any]]) -> None:
        events = parse_alert_timeline(sample_alert_data)
        assert len(events) == 8
        assert events[0].source == EventSource.ALERT
        assert events[0].event_type == EventType.ALERT_FIRED
        assert events[0].service == "api-gateway"

    def test_event_type_classification(self, sample_alert_data: list[dict[str, Any]]) -> None:
        events = parse_alert_timeline(sample_alert_data)
        types = [e.event_type for e in events]
        assert EventType.ALERT_FIRED in types
        assert EventType.ACKNOWLEDGMENT in types
        assert EventType.ESCALATION in types
        assert EventType.ROLLBACK in types

    def test_timestamp_parsing(self, sample_alert_data: list[dict[str, Any]]) -> None:
        events = parse_alert_timeline(sample_alert_data)
        assert events[0].timestamp == datetime(2026, 1, 15, 14, 30, 0)

    def test_malformed_entry_skipped(self) -> None:
        data = [
            {"summary": "no timestamp"},
            {
                "timestamp": "2026-01-15T14:30:00Z",
                "summary": "valid",
                "type": "alert_fired",
            },
        ]
        events = parse_alert_timeline(data)
        assert len(events) == 1

    def test_empty_input(self) -> None:
        events = parse_alert_timeline([])
        assert events == []


class TestParsePagerDuty:
    """Tests for PagerDuty parsing."""

    def test_basic_parsing(self, sample_pagerduty_data: list[dict[str, Any]]) -> None:
        events = parse_pagerduty_incidents(sample_pagerduty_data)
        assert len(events) == 3
        assert events[0].source == EventSource.PAGERDUTY
        assert events[0].service == "payment-service"

    def test_assignee_extraction(self, sample_pagerduty_data: list[dict[str, Any]]) -> None:
        events = parse_pagerduty_incidents(sample_pagerduty_data)
        assert events[0].actor == "carol"

    def test_status_mapping(self, sample_pagerduty_data: list[dict[str, Any]]) -> None:
        events = parse_pagerduty_incidents(sample_pagerduty_data)
        assert events[0].event_type == EventType.ALERT_FIRED
        assert events[1].event_type == EventType.ACKNOWLEDGMENT
        assert events[2].event_type == EventType.ALERT_RESOLVED


class TestParseSlack:
    """Tests for Slack chat log parsing."""

    def test_basic_parsing(self, sample_slack_data: list[dict[str, Any]]) -> None:
        events = parse_slack_log(sample_slack_data)
        assert len(events) == 5
        assert events[0].source == EventSource.SLACK
        assert events[0].actor == "alice"

    def test_text_inference(self, sample_slack_data: list[dict[str, Any]]) -> None:
        events = parse_slack_log(sample_slack_data)
        escalation_events = [e for e in events if e.event_type == EventType.ESCALATION]
        assert len(escalation_events) >= 1


class TestParseTeams:
    """Tests for Teams chat log parsing."""

    def test_basic_parsing(self, sample_teams_data: list[dict[str, Any]]) -> None:
        events = parse_teams_log(sample_teams_data)
        assert len(events) == 2
        assert events[0].source == EventSource.TEAMS
        assert events[0].actor == "dave"


class TestParseMetrics:
    """Tests for metrics snapshot parsing."""

    def test_basic_parsing(self, sample_metrics_data: list[dict[str, Any]]) -> None:
        events = parse_metrics_snapshot(sample_metrics_data)
        assert len(events) == 3

    def test_anomaly_detection(self, sample_metrics_data: list[dict[str, Any]]) -> None:
        events = parse_metrics_snapshot(sample_metrics_data)
        anomalies = [e for e in events if e.event_type == EventType.METRIC_ANOMALY]
        assert len(anomalies) == 2
        normal = [e for e in events if e.event_type == EventType.STATUS_CHANGE]
        assert len(normal) == 1


class TestBuildUnifiedTimeline:
    """Tests for unified timeline building."""

    def test_merge_and_sort(
        self,
        sample_alert_data: list[dict[str, Any]],
        sample_slack_data: list[dict[str, Any]],
    ) -> None:
        alerts = parse_alert_timeline(sample_alert_data)
        slack = parse_slack_log(sample_slack_data)
        unified = build_unified_timeline([alerts, slack])
        assert len(unified) == len(alerts) + len(slack)
        timestamps = [e.timestamp for e in unified]
        assert timestamps == sorted(timestamps)

    def test_empty_lists(self) -> None:
        unified = build_unified_timeline([[], []])
        assert unified == []


class TestLoadAndParseFile:
    """Tests for file loading and parsing."""

    def test_load_alert_file(self, alert_json_file: Path) -> None:
        events = load_and_parse_file(alert_json_file, "alert")
        assert len(events) == 8

    def test_file_not_found(self) -> None:
        with pytest.raises(FileNotFoundError):
            load_and_parse_file("/nonexistent/file.json", "alert")

    def test_unknown_source_type(self, alert_json_file: Path) -> None:
        with pytest.raises(ValueError, match="Unknown source type"):
            load_and_parse_file(alert_json_file, "invalid_source")
