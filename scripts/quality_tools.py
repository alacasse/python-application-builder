from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path
from typing import cast


class QualityFailure(Exception):
    pass


def table(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise QualityFailure(f"{label} is missing or divergent")
    untyped = cast(dict[object, object], value)
    if not all(isinstance(key, str) for key in untyped):
        raise QualityFailure(f"{label} is missing or divergent")
    return {cast(str, key): item for key, item in untyped.items()}


def require_value(actual: object, expected: object, label: str) -> None:
    if actual != expected:
        raise QualityFailure(f"{label} is missing or divergent")


def require_keys(actual: dict[str, object], expected: set[str], label: str) -> None:
    if actual.keys() != expected:
        raise QualityFailure(f"{label} contains missing or divergent keys")


def verify_ruff(tools: dict[str, object]) -> None:
    ruff = table(tools.get("ruff"), "Ruff configuration")
    require_keys(ruff, {"line-length", "lint", "preview", "target-version"}, "Ruff configuration")
    require_value(ruff.get("target-version"), "py314", "Ruff Python target")
    require_value(ruff.get("line-length"), 100, "Ruff line length")
    require_value(ruff.get("preview"), False, "Ruff preview policy")
    lint = table(ruff.get("lint"), "Ruff lint configuration")
    require_keys(lint, {"mccabe", "pylint", "select"}, "Ruff lint configuration")
    require_value(
        lint.get("select"),
        ["E", "F", "I", "UP", "B", "SIM", "RUF", "C901", "PLR0912", "PLR0915"],
        "Ruff selection",
    )
    mccabe = table(lint.get("mccabe"), "Ruff mccabe configuration")
    require_keys(mccabe, {"max-complexity"}, "Ruff mccabe configuration")
    require_value(mccabe.get("max-complexity"), 8, "Ruff complexity limit")
    pylint = table(lint.get("pylint"), "Ruff pylint configuration")
    require_keys(pylint, {"max-branches", "max-statements"}, "Ruff pylint configuration")
    require_value(pylint.get("max-branches"), 10, "Ruff branch limit")
    require_value(pylint.get("max-statements"), 30, "Ruff statement limit")


def verify_typing(tools: dict[str, object]) -> None:
    typing = table(tools.get("basedpyright"), "basedpyright configuration")
    require_keys(
        typing,
        {"include", "pythonVersion", "typeCheckingMode", "venv", "venvPath"},
        "basedpyright configuration",
    )
    require_value(typing.get("typeCheckingMode"), "strict", "basedpyright mode")
    require_value(typing.get("pythonVersion"), "3.14", "basedpyright Python target")
    require_value(typing.get("venvPath"), ".", "basedpyright environment root")
    require_value(typing.get("venv"), ".venv", "basedpyright environment")
    require_value(
        typing.get("include"),
        ["scripts", "skills/project-guide-resolver/scripts", "tests"],
        "basedpyright include scope",
    )


def verify_pytest(tools: dict[str, object]) -> None:
    pytest = table(tools.get("pytest"), "pytest configuration")
    require_keys(pytest, {"ini_options"}, "pytest configuration")
    options = table(pytest.get("ini_options"), "pytest options")
    require_keys(
        options,
        {"addopts", "filterwarnings", "markers", "testpaths", "xfail_strict"},
        "pytest options",
    )
    require_value(
        options.get("addopts"),
        ["--strict-config", "--strict-markers", "-ra"],
        "pytest strict options",
    )
    require_value(options.get("filterwarnings"), ["error"], "pytest warning policy")
    require_value(options.get("xfail_strict"), True, "pytest expected-failure policy")
    require_value(options.get("testpaths"), ["tests"], "pytest test scope")
    require_value(
        options.get("markers"),
        ["behavioral: end-to-end resolver acceptance scenarios"],
        "pytest marker authority",
    )


def verify_coverage(tools: dict[str, object]) -> None:
    coverage = table(tools.get("coverage"), "coverage configuration")
    require_keys(coverage, {"report", "run"}, "coverage configuration")
    run = table(coverage.get("run"), "coverage run configuration")
    require_keys(
        run,
        {"branch", "parallel", "patch", "relative_files", "source"},
        "coverage run configuration",
    )
    require_value(run.get("branch"), True, "branch coverage")
    require_value(run.get("parallel"), True, "coverage subprocess collection")
    require_value(run.get("patch"), ["subprocess"], "coverage subprocess patch")
    require_value(run.get("relative_files"), True, "coverage relative-file policy")
    require_value(
        run.get("source"),
        ["scripts", "skills/project-guide-resolver/scripts"],
        "coverage source scope",
    )
    report = table(coverage.get("report"), "coverage report configuration")
    require_keys(report, {"show_missing"}, "coverage report configuration")
    require_value(report.get("show_missing"), True, "coverage report policy")


def verify_uv(tools: dict[str, object]) -> None:
    uv = table(tools.get("uv"), "uv configuration")
    require_keys(uv, {"package", "required-version"}, "uv configuration")
    require_value(uv.get("package"), False, "uv package policy")
    require_value(uv.get("required-version"), ">=0.11.6,<0.12", "uv version authority")


def verify_configuration(path: Path) -> None:
    try:
        configuration = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise QualityFailure(f"configuration cannot be read: {error}") from error
    project = table(configuration.get("project"), "project configuration")
    require_value(project.get("requires-python"), ">=3.14,<3.15", "Python authority")
    tools = table(configuration.get("tool"), "tool configuration")
    verify_ruff(tools)
    verify_typing(tools)
    verify_pytest(tools)
    verify_coverage(tools)
    verify_uv(tools)


def verify_exception_register(path: Path) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise QualityFailure(f"engineering exception register cannot be read: {error}") from error
    marker = "## Active exceptions"
    if marker not in text:
        raise QualityFailure("engineering exception register is missing or divergent")
    active_section = text.split(marker, 1)[1].split("\n## ", 1)[0].strip()
    if active_section != "None.":
        raise QualityFailure("engineering exception register contains active exceptions")


def count(totals: dict[str, object], key: str) -> int:
    value = totals.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise QualityFailure(f"coverage total {key} is missing or invalid")
    return value


def percentage(covered: int, total: int) -> float:
    return 100.0 if total == 0 else 100.0 * covered / total


def check_coverage(path: Path) -> None:
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise QualityFailure(f"coverage report cannot be read: {error}") from error
    totals = table(table(report, "coverage report").get("totals"), "coverage totals")
    statement = percentage(count(totals, "covered_lines"), count(totals, "num_statements"))
    branch = percentage(count(totals, "covered_branches"), count(totals, "num_branches"))
    failures: list[str] = []
    if statement < 90.0:
        failures.append(f"statement coverage {statement:.2f}% is below 90.00%")
    if branch < 90.0:
        failures.append(f"branch coverage {branch:.2f}% is below 90.00%")
    if failures:
        raise QualityFailure("; ".join(failures))
    print(f"statement coverage: {statement:.2f}%")
    print(f"branch coverage: {branch:.2f}%")


def run(arguments: list[str]) -> None:
    if len(arguments) != 2:
        raise QualityFailure(
            "usage: quality_tools.py {verify-config|verify-exceptions|check-coverage} <path>"
        )
    command, path_value = arguments
    path = Path(path_value)
    if command == "verify-config":
        verify_configuration(path)
    elif command == "verify-exceptions":
        verify_exception_register(path)
    elif command == "check-coverage":
        check_coverage(path)
    else:
        raise QualityFailure(f"unknown quality tool command: {command}")


def main() -> int:
    try:
        run(sys.argv[1:])
    except QualityFailure as error:
        print(f"quality: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
