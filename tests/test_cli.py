"""Tests for the CLI interface."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from incidentnarrator.cli import cli


class TestCLI:
    """Tests for CLI commands."""

    def test_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "IncidentNarrator" in result.output

    def test_ingest_command(self, alert_json_file: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["ingest", "-f", str(alert_json_file), "-s", "alert"])
        assert result.exit_code == 0
        assert "event_count" in result.output

    def test_ingest_mismatched_args(self, alert_json_file: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "ingest",
                "-f",
                str(alert_json_file),
                "-s",
                "alert",
                "-s",
                "slack",
            ],
        )
        assert result.exit_code != 0

    def test_generate_command(self, alert_json_file: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "generate",
                "-f",
                str(alert_json_file),
                "-s",
                "alert",
                "-F",
                "markdown",
            ],
        )
        assert result.exit_code == 0
        assert "# Incident Report:" in result.output

    def test_generate_json_format(self, alert_json_file: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "generate",
                "-f",
                str(alert_json_file),
                "-s",
                "alert",
                "-F",
                "json",
            ],
        )
        assert result.exit_code == 0
        assert '"title"' in result.output

    def test_postmortem_command(self, alert_json_file: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "postmortem",
                "-f",
                str(alert_json_file),
                "-s",
                "alert",
                "-F",
                "markdown",
            ],
        )
        assert result.exit_code == 0
        assert "# Post-Mortem:" in result.output

    def test_export_command(self, alert_json_file: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "export",
                "-f",
                str(alert_json_file),
                "-s",
                "alert",
                "-F",
                "html",
                "-T",
                "report",
            ],
        )
        assert result.exit_code == 0
        assert "<!DOCTYPE html>" in result.output

    def test_export_postmortem_type(self, alert_json_file: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "export",
                "-f",
                str(alert_json_file),
                "-s",
                "alert",
                "-F",
                "json",
                "-T",
                "postmortem",
            ],
        )
        assert result.exit_code == 0
        assert '"what_happened"' in result.output

    def test_generate_with_output_file(self, alert_json_file: Path, tmp_path: Path) -> None:
        output_file = tmp_path / "output.md"
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "generate",
                "-f",
                str(alert_json_file),
                "-s",
                "alert",
                "-F",
                "markdown",
                "-o",
                str(output_file),
            ],
        )
        assert result.exit_code == 0
        assert output_file.exists()
        content = output_file.read_text()
        assert "# Incident Report:" in content

    def test_ingest_multiple_sources(self, alert_json_file: Path, slack_json_file: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "ingest",
                "-f",
                str(alert_json_file),
                "-s",
                "alert",
                "-f",
                str(slack_json_file),
                "-s",
                "slack",
            ],
        )
        assert result.exit_code == 0
        assert "event_count" in result.output
