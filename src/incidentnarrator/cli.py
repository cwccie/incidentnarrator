"""Command-line interface for IncidentNarrator."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import click

from incidentnarrator.exporter import export_postmortem, export_report
from incidentnarrator.models import ExportFormat
from incidentnarrator.narrator import generate_postmortem, generate_report
from incidentnarrator.parsers import build_unified_timeline, load_and_parse_file

logger = logging.getLogger(__name__)

VALID_SOURCES = ["alert", "pagerduty", "slack", "teams", "metrics"]
VALID_FORMATS = ["markdown", "json", "html", "jira"]


def _configure_logging(verbose: bool) -> None:
    """Configure logging based on verbosity flag."""
    level = logging.DEBUG if verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stderr,
    )


@click.group()
@click.version_option(package_name="incidentnarrator")
def cli() -> None:
    """IncidentNarrator - AI incident report generator.

    Generate structured incident reports and blameless post-mortems
    from alert timelines, chat logs, and metrics snapshots.
    """


@cli.command()
@click.option(
    "--file",
    "-f",
    "files",
    multiple=True,
    required=True,
    type=click.Path(exists=True),
    help="Path to a JSON data file to ingest.",
)
@click.option(
    "--source",
    "-s",
    "sources",
    multiple=True,
    required=True,
    type=click.Choice(VALID_SOURCES),
    help="Source type for corresponding file (must match --file count).",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default=None,
    help="Output path for the unified timeline JSON.",
)
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging.")
def ingest(
    files: tuple[str, ...],
    sources: tuple[str, ...],
    output: str | None,
    verbose: bool,
) -> None:
    """Ingest alert timelines, chat logs, and metrics into a unified timeline.

    Each --file must have a corresponding --source in the same order.

    Example:
        incidentnarrator ingest -f alerts.json -s alert -f slack.json -s slack
    """
    _configure_logging(verbose)

    if len(files) != len(sources):
        raise click.UsageError(
            f"Number of --file ({len(files)}) and --source ({len(sources)}) options must match."
        )

    event_lists = []
    for filepath, source_type in zip(files, sources, strict=True):
        click.echo(f"Ingesting {source_type} data from {filepath}...", err=True)
        events = load_and_parse_file(filepath, source_type)
        click.echo(f"  Parsed {len(events)} events.", err=True)
        event_lists.append(events)

    unified = build_unified_timeline(event_lists)
    click.echo(f"Unified timeline: {len(unified)} events total.", err=True)

    result = {
        "event_count": len(unified),
        "events": [e.to_dict() for e in unified],
    }

    output_str = json.dumps(result, indent=2, default=str)

    if output:
        Path(output).write_text(output_str)
        click.echo(f"Timeline written to {output}", err=True)
    else:
        click.echo(output_str)


@cli.command()
@click.option(
    "--file",
    "-f",
    "files",
    multiple=True,
    required=True,
    type=click.Path(exists=True),
    help="Path to a JSON data file.",
)
@click.option(
    "--source",
    "-s",
    "sources",
    multiple=True,
    required=True,
    type=click.Choice(VALID_SOURCES),
    help="Source type for corresponding file.",
)
@click.option(
    "--timeline",
    "-t",
    type=click.Path(exists=True),
    default=None,
    help="Path to a pre-ingested unified timeline JSON.",
)
@click.option(
    "--incident-id",
    default="",
    help="Override incident ID.",
)
@click.option(
    "--title",
    default="",
    help="Override incident title.",
)
@click.option(
    "--format",
    "-F",
    "fmt",
    type=click.Choice(VALID_FORMATS),
    default="markdown",
    help="Output format.",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default=None,
    help="Output file path.",
)
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging.")
def generate(
    files: tuple[str, ...],
    sources: tuple[str, ...],
    timeline: str | None,
    incident_id: str,
    title: str,
    fmt: str,
    output: str | None,
    verbose: bool,
) -> None:
    """Generate an incident report from ingested data.

    Provide data files with --file/--source, or a pre-built timeline
    with --timeline.

    Example:
        incidentnarrator generate -f alerts.json -s alert -F markdown
    """
    _configure_logging(verbose)

    if timeline:
        data = json.loads(Path(timeline).read_text())
        from incidentnarrator.parsers import parse_alert_timeline

        events = parse_alert_timeline(data.get("events", data))
    else:
        if len(files) != len(sources):
            raise click.UsageError(
                f"Number of --file ({len(files)}) and --source ({len(sources)}) options must match."
            )
        event_lists = []
        for filepath, source_type in zip(files, sources, strict=True):
            events_batch = load_and_parse_file(filepath, source_type)
            event_lists.append(events_batch)
        events = build_unified_timeline(event_lists)

    click.echo(f"Generating report from {len(events)} events...", err=True)

    report = generate_report(events, incident_id=incident_id, title=title)

    export_fmt = ExportFormat(fmt)
    result = export_report(report, export_fmt)

    if output:
        Path(output).write_text(result)
        click.echo(f"Report written to {output}", err=True)
    else:
        click.echo(result)


@cli.command()
@click.option(
    "--file",
    "-f",
    "files",
    multiple=True,
    required=True,
    type=click.Path(exists=True),
    help="Path to a JSON data file.",
)
@click.option(
    "--source",
    "-s",
    "sources",
    multiple=True,
    required=True,
    type=click.Choice(VALID_SOURCES),
    help="Source type for corresponding file.",
)
@click.option(
    "--incident-id",
    default="",
    help="Override incident ID.",
)
@click.option(
    "--title",
    default="",
    help="Override incident title.",
)
@click.option(
    "--format",
    "-F",
    "fmt",
    type=click.Choice(VALID_FORMATS),
    default="markdown",
    help="Output format.",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default=None,
    help="Output file path.",
)
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging.")
def postmortem(
    files: tuple[str, ...],
    sources: tuple[str, ...],
    incident_id: str,
    title: str,
    fmt: str,
    output: str | None,
    verbose: bool,
) -> None:
    """Generate a blameless post-mortem from incident data.

    Example:
        incidentnarrator postmortem -f alerts.json -s alert -F markdown
    """
    _configure_logging(verbose)

    if len(files) != len(sources):
        raise click.UsageError(
            f"Number of --file ({len(files)}) and --source ({len(sources)}) options must match."
        )

    event_lists = []
    for filepath, source_type in zip(files, sources, strict=True):
        events_batch = load_and_parse_file(filepath, source_type)
        event_lists.append(events_batch)
    events = build_unified_timeline(event_lists)

    click.echo(f"Generating post-mortem from {len(events)} events...", err=True)

    report = generate_report(events, incident_id=incident_id, title=title)
    pm = generate_postmortem(report)

    export_fmt = ExportFormat(fmt)
    result = export_postmortem(pm, export_fmt)

    if output:
        Path(output).write_text(result)
        click.echo(f"Post-mortem written to {output}", err=True)
    else:
        click.echo(result)


@cli.command("export")
@click.option(
    "--file",
    "-f",
    "files",
    multiple=True,
    required=True,
    type=click.Path(exists=True),
    help="Path to a JSON data file.",
)
@click.option(
    "--source",
    "-s",
    "sources",
    multiple=True,
    required=True,
    type=click.Choice(VALID_SOURCES),
    help="Source type for corresponding file.",
)
@click.option(
    "--format",
    "-F",
    "fmt",
    type=click.Choice(VALID_FORMATS),
    default="markdown",
    help="Output format.",
)
@click.option(
    "--type",
    "-T",
    "report_type",
    type=click.Choice(["report", "postmortem"]),
    default="report",
    help="Type of document to export.",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default=None,
    help="Output file path.",
)
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging.")
def export_cmd(
    files: tuple[str, ...],
    sources: tuple[str, ...],
    fmt: str,
    report_type: str,
    output: str | None,
    verbose: bool,
) -> None:
    """Export incident data in various formats.

    Supports Markdown, JSON, HTML, and Jira ticket stub formats.

    Example:
        incidentnarrator export -f alerts.json -s alert -F html -T report -o report.html
    """
    _configure_logging(verbose)

    if len(files) != len(sources):
        raise click.UsageError(
            f"Number of --file ({len(files)}) and --source ({len(sources)}) options must match."
        )

    event_lists = []
    for filepath, source_type in zip(files, sources, strict=True):
        events_batch = load_and_parse_file(filepath, source_type)
        event_lists.append(events_batch)
    events = build_unified_timeline(event_lists)

    report = generate_report(events)
    export_fmt = ExportFormat(fmt)

    if report_type == "postmortem":
        pm = generate_postmortem(report)
        result = export_postmortem(pm, export_fmt)
    else:
        result = export_report(report, export_fmt)

    if output:
        Path(output).write_text(result)
        click.echo(f"Exported {report_type} to {output}", err=True)
    else:
        click.echo(result)
