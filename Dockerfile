FROM python:3.11-slim AS base

LABEL maintainer="Corey Wade"
LABEL description="IncidentNarrator - AI incident report generator"

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src/ src/

RUN pip install --no-cache-dir -e .

ENTRYPOINT ["incidentnarrator"]
CMD ["--help"]


FROM base AS narrator-engine

EXPOSE 8080

CMD ["--help"]


FROM python:3.11-slim AS api

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src/ src/

RUN pip install --no-cache-dir -e .

COPY <<'APISCRIPT' /app/api_server.py
"""Minimal HTTP API wrapper for IncidentNarrator."""

import json
import sys
import tempfile
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

from incidentnarrator.models import ExportFormat
from incidentnarrator.narrator import generate_report, generate_postmortem
from incidentnarrator.parsers import parse_alert_timeline, build_unified_timeline
from incidentnarrator.exporter import export_report, export_postmortem


class NarratorHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the narrator API."""

    def do_POST(self):
        """Handle POST requests."""
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self._respond(400, {"error": "Invalid JSON"})
            return

        if self.path == "/api/v1/generate":
            self._handle_generate(data)
        elif self.path == "/api/v1/postmortem":
            self._handle_postmortem(data)
        else:
            self._respond(404, {"error": "Not found"})

    def do_GET(self):
        """Handle GET requests."""
        if self.path == "/health":
            self._respond(200, {"status": "healthy", "version": "0.1.0"})
        else:
            self._respond(404, {"error": "Not found"})

    def _handle_generate(self, data):
        events_data = data.get("events", [])
        fmt = data.get("format", "json")
        events = parse_alert_timeline(events_data)
        timeline = build_unified_timeline([events])
        report = generate_report(timeline)
        export_fmt = ExportFormat(fmt)
        result = export_report(report, export_fmt)
        if fmt == "json":
            self._respond(200, json.loads(result))
        else:
            self._respond_text(200, result)

    def _handle_postmortem(self, data):
        events_data = data.get("events", [])
        fmt = data.get("format", "json")
        events = parse_alert_timeline(events_data)
        timeline = build_unified_timeline([events])
        report = generate_report(timeline)
        pm = generate_postmortem(report)
        export_fmt = ExportFormat(fmt)
        result = export_postmortem(pm, export_fmt)
        if fmt == "json":
            self._respond(200, json.loads(result))
        else:
            self._respond_text(200, result)

    def _respond(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _respond_text(self, status, text):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, format, *args):
        sys.stderr.write("[api] %s - %s\n" % (self.client_address[0], format % args))


if __name__ == "__main__":
    port = 8080
    server = HTTPServer(("0.0.0.0", port), NarratorHandler)
    sys.stderr.write(f"IncidentNarrator API listening on port {port}\n")
    server.serve_forever()
APISCRIPT

EXPOSE 8080

CMD ["python", "/app/api_server.py"]
