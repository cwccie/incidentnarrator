"""Parsers for ingesting alert timelines, chat logs, and metrics snapshots."""

from __future__ import annotations

import contextlib
import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from incidentnarrator.models import EventSource, EventType, TimelineEvent

logger = logging.getLogger(__name__)

_EVENT_TYPE_MAP: dict[str, EventType] = {
    "alert_fired": EventType.ALERT_FIRED,
    "alert_resolved": EventType.ALERT_RESOLVED,
    "triggered": EventType.ALERT_FIRED,
    "resolved": EventType.ALERT_RESOLVED,
    "acknowledged": EventType.ACKNOWLEDGMENT,
    "escalated": EventType.ESCALATION,
    "escalation": EventType.ESCALATION,
    "deployment": EventType.DEPLOYMENT,
    "rollback": EventType.ROLLBACK,
    "investigation": EventType.INVESTIGATION,
    "mitigation": EventType.MITIGATION,
    "resolution": EventType.RESOLUTION,
    "action": EventType.ACTION_TAKEN,
    "status_change": EventType.STATUS_CHANGE,
    "anomaly": EventType.METRIC_ANOMALY,
}


def _parse_timestamp(value: str) -> datetime:
    """Parse a timestamp string into a datetime object.

    Supports ISO 8601 with and without timezone, and common formats.
    """
    value = value.strip()
    formats = [
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(value, fmt)
            return dt.replace(tzinfo=None) if dt.tzinfo else dt
        except ValueError:
            continue
    msg = f"Unable to parse timestamp: {value}"
    raise ValueError(msg)


def _classify_event_type(raw_type: str) -> EventType:
    """Map a raw event type string to an EventType enum value."""
    normalized = raw_type.lower().strip().replace(" ", "_").replace("-", "_")
    return _EVENT_TYPE_MAP.get(normalized, EventType.UNKNOWN)


def parse_alert_timeline(data: list[dict[str, Any]]) -> list[TimelineEvent]:
    """Parse a JSON alert timeline into TimelineEvent objects.

    Expected format: list of dicts with at minimum 'timestamp' and 'summary'.
    Optional fields: 'type', 'details', 'service', 'severity', 'actor'.
    """
    events: list[TimelineEvent] = []
    for entry in data:
        try:
            timestamp = _parse_timestamp(str(entry["timestamp"]))
            event_type = _classify_event_type(entry.get("type", "unknown"))
            event = TimelineEvent(
                timestamp=timestamp,
                source=EventSource.ALERT,
                event_type=event_type,
                summary=str(entry.get("summary", "")),
                details=str(entry.get("details", "")),
                raw_data=entry,
                actor=str(entry.get("actor", "")),
                service=str(entry.get("service", "")),
                severity_hint=str(entry.get("severity", "")),
            )
            events.append(event)
        except (KeyError, ValueError) as exc:
            logger.warning("Skipping malformed alert entry: %s (%s)", entry, exc)
    return events


def parse_pagerduty_incidents(data: list[dict[str, Any]]) -> list[TimelineEvent]:
    """Parse PagerDuty incident payloads into TimelineEvent objects.

    Handles PagerDuty webhook format with 'incident' nested objects.
    """
    events: list[TimelineEvent] = []
    for entry in data:
        try:
            incident = entry.get("incident", entry)
            timestamp_str = str(incident.get("created_at", incident.get("timestamp", "")))
            timestamp = _parse_timestamp(timestamp_str)
            status = str(incident.get("status", "triggered"))
            event_type = _classify_event_type(status)
            service_data = incident.get("service", {})
            service_name = (
                service_data.get("summary", "")
                if isinstance(service_data, dict)
                else str(service_data)
            )
            urgency = str(incident.get("urgency", ""))
            assignees = incident.get("assignments", [])
            actor = ""
            if assignees and isinstance(assignees, list):
                first = assignees[0]
                if isinstance(first, dict):
                    assignee = first.get("assignee", {})
                    actor = str(assignee.get("summary", ""))

            event = TimelineEvent(
                timestamp=timestamp,
                source=EventSource.PAGERDUTY,
                event_type=event_type,
                summary=str(incident.get("title", incident.get("summary", ""))),
                details=str(incident.get("description", "")),
                raw_data=entry,
                actor=actor,
                service=service_name,
                severity_hint=urgency,
            )
            events.append(event)
        except (KeyError, ValueError) as exc:
            logger.warning("Skipping malformed PagerDuty entry: %s (%s)", entry, exc)
    return events


def parse_slack_log(data: list[dict[str, Any]]) -> list[TimelineEvent]:
    """Parse Slack-style chat log messages into TimelineEvent objects.

    Expected format: list of dicts with 'ts' or 'timestamp', 'user', 'text'.
    """
    events: list[TimelineEvent] = []
    for entry in data:
        try:
            ts_raw = entry.get("ts", entry.get("timestamp", ""))
            if isinstance(ts_raw, (int, float)):
                timestamp = datetime.fromtimestamp(float(ts_raw), tz=UTC).replace(tzinfo=None)
            else:
                ts_str = str(ts_raw)
                if "." in ts_str and len(ts_str.split(".")[0]) <= 10:
                    try:
                        dt = datetime.fromtimestamp(float(ts_str), tz=UTC)
                        timestamp = dt.replace(tzinfo=None)
                    except (ValueError, OSError):
                        timestamp = _parse_timestamp(ts_str)
                else:
                    timestamp = _parse_timestamp(ts_str)

            text = str(entry.get("text", ""))
            user = str(entry.get("user", entry.get("username", "")))

            event_type = _infer_event_type_from_text(text)

            event = TimelineEvent(
                timestamp=timestamp,
                source=EventSource.SLACK,
                event_type=event_type,
                summary=text[:200] if len(text) > 200 else text,
                details=text,
                raw_data=entry,
                actor=user,
            )
            events.append(event)
        except (KeyError, ValueError) as exc:
            logger.warning("Skipping malformed Slack entry: %s (%s)", entry, exc)
    return events


def parse_teams_log(data: list[dict[str, Any]]) -> list[TimelineEvent]:
    """Parse Teams-style chat log messages into TimelineEvent objects.

    Expected format: list of dicts with 'createdDateTime' or 'timestamp',
    'from', 'body'.
    """
    events: list[TimelineEvent] = []
    for entry in data:
        try:
            ts_raw = entry.get("createdDateTime", entry.get("timestamp", ""))
            timestamp = _parse_timestamp(str(ts_raw))

            body = entry.get("body", {})
            text = str(body.get("content", "")) if isinstance(body, dict) else str(body)

            from_data = entry.get("from", {})
            if isinstance(from_data, dict):
                user_data = from_data.get("user", {})
                if isinstance(user_data, dict):
                    user = str(user_data.get("displayName", ""))
                else:
                    user = str(user_data)
            else:
                user = str(from_data)

            event_type = _infer_event_type_from_text(text)

            event = TimelineEvent(
                timestamp=timestamp,
                source=EventSource.TEAMS,
                event_type=event_type,
                summary=text[:200] if len(text) > 200 else text,
                details=text,
                raw_data=entry,
                actor=user,
            )
            events.append(event)
        except (KeyError, ValueError) as exc:
            logger.warning("Skipping malformed Teams entry: %s (%s)", entry, exc)
    return events


def parse_metrics_snapshot(data: list[dict[str, Any]]) -> list[TimelineEvent]:
    """Parse metrics snapshot data into TimelineEvent objects.

    Expected format: list of dicts with 'timestamp', 'metric', 'value',
    optional 'threshold', 'service', 'host'.
    """
    events: list[TimelineEvent] = []
    for entry in data:
        try:
            timestamp = _parse_timestamp(str(entry["timestamp"]))
            metric = str(entry.get("metric", "unknown_metric"))
            value = entry.get("value", 0)
            threshold = entry.get("threshold")
            service = str(entry.get("service", ""))
            host = str(entry.get("host", ""))

            summary = f"{metric} = {value}"
            if threshold is not None:
                summary += f" (threshold: {threshold})"
            if host:
                summary += f" on {host}"

            is_anomaly = False
            if threshold is not None:
                with contextlib.suppress(ValueError, TypeError):
                    is_anomaly = float(value) > float(threshold)

            event = TimelineEvent(
                timestamp=timestamp,
                source=EventSource.METRICS,
                event_type=(EventType.METRIC_ANOMALY if is_anomaly else EventType.STATUS_CHANGE),
                summary=summary,
                details=json.dumps(entry),
                raw_data=entry,
                service=service,
            )
            events.append(event)
        except (KeyError, ValueError) as exc:
            logger.warning("Skipping malformed metrics entry: %s (%s)", entry, exc)
    return events


def _infer_event_type_from_text(text: str) -> EventType:
    """Infer event type from chat message text using keyword matching."""
    lower = text.lower()
    patterns: list[tuple[str, EventType]] = [
        (r"\brollback\b", EventType.ROLLBACK),
        (r"\brolled back\b", EventType.ROLLBACK),
        (r"\brevert\b", EventType.ROLLBACK),
        (r"\bdeploy", EventType.DEPLOYMENT),
        (r"\bescalat", EventType.ESCALATION),
        (r"\back(nowledg|ed)\b", EventType.ACKNOWLEDGMENT),
        (r"\bresolved\b", EventType.RESOLUTION),
        (r"\bfix(ed)?\b", EventType.RESOLUTION),
        (r"\bmitigat", EventType.MITIGATION),
        (r"\bworkaround\b", EventType.MITIGATION),
        (r"\binvestigat", EventType.INVESTIGATION),
        (r"\blooking into\b", EventType.INVESTIGATION),
        (r"\bdiagnos", EventType.INVESTIGATION),
        (r"\brestart", EventType.ACTION_TAKEN),
        (r"\balert\b", EventType.ALERT_FIRED),
    ]
    for pattern, event_type in patterns:
        if re.search(pattern, lower):
            return event_type
    return EventType.COMMUNICATION


def load_and_parse_file(filepath: str | Path, source_type: str) -> list[TimelineEvent]:
    """Load a JSON file and parse it according to the specified source type.

    Args:
        filepath: Path to the JSON file.
        source_type: One of 'alert', 'pagerduty', 'slack', 'teams', 'metrics'.

    Returns:
        List of parsed TimelineEvent objects.
    """
    path = Path(filepath)
    if not path.exists():
        msg = f"File not found: {filepath}"
        raise FileNotFoundError(msg)

    with path.open() as fh:
        data = json.load(fh)

    if not isinstance(data, list):
        data = [data]

    parser_map = {
        "alert": parse_alert_timeline,
        "pagerduty": parse_pagerduty_incidents,
        "slack": parse_slack_log,
        "teams": parse_teams_log,
        "metrics": parse_metrics_snapshot,
    }

    parser = parser_map.get(source_type)
    if parser is None:
        msg = f"Unknown source type: {source_type}. Expected one of: {list(parser_map.keys())}"
        raise ValueError(msg)

    return parser(data)


def build_unified_timeline(
    event_lists: list[list[TimelineEvent]],
) -> list[TimelineEvent]:
    """Merge multiple event lists into a single chronologically sorted timeline."""
    all_events: list[TimelineEvent] = []
    for events in event_lists:
        all_events.extend(events)
    all_events.sort(key=lambda e: e.timestamp)
    return all_events
