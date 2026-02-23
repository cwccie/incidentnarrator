"""Shared test fixtures for IncidentNarrator."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from incidentnarrator.models import (
    TimelineEvent,
)


@pytest.fixture()
def sample_alert_data() -> list[dict[str, Any]]:
    """Return sample alert timeline data."""
    base_time = datetime(2026, 1, 15, 14, 30, 0)
    return [
        {
            "timestamp": base_time.isoformat() + "Z",
            "type": "alert_fired",
            "summary": "High CPU on api-gateway-prod-1",
            "service": "api-gateway",
            "severity": "critical",
            "details": "CPU utilization at 98% for 5 minutes",
            "actor": "",
        },
        {
            "timestamp": (base_time + timedelta(minutes=2)).isoformat() + "Z",
            "type": "acknowledged",
            "summary": "Alert acknowledged by on-call engineer",
            "service": "api-gateway",
            "severity": "critical",
            "actor": "alice",
        },
        {
            "timestamp": (base_time + timedelta(minutes=5)).isoformat() + "Z",
            "type": "escalation",
            "summary": "Escalated to platform team",
            "service": "api-gateway",
            "severity": "critical",
            "actor": "alice",
        },
        {
            "timestamp": (base_time + timedelta(minutes=10)).isoformat() + "Z",
            "type": "investigation",
            "summary": "Investigating root cause - recent deployment suspected",
            "service": "api-gateway",
            "actor": "bob",
            "details": "Deployment d-20260115 rolled out 30 minutes ago",
        },
        {
            "timestamp": (base_time + timedelta(minutes=15)).isoformat() + "Z",
            "type": "deployment",
            "summary": "Identified deployment d-20260115 as trigger",
            "service": "api-gateway",
            "actor": "bob",
        },
        {
            "timestamp": (base_time + timedelta(minutes=20)).isoformat() + "Z",
            "type": "rollback",
            "summary": "Rolled back deployment d-20260115",
            "service": "api-gateway",
            "actor": "bob",
            "details": "Rollback to previous version initiated",
        },
        {
            "timestamp": (base_time + timedelta(minutes=25)).isoformat() + "Z",
            "type": "mitigation",
            "summary": "CPU levels returning to normal after rollback",
            "service": "api-gateway",
            "actor": "bob",
        },
        {
            "timestamp": (base_time + timedelta(minutes=35)).isoformat() + "Z",
            "type": "resolved",
            "summary": "Incident resolved - all metrics nominal",
            "service": "api-gateway",
            "actor": "alice",
        },
    ]


@pytest.fixture()
def sample_pagerduty_data() -> list[dict[str, Any]]:
    """Return sample PagerDuty incident data."""
    return [
        {
            "incident": {
                "created_at": "2026-01-15T14:30:00Z",
                "status": "triggered",
                "title": "High error rate on payment-service",
                "description": "Error rate exceeded 5% threshold",
                "service": {"summary": "payment-service"},
                "urgency": "high",
                "assignments": [{"assignee": {"summary": "carol"}}],
            }
        },
        {
            "incident": {
                "created_at": "2026-01-15T14:45:00Z",
                "status": "acknowledged",
                "title": "High error rate on payment-service",
                "service": {"summary": "payment-service"},
                "urgency": "high",
                "assignments": [{"assignee": {"summary": "carol"}}],
            }
        },
        {
            "incident": {
                "created_at": "2026-01-15T15:30:00Z",
                "status": "resolved",
                "title": "High error rate on payment-service",
                "service": {"summary": "payment-service"},
                "urgency": "high",
                "assignments": [],
            }
        },
    ]


@pytest.fixture()
def sample_slack_data() -> list[dict[str, Any]]:
    """Return sample Slack chat log data."""
    return [
        {
            "ts": "2026-01-15T14:32:00Z",
            "user": "alice",
            "text": "Seeing elevated 500 errors on the API gateway, investigating now",
        },
        {
            "ts": "2026-01-15T14:35:00Z",
            "user": "bob",
            "text": "I see it too - looks like a deployment went out at 14:00",
        },
        {
            "ts": "2026-01-15T14:40:00Z",
            "user": "carol",
            "text": "Escalating to the platform team, this is affecting customers",
        },
        {
            "ts": "2026-01-15T14:50:00Z",
            "user": "bob",
            "text": "Rolling back the deployment now",
        },
        {
            "ts": "2026-01-15T15:00:00Z",
            "user": "alice",
            "text": "Rollback complete, error rates dropping. Looks like we fixed it.",
        },
    ]


@pytest.fixture()
def sample_teams_data() -> list[dict[str, Any]]:
    """Return sample Teams chat log data."""
    return [
        {
            "createdDateTime": "2026-01-15T14:33:00Z",
            "from": {"user": {"displayName": "dave"}},
            "body": {"content": "Database connection pool exhausted on db-primary"},
        },
        {
            "createdDateTime": "2026-01-15T14:38:00Z",
            "from": {"user": {"displayName": "eve"}},
            "body": {"content": "Restarting the connection pool manager"},
        },
    ]


@pytest.fixture()
def sample_metrics_data() -> list[dict[str, Any]]:
    """Return sample metrics snapshot data."""
    return [
        {
            "timestamp": "2026-01-15T14:30:00Z",
            "metric": "cpu_utilization",
            "value": 98.5,
            "threshold": 90,
            "service": "api-gateway",
            "host": "api-prod-1",
        },
        {
            "timestamp": "2026-01-15T14:30:00Z",
            "metric": "error_rate",
            "value": 12.3,
            "threshold": 5.0,
            "service": "api-gateway",
            "host": "api-prod-1",
        },
        {
            "timestamp": "2026-01-15T14:30:00Z",
            "metric": "latency_p99",
            "value": 250,
            "threshold": 500,
            "service": "api-gateway",
            "host": "api-prod-2",
        },
    ]


@pytest.fixture()
def sample_timeline(sample_alert_data: list[dict[str, Any]]) -> list[TimelineEvent]:
    """Return a parsed sample timeline."""
    from incidentnarrator.parsers import parse_alert_timeline

    return parse_alert_timeline(sample_alert_data)


@pytest.fixture()
def alert_json_file(sample_alert_data: list[dict[str, Any]], tmp_path: Path) -> Path:
    """Write sample alert data to a temporary JSON file."""
    filepath = tmp_path / "alerts.json"
    filepath.write_text(json.dumps(sample_alert_data))
    return filepath


@pytest.fixture()
def slack_json_file(sample_slack_data: list[dict[str, Any]], tmp_path: Path) -> Path:
    """Write sample Slack data to a temporary JSON file."""
    filepath = tmp_path / "slack.json"
    filepath.write_text(json.dumps(sample_slack_data))
    return filepath


@pytest.fixture()
def metrics_json_file(sample_metrics_data: list[dict[str, Any]], tmp_path: Path) -> Path:
    """Write sample metrics data to a temporary JSON file."""
    filepath = tmp_path / "metrics.json"
    filepath.write_text(json.dumps(sample_metrics_data))
    return filepath


@pytest.fixture()
def large_incident_data() -> list[dict[str, Any]]:
    """Return a large incident dataset for SEV1 classification testing."""
    base_time = datetime(2026, 1, 15, 10, 0, 0)
    events: list[dict[str, Any]] = []

    events.append(
        {
            "timestamp": base_time.isoformat() + "Z",
            "type": "alert_fired",
            "summary": "Complete API gateway failure in us-east-1",
            "service": "api-gateway",
            "severity": "critical",
        }
    )

    svcs = ["auth-service", "payment-service", "user-service", "cdn-proxy", "cache-layer"]
    regions = ["us-east-1", "us-west-2", "eu-west-1"]
    for i in range(12):
        events.append(
            {
                "timestamp": (base_time + timedelta(minutes=i * 2)).isoformat() + "Z",
                "type": "alert_fired",
                "summary": f"Service {svcs[i % 5]} degraded in {regions[i % 3]}",
                "service": svcs[i % 5],
            }
        )

    for i in range(4):
        events.append(
            {
                "timestamp": (base_time + timedelta(minutes=30 + i * 15)).isoformat() + "Z",
                "type": "escalation",
                "summary": f"Escalation level {i + 1}",
                "actor": f"manager-{i}",
            }
        )

    events.append(
        {
            "timestamp": (base_time + timedelta(hours=5)).isoformat() + "Z",
            "type": "resolved",
            "summary": "All services recovered",
        }
    )

    return events
