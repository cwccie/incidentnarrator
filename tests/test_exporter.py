"""Tests for export functionality."""

from __future__ import annotations

import json

from incidentnarrator.exporter import export_postmortem, export_report
from incidentnarrator.models import ExportFormat, TimelineEvent
from incidentnarrator.narrator import generate_postmortem, generate_report


class TestExportReport:
    """Tests for report export in various formats."""

    def test_export_markdown(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        result = export_report(report, ExportFormat.MARKDOWN)
        assert "# Incident Report:" in result
        assert "## Executive Summary" in result
        assert "## Timeline" in result
        assert "## Root Cause Analysis" in result
        assert "## Impact Assessment" in result

    def test_export_json(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        result = export_report(report, ExportFormat.JSON)
        data = json.loads(result)
        assert "title" in data
        assert "severity" in data
        assert "timeline" in data
        assert "executive_summary" in data

    def test_export_html(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        result = export_report(report, ExportFormat.HTML)
        assert "<!DOCTYPE html>" in result
        assert "<title>" in result
        assert "</html>" in result

    def test_export_jira(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        result = export_report(report, ExportFormat.JIRA)
        assert "h1." in result
        assert "*Severity:*" in result
        assert "*Labels:*" in result


class TestExportPostMortem:
    """Tests for post-mortem export."""

    def test_export_postmortem_markdown(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        pm = generate_postmortem(report)
        result = export_postmortem(pm, ExportFormat.MARKDOWN)
        assert "# Post-Mortem:" in result
        assert "## What Happened" in result
        assert "## Root Cause" in result
        assert "## What Went Well" in result
        assert "## Lessons Learned" in result

    def test_export_postmortem_json(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        pm = generate_postmortem(report)
        result = export_postmortem(pm, ExportFormat.JSON)
        data = json.loads(result)
        assert "what_happened" in data
        assert "root_cause" in data

    def test_export_postmortem_html(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        pm = generate_postmortem(report)
        result = export_postmortem(pm, ExportFormat.HTML)
        assert "<!DOCTYPE html>" in result

    def test_export_postmortem_jira(self, sample_timeline: list[TimelineEvent]) -> None:
        report = generate_report(sample_timeline)
        pm = generate_postmortem(report)
        result = export_postmortem(pm, ExportFormat.JIRA)
        assert "h1. Post-Mortem:" in result
