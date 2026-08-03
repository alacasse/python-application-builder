from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest

HELPER = (
    Path(__file__).parents[1] / "skills" / "project-guide-resolver" / "scripts" / "project_guide.py"
)


def invoke_helper(command: str, request_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HELPER), command, "--request", str(request_path)],
        check=False,
        capture_output=True,
        cwd=request_path.parent,
        text=True,
    )


def write_request(path: Path, project_root: Path, request: str, files: list[str]) -> None:
    payload = {
        "assignment": {"files": files, "request": request},
        "project_root": str(project_root),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def response_json(result: subprocess.CompletedProcess[str]) -> dict[str, object]:
    return cast(dict[str, object], json.loads(result.stdout))


def test_inspect_builds_a_deterministic_manifest_without_mutation(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    specification = project_root / "specification.txt"
    specification.write_bytes("Interface: HTTP JSON API\r\nCafé".encode())
    notes = tmp_path / "outside-notes.txt"
    notes.write_text("Use process memory.\n", encoding="utf-8")
    link = project_root / "spec-link.txt"
    link.symlink_to(specification)
    request_text = "Build this café service.\r\nUse FastAPI."
    request_path = tmp_path / "request.json"
    write_request(request_path, project_root, request_text, [str(notes), "spec-link.txt"])

    first = invoke_helper("inspect", request_path)
    write_request(request_path, project_root, request_text, ["spec-link.txt", str(notes)])
    second = invoke_helper("inspect", request_path)

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    first_body = response_json(first)
    second_body = response_json(second)
    assert first_body == second_body
    assert first_body["ok"] is True
    assignment = cast(dict[str, object], first_body["assignment"])
    manifest = cast(dict[str, object], assignment["manifest"])
    assert manifest == {
        "files": [
            {
                "path": str(notes),
                "sha256": "fdbebf42686f172aeb7e651115ade7c982e3db2e60c6ae69a80376ff49128657",
            },
            {
                "path": "specification.txt",
                "sha256": "2719c81d5cae635c744a877dbab3354d2a3a90ec5ece21b8a66b6b8acfb8444e",
            },
        ],
        "request": request_text,
    }
    assert isinstance(assignment["identity"], str)
    assert assignment["identity"].startswith("sha256:")
    assert assignment["snapshot"] == {
        "files": [
            {"content": "Use process memory.\n", "path": str(notes)},
            {"content": "Interface: HTTP JSON API\r\nCafé", "path": "specification.txt"},
        ],
        "request": request_text,
    }
    artifact = cast(dict[str, object], first_body["artifact"])
    assert artifact == {
        "classification": "absent",
        "identity": "absent",
        "path": str(project_root / ".bootstrap" / "project-guide.json"),
    }
    assert not (project_root / ".bootstrap").exists()


@pytest.mark.parametrize(
    ("identified_file", "expected_message"),
    [
        ("missing.txt", "identified file does not exist: missing.txt"),
        ("directory", "identified path is not a regular file: directory"),
        ("invalid.txt", "identified file is not valid UTF-8: invalid.txt"),
    ],
)
def test_inspect_reports_assignment_read_failures(
    tmp_path: Path,
    identified_file: str,
    expected_message: str,
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / "directory").mkdir()
    (project_root / "invalid.txt").write_bytes(b"\xff")
    request_path = tmp_path / "request.json"
    write_request(request_path, project_root, "Build it.", [identified_file])

    result = invoke_helper("inspect", request_path)

    assert result.returncode == 3
    assert response_json(result) == {
        "error": {"code": "assignment_read_failure", "message": expected_message},
        "ok": False,
    }
    assert expected_message in result.stderr
    assert not (project_root / ".bootstrap").exists()


def test_inspect_rejects_duplicate_resolved_files(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    specification = project_root / "specification.txt"
    specification.write_text("HTTP JSON API", encoding="utf-8")
    (project_root / "alias.txt").symlink_to(specification)
    request_path = tmp_path / "request.json"
    write_request(request_path, project_root, "Build it.", ["specification.txt", "alias.txt"])

    result = invoke_helper("inspect", request_path)

    assert result.returncode == 3
    assert response_json(result) == {
        "error": {
            "code": "assignment_read_failure",
            "message": "identified files resolve to a duplicate path: specification.txt",
        },
        "ok": False,
    }


def test_inspect_rejects_a_malformed_request(tmp_path: Path) -> None:
    request_path = tmp_path / "request.json"
    request_path.write_text('{"project_root": 42}', encoding="utf-8")

    result = invoke_helper("inspect", request_path)

    assert result.returncode == 2
    body = response_json(result)
    error = cast(dict[str, object], body["error"])
    assert body["ok"] is False
    assert error["code"] == "malformed_request"
    assert isinstance(error["message"], str)
    assert result.stderr
