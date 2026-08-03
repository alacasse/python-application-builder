from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parents[1]
QUALITY_TOOLS = PROJECT_ROOT / "scripts" / "quality_tools.py"


def invoke_quality_tool(command: str, path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(QUALITY_TOOLS), command, str(path)],
        capture_output=True,
        check=False,
        cwd=PROJECT_ROOT,
        text=True,
    )


def test_quality_tools_accept_the_authoritative_configuration_and_register() -> None:
    configuration = invoke_quality_tool("verify-config", PROJECT_ROOT / "pyproject.toml")
    exceptions = invoke_quality_tool(
        "verify-exceptions", PROJECT_ROOT / "docs" / "engineering-exceptions.md"
    )

    assert configuration.returncode == 0, configuration.stderr
    assert exceptions.returncode == 0, exceptions.stderr


@pytest.mark.parametrize(
    ("original", "replacement", "expected"),
    [
        ("preview = false", "preview = true", "Ruff preview policy"),
        ("[tool.ruff]\n", '[tool.ruff]\nexclude = ["skills"]\n', "Ruff configuration"),
        ("show_missing = true", 'show_missing = true\nomit = ["scripts"]', "coverage report"),
    ],
)
def test_quality_tools_reject_weakened_or_scope_reducing_configuration(
    tmp_path: Path,
    original: str,
    replacement: str,
    expected: str,
) -> None:
    source = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    changed = tmp_path / "pyproject.toml"
    changed.write_text(source.replace(original, replacement), encoding="utf-8")

    result = invoke_quality_tool("verify-config", changed)

    assert result.returncode == 1
    assert expected in result.stderr


def test_quality_tools_reject_an_active_exception_after_none(tmp_path: Path) -> None:
    source = (PROJECT_ROOT / "docs" / "engineering-exceptions.md").read_text(encoding="utf-8")
    changed = tmp_path / "engineering-exceptions.md"
    changed.write_text(
        source.replace("None.", "None.\n\n### EX-1\n- **Status:** active", 1),
        encoding="utf-8",
    )

    result = invoke_quality_tool("verify-exceptions", changed)

    assert result.returncode == 1
    assert "contains active exceptions" in result.stderr


@pytest.mark.parametrize(
    ("fixture", "expected"),
    [
        ("low-statement-coverage.json", "statement coverage 80.00% is below 90.00%"),
        ("low-branch-coverage.json", "branch coverage 80.00% is below 90.00%"),
    ],
)
def test_quality_tools_enforce_independent_coverage_floors(
    fixture: str,
    expected: str,
) -> None:
    result = invoke_quality_tool("check-coverage", PROJECT_ROOT / "tests/quality-proof" / fixture)

    assert result.returncode == 1
    assert expected in result.stderr


def test_quality_tools_accept_zero_total_coverage(tmp_path: Path) -> None:
    report = tmp_path / "coverage.json"
    report.write_text(
        json.dumps(
            {
                "totals": {
                    "covered_branches": 0,
                    "covered_lines": 0,
                    "num_branches": 0,
                    "num_statements": 0,
                }
            }
        ),
        encoding="utf-8",
    )

    result = invoke_quality_tool("check-coverage", report)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "statement coverage: 100.00%",
        "branch coverage: 100.00%",
    ]


@pytest.mark.parametrize(
    ("command", "content", "expected"),
    [
        ("verify-config", None, "configuration cannot be read"),
        ("verify-exceptions", None, "engineering exception register cannot be read"),
        ("verify-exceptions", "# No register\n", "register is missing or divergent"),
        ("check-coverage", "not JSON\n", "coverage report cannot be read"),
        (
            "check-coverage",
            json.dumps(
                {
                    "totals": {
                        "covered_branches": 0,
                        "covered_lines": True,
                        "num_branches": 0,
                        "num_statements": 0,
                    }
                }
            ),
            "coverage total covered_lines is missing or invalid",
        ),
    ],
)
def test_quality_tools_report_malformed_or_unreadable_inputs(
    tmp_path: Path,
    command: str,
    content: str | None,
    expected: str,
) -> None:
    path = tmp_path / "input"
    if content is not None:
        path.write_text(content, encoding="utf-8")

    result = invoke_quality_tool(command, path)

    assert result.returncode == 1
    assert expected in result.stderr


def test_quality_tools_reject_an_unknown_command(tmp_path: Path) -> None:
    result = invoke_quality_tool("unknown", tmp_path / "unused")

    assert result.returncode == 1
    assert "unknown quality tool command: unknown" in result.stderr


def test_quality_tools_require_a_command_and_path() -> None:
    result = subprocess.run(
        [sys.executable, str(QUALITY_TOOLS)],
        capture_output=True,
        check=False,
        cwd=PROJECT_ROOT,
        text=True,
    )

    assert result.returncode == 1
    assert "usage: quality_tools.py" in result.stderr
