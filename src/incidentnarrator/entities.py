"""Entity extraction from incident timeline events."""

from __future__ import annotations

import logging
import re
from typing import Any

from incidentnarrator.models import (
    Entity,
    EntityType,
    EventType,
    KnowledgeGraph,
    TimelineEvent,
)

logger = logging.getLogger(__name__)

# Patterns for extracting structured entities from text
_HOST_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b([a-zA-Z][\w-]*(?:\.\w+){2,})\b"),  # FQDN
    re.compile(r"\b(ip-\d{1,3}-\d{1,3}-\d{1,3}-\d{1,3})\b"),  # AWS-style
    re.compile(r"\b([a-zA-Z][\w-]*-(?:prod|stag|dev)-\d+)\b"),  # env-numbered
    re.compile(r"\b((?:web|app|db|cache|worker|api|proxy|lb|redis|kafka|zk|es|mongo)-[\w.-]+)\b"),
]

_ERROR_CODE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(ERR[_-]?\d{3,6})\b", re.IGNORECASE),
    re.compile(r"\b(E\d{4,})\b"),
    re.compile(r"\bHTTP[/ ](\d{3})\b"),
    re.compile(r"\b(ORA-\d{5})\b"),
    re.compile(r"\b(SQLSTATE\[\w+\])\b"),
    re.compile(r"\berror[: ]+(\d{3,})\b", re.IGNORECASE),
    re.compile(r"\b(5\d{2})\b"),
]

_SERVICE_KEYWORDS: list[str] = [
    "api",
    "gateway",
    "auth",
    "authentication",
    "database",
    "cache",
    "queue",
    "worker",
    "scheduler",
    "proxy",
    "load-balancer",
    "cdn",
    "storage",
    "notification",
    "payment",
    "billing",
    "search",
    "analytics",
    "monitoring",
    "logging",
    "dns",
    "kafka",
    "redis",
    "postgres",
    "mysql",
    "mongodb",
    "elasticsearch",
    "nginx",
    "envoy",
    "istio",
    "kubernetes",
    "k8s",
]

_ACTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(restart(?:ed|ing)?)\b", re.IGNORECASE),
    re.compile(r"\b(scale[d ]?(?:up|down|out))\b", re.IGNORECASE),
    re.compile(r"\b(failover)\b", re.IGNORECASE),
    re.compile(r"\b(drain(?:ed|ing)?)\b", re.IGNORECASE),
    re.compile(r"\b(rollback)\b", re.IGNORECASE),
    re.compile(r"\b(deploy(?:ed|ing|ment)?)\b", re.IGNORECASE),
    re.compile(r"\b(patch(?:ed|ing)?)\b", re.IGNORECASE),
    re.compile(r"\b(reboot(?:ed|ing)?)\b", re.IGNORECASE),
    re.compile(r"\b(block(?:ed|ing)?)\b", re.IGNORECASE),
    re.compile(r"\b(throttl(?:ed|ing|e))\b", re.IGNORECASE),
    re.compile(r"\b(migrat(?:ed|ing|ion))\b", re.IGNORECASE),
    re.compile(r"\b(flush(?:ed|ing)?)\b", re.IGNORECASE),
]

_REGION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(us-(?:east|west|central)-\d)\b"),
    re.compile(r"\b(eu-(?:west|central|north|south)-\d)\b"),
    re.compile(r"\b(ap-(?:southeast|northeast|south|east)-\d)\b"),
    re.compile(r"\b(sa-east-\d)\b"),
    re.compile(r"\b(ca-central-\d)\b"),
    re.compile(r"\b(af-south-\d)\b"),
    re.compile(r"\b(me-south-\d)\b"),
    re.compile(r"\b((?:US|EU|APAC|LATAM|MEA)[-_ ]?(?:East|West|Central|North|South)?)\b"),
]


def extract_entities(events: list[TimelineEvent]) -> KnowledgeGraph:
    """Extract entities from timeline events and build a knowledge graph.

    Performs pattern-based entity extraction for hosts, error codes,
    services, people, actions, and regions. Builds relationships between
    entities based on co-occurrence in events.
    """
    graph = KnowledgeGraph()

    for event in events:
        text = f"{event.summary} {event.details}"
        timestamp = event.timestamp

        _extract_services(event, text, timestamp, graph)
        _extract_hosts(text, timestamp, graph)
        _extract_error_codes(text, timestamp, graph)
        _extract_people(event, timestamp, graph)
        _extract_actions(text, timestamp, graph)
        _extract_regions(text, timestamp, graph)

        _build_event_relationships(event, graph)

    return graph


