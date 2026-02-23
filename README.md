# IncidentNarrator

AI incident report generator from alert timelines and chat logs.

Transform raw incident data -- alerts, PagerDuty events, Slack/Teams chat logs,
and metrics snapshots -- into structured incident reports and blameless post-mortems.

## Architecture

```
                         +------------------+
                         |   CLI Interface  |
                         |  (Click-based)   |
                         +--------+---------+
                                  |
              +-------------------+-------------------+
              |                   |                   |
     +--------v--------+ +-------v--------+ +--------v--------+
     |     Ingest       | |    Generate    | |    Export        |
     |   (parsers.py)   | |  (narrator.py) | |  (exporter.py)  |
     +--------+---------+ +-------+--------+ +--------+--------+
              |                   |                   |
              v                   v                   v
     +------------------+ +------+--------+  +--------+--------+
     | Unified Timeline | | Entity        |  | Markdown        |
     | Builder          | | Extraction    |  | JSON            |
     |                  | | (entities.py) |  | HTML             |
     +--------+---------+ +------+--------+  | Jira             |
              |                  |           +-----------------+
              v                  v
     +--------+------------------+--------+
     |        Incident Report              |
     |  +-------------------------------+  |
     |  | Executive Summary             |  |
     |  | Timeline (chronological)      |  |
     |  | Knowledge Graph (entities)    |  |
     |  | Severity Classification       |  |
     |  |   (classifier.py)             |  |
     |  | Root Cause Analysis           |  |
     |  | Impact Assessment             |  |
     |  | Remediation Steps             |  |
     |  | Follow-up Actions             |  |
     |  +-------------------------------+  |
     +-------------------------------------+
              |
              v
     +--------+---------+
     |   Post-Mortem     |
     | +---------------+ |
     | | What Happened | |
     | | Root Cause    | |
     | | What Went Well| |
     | | What Went Bad | |
     | | Action Items  | |
     | | Lessons       | |
     | +---------------+ |
     +-------------------+

     Docker Compose Services:
     +------------------+  +------------------+  +------------------+
     | narrator-engine  |  | timeline-store   |  |       api        |
     | (CLI tool)       |  | (JSON store)     |  | (HTTP endpoint)  |
     | Port: -          |  | Port: 8081       |  | Port: 8080       |
     +------------------+  +------------------+  +------------------+
```

## Features

- **Timeline Ingestion** -- Parse JSON alert timelines, PagerDuty incidents,
  Slack/Teams chat logs, and metrics snapshots into a unified chronological
  timeline.

- **Entity Extraction** -- Automatically extract services, hosts, error codes,
  people, actions, regions, and teams from timeline events. Build an incident
  knowledge graph with entity relationships.

- **Narrative Generation** -- Template-based incident report generation with
  executive summary, timeline, root cause analysis, impact assessment,
  remediation steps, and follow-up actions. Uses mock LLM for natural
  language sections.

- **Severity Classification** -- Auto-classify incident severity (SEV1-SEV4)
  based on duration, blast radius, escalation count, customer impact, and
  event patterns.

- **Post-Mortem Generation** -- Generate blameless post-mortems from incident
  data: what happened, root cause, contributing factors, what went well/poorly,
  where we got lucky, action items, and lessons learned.

- **Multi-Format Export** -- Export to Markdown, JSON, HTML, and Jira ticket
  stub formats.

## Installation

```bash
pip install -e .
```

## Quick Start

### Ingest alert data

```bash
incidentnarrator ingest \
    -f alerts.json -s alert \
    -f slack_log.json -s slack \
    -o timeline.json
```

### Generate incident report

```bash
incidentnarrator generate \
    -f alerts.json -s alert \
    -f metrics.json -s metrics \
    -F markdown -o report.md
```

### Generate post-mortem

```bash
incidentnarrator postmortem \
    -f alerts.json -s alert \
    -F markdown -o postmortem.md
```

### Export in different formats

```bash
# HTML report
incidentnarrator export -f alerts.json -s alert -F html -T report -o report.html

# Jira ticket stub
incidentnarrator export -f alerts.json -s alert -F jira -T report

# JSON post-mortem
incidentnarrator export -f alerts.json -s alert -F json -T postmortem
```

## Input Formats

### Alert Timeline (JSON)

```json
[
    {
        "timestamp": "2026-01-15T14:30:00Z",
        "type": "alert_fired",
        "summary": "High CPU on api-gateway-prod-1",
        "service": "api-gateway",
        "severity": "critical",
        "details": "CPU utilization at 98% for 5 minutes"
    }
]
```

### PagerDuty Incidents

```json
[
    {
        "incident": {
            "created_at": "2026-01-15T14:30:00Z",
            "status": "triggered",
            "title": "High error rate on payment service",
            "service": {"summary": "payment-service"},
            "urgency": "high"
        }
    }
]
```

### Slack/Teams Chat Logs

```json
[
    {
        "ts": "1737034200.000",
        "user": "alice",
        "text": "Seeing elevated 500 errors on the API gateway"
    }
]
```

### Metrics Snapshots

```json
[
    {
        "timestamp": "2026-01-15T14:30:00Z",
        "metric": "cpu_utilization",
        "value": 98.5,
        "threshold": 90,
        "service": "api-gateway",
        "host": "api-prod-1"
    }
]
```

## Docker

### Build and run

```bash
docker compose up -d
```

### API endpoints

```bash
# Health check
curl http://localhost:8080/health

# Generate report
curl -X POST http://localhost:8080/api/v1/generate \
    -H "Content-Type: application/json" \
    -d '{"events": [...], "format": "json"}'

# Generate post-mortem
curl -X POST http://localhost:8080/api/v1/postmortem \
    -H "Content-Type: application/json" \
    -d '{"events": [...], "format": "markdown"}'
```

## Severity Classification

| Level | Score Range | Label    | Description                              |
|-------|------------|----------|------------------------------------------|
| SEV1  | 71+        | Critical | Major outage, wide blast radius          |
| SEV2  | 46-70      | High     | Significant impact, customer-facing      |
| SEV3  | 21-45      | Moderate | Limited impact, contained blast radius   |
| SEV4  | 0-20       | Low      | Minor issue, no customer impact          |

Scoring factors: duration, blast radius (services/hosts/regions),
escalation count, customer impact, data loss, SLA breach, event patterns.

## Development

```bash
# Install in development mode
pip install -e .
pip install pytest ruff

# Run tests
pytest -v

# Lint
ruff check src/ tests/

# Format
ruff format src/ tests/
```

## License

MIT License (c) 2026 Corey Wade