def _extract_services(
    event: TimelineEvent,
    text: str,
    timestamp: Any,
    graph: KnowledgeGraph,
) -> None:
    """Extract service entities from event data."""
    if event.service:
        graph.add_entity(
            Entity(
                entity_type=EntityType.SERVICE,
                name=event.service,
                first_seen=timestamp,
                last_seen=timestamp,
                context=[event.summary[:100]],
            )
        )

    lower_text = text.lower()
    for keyword in _SERVICE_KEYWORDS:
        pattern = re.compile(rf"\b([\w-]*{re.escape(keyword)}[\w-]*)\b", re.IGNORECASE)
        for match in pattern.finditer(text):
            service_name = match.group(1)
            if len(service_name) > 2 and service_name.lower() != keyword:
                graph.add_entity(
                    Entity(
                        entity_type=EntityType.SERVICE,
                        name=service_name,
                        first_seen=timestamp,
                        last_seen=timestamp,
                        context=[event.summary[:100]],
                    )
                )

    service_pattern = re.compile(r"\bservice[: ]+['\"]?([\w.-]+)['\"]?\b", re.IGNORECASE)
    for match in service_pattern.finditer(lower_text):
        graph.add_entity(
            Entity(
                entity_type=EntityType.SERVICE,
                name=match.group(1),
                first_seen=timestamp,
                last_seen=timestamp,
                context=[event.summary[:100]],
            )
        )


def _extract_hosts(text: str, timestamp: Any, graph: KnowledgeGraph) -> None:
    """Extract host entities from text."""
    for pattern in _HOST_PATTERNS:
        for match in pattern.finditer(text):
            hostname = match.group(1)
            if len(hostname) > 4:
                graph.add_entity(
                    Entity(
                        entity_type=EntityType.HOST,
                        name=hostname,
                        first_seen=timestamp,
                        last_seen=timestamp,
                        context=[text[:100]],
                    )
                )


def _extract_error_codes(text: str, timestamp: Any, graph: KnowledgeGraph) -> None:
    """Extract error code entities from text."""
    for pattern in _ERROR_CODE_PATTERNS:
        for match in pattern.finditer(text):
            code = match.group(1)
            graph.add_entity(
                Entity(
                    entity_type=EntityType.ERROR_CODE,
                    name=code,
                    first_seen=timestamp,
                    last_seen=timestamp,
                    context=[text[:100]],
                )
            )


def _extract_people(event: TimelineEvent, timestamp: Any, graph: KnowledgeGraph) -> None:
    """Extract person entities from event data."""
    if event.actor:
        graph.add_entity(
            Entity(
                entity_type=EntityType.PERSON,
                name=event.actor,
                first_seen=timestamp,
                last_seen=timestamp,
                context=[event.summary[:100]],
            )
        )


def _extract_actions(text: str, timestamp: Any, graph: KnowledgeGraph) -> None:
    """Extract action entities from text."""
    for pattern in _ACTION_PATTERNS:
        for match in pattern.finditer(text):
            action = match.group(1).lower()
            graph.add_entity(
                Entity(
                    entity_type=EntityType.ACTION,
                    name=action,
                    first_seen=timestamp,
                    last_seen=timestamp,
                    context=[text[:100]],
                )
            )


def _extract_regions(text: str, timestamp: Any, graph: KnowledgeGraph) -> None:
    """Extract region entities from text."""
    for pattern in _REGION_PATTERNS:
        for match in pattern.finditer(text):
            region = match.group(1)
            graph.add_entity(
                Entity(
                    entity_type=EntityType.REGION,
                    name=region,
                    first_seen=timestamp,
                    last_seen=timestamp,
                    context=[text[:100]],
                )
            )


def _build_event_relationships(event: TimelineEvent, graph: KnowledgeGraph) -> None:
    """Build relationships between entities found in the same event."""
    if event.actor and event.service:
        graph.add_relationship(event.actor, "responded_to", event.service)

    if event.actor and event.event_type in (
        EventType.ACTION_TAKEN,
        EventType.ROLLBACK,
        EventType.DEPLOYMENT,
        EventType.MITIGATION,
        EventType.RESOLUTION,
    ):
        graph.add_relationship(event.actor, "performed", event.event_type.value)

    if event.service and event.event_type == EventType.ALERT_FIRED:
        graph.add_relationship(event.service, "generated", "alert")
