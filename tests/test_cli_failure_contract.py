from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest
from test_initialize_cli import (
    REQUEST_TEXT,
    SPEC_TEXT,
    apply_payload,
    assignment_candidates,
    assignment_payload,
    create_project,
    file_source,
    initialize,
    inspect_absent,
    request_source,
    write_payload,
)
from test_manifest_cli import HELPER, invoke_helper, response_json

type PayloadBuilder = Callable[[Path], object]

BAD_INSPECT_PAYLOADS: tuple[PayloadBuilder, ...] = (
    lambda root: [],
    lambda root: {"assignment": {"files": [], "request": "Build it."}, "project_root": 42},
    lambda root: {"assignment": {"files": [], "request": "Build it."}, "project_root": "relative"},
    lambda root: {
        "assignment": {"files": [], "request": "Build it."},
        "project_root": str(root / "missing"),
    },
    lambda root: {
        "assignment": {"files": [], "request": "Build it."},
        "project_root": str(root / "root.txt"),
    },
    lambda root: {"assignment": [], "project_root": str(root)},
    lambda root: {"assignment": {"files": [], "request": 7}, "project_root": str(root)},
    lambda root: {
        "assignment": {"files": "none", "request": "Build it."},
        "project_root": str(root),
    },
    lambda root: {"assignment": {"files": [""], "request": "Build it."}, "project_root": str(root)},
    lambda root: {
        "assignment": {"files": [], "request": "Build it."},
        "extra": True,
        "project_root": str(root),
    },
)


def invoke_arguments(arguments: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HELPER), *arguments],
        capture_output=True,
        check=False,
        cwd=cwd,
        text=True,
    )


@pytest.mark.parametrize("payload_builder", BAD_INSPECT_PAYLOADS)
def test_inspect_rejects_every_malformed_envelope(
    tmp_path: Path,
    payload_builder: PayloadBuilder,
) -> None:
    (tmp_path / "root.txt").write_text("not a directory", encoding="utf-8")
    request_path = tmp_path / "request.json"
    request_path.write_text(json.dumps(payload_builder(tmp_path)), encoding="utf-8")

    result = invoke_helper("inspect", request_path)

    assert result.returncode == 2
    assert cast(dict[str, object], response_json(result)["error"])["code"] == "malformed_request"


def test_cli_reports_bad_json_missing_requests_and_unavailable_commands(tmp_path: Path) -> None:
    request_path = tmp_path / "request.json"
    request_path.write_text("not json", encoding="utf-8")
    bad_json = invoke_helper("inspect", request_path)
    missing = invoke_helper("inspect", tmp_path / "missing.json")
    bad_usage = invoke_arguments([], tmp_path)
    unavailable = invoke_arguments(["read-approved", "--request", str(request_path)], tmp_path)

    assert [
        bad_json.returncode,
        missing.returncode,
        bad_usage.returncode,
        unavailable.returncode,
    ] == [
        2,
        2,
        2,
        2,
    ]
    for result in (bad_json, missing, bad_usage, unavailable):
        assert (
            cast(dict[str, object], response_json(result)["error"])["code"] == "malformed_request"
        )


def valid_operation(identity: str) -> dict[str, object]:
    return cast(dict[str, object], apply_payload(Path("/unused"), identity)["operation"])


def test_apply_rejects_invalid_operation_guards(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    extra = valid_operation(identity)
    extra["extra"] = True
    operations: tuple[tuple[object, int], ...] = (
        (None, 2),
        ({}, 2),
        (extra, 2),
        ({**valid_operation(identity), "extra": float("nan")}, 2),
        ({**valid_operation(identity), "type": "approve"}, 2),
        ({**valid_operation(identity), "observed_artifact_identity": "sha256:old"}, 4),
        ({**valid_operation(identity), "observed_artifact_identity": 42}, 2),
        ({**valid_operation(identity), "assignment_manifest_identity": 42}, 2),
        ({**valid_operation(identity), "assignment_manifest_identity": f"sha256:{'0' * 64}"}, 4),
        ({**valid_operation(identity), "candidates": []}, 2),
    )

    for operation, expected_exit in operations:
        payload = assignment_payload(project_root)
        payload["operation"] = operation
        write_payload(request_path, payload)
        result = invoke_helper("apply", request_path)
        assert result.returncode == expected_exit, result.stderr
        assert not (project_root / ".bootstrap" / "project-guide.json").exists()


def framework_candidates(candidate: object) -> dict[str, object]:
    candidates = assignment_candidates()
    candidates["web_framework"] = [candidate]
    return candidates


def test_apply_rejects_malformed_candidate_values_and_sources(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    valid_value = {"kind": "component", "name": "fastapi"}
    request_start = REQUEST_TEXT.index("FastAPI")
    file_start = SPEC_TEXT.index("HTTP JSON API")
    cases: tuple[object, ...] = (
        42,
        {"source": {}, "value": valid_value},
        {"source": {**request_source("FastAPI"), "evidence": ""}, "value": valid_value},
        {
            "source": {**request_source("FastAPI"), "locator": {"end": 7, "start": "0"}},
            "value": valid_value,
        },
        {
            "source": {**request_source("FastAPI"), "locator": {"end": "7", "start": 0}},
            "value": valid_value,
        },
        {
            "source": {**request_source("FastAPI"), "locator": {"end": 2, "start": 2}},
            "value": valid_value,
        },
        {
            "source": {
                **request_source("FastAPI"),
                "evidence": REQUEST_TEXT[request_start:],
                "locator": {"end": len(REQUEST_TEXT) + 1, "start": request_start},
            },
            "value": valid_value,
        },
        {"source": {**request_source("FastAPI"), "kind": "user_answer"}, "value": valid_value},
        {
            "source": {
                **file_source("HTTP JSON API"),
                "locator": {"end": 33, "path": 7, "start": 20},
            },
            "value": valid_value,
        },
        {
            "source": {
                **file_source("HTTP JSON API"),
                "locator": {"end": 33, "path": "missing.txt", "start": 20},
            },
            "value": valid_value,
        },
        {
            "source": {
                **file_source("HTTP JSON API"),
                "evidence": SPEC_TEXT[file_start:],
                "locator": {
                    "end": len(SPEC_TEXT) + 1,
                    "path": "specification.txt",
                    "start": file_start,
                },
            },
            "value": valid_value,
        },
        {"source": {**file_source("HTTP JSON API"), "evidence": "wrong"}, "value": valid_value},
        {"source": request_source("FastAPI"), "value": {"kind": "literal", "value": "fastapi"}},
        {"source": request_source("FastAPI"), "value": {"kind": "unknown"}},
        {
            "source": request_source("FastAPI"),
            "value": {
                "items": [{"name": "extension", "version": ">=1,<2"}],
                "kind": "component_list",
            },
        },
        {"source": request_source("FastAPI"), "value": {**valid_value, "version": 7}},
        {"source": request_source("FastAPI"), "value": {**valid_value, "version": "banana"}},
        {
            "source": request_source("FastAPI"),
            "value": {**valid_value, "version": ">=0.139.1,<0.140"},
        },
        {
            "source": request_source("FastAPI"),
            "value": {**valid_value, "version": ">=0.139.8,<0.139.3"},
        },
    )

    for candidate in cases:
        payload = assignment_payload(project_root)
        payload["operation"] = {
            **valid_operation(identity),
            "candidates": framework_candidates(candidate),
        }
        write_payload(request_path, payload)
        result = invoke_helper("apply", request_path)
        assert result.returncode == 2, result.stderr
        assert not (project_root / ".bootstrap" / "project-guide.json").exists()


def test_apply_rejects_missing_anchor_and_unsupported_literal(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    missing = assignment_candidates()
    del missing["web_framework"]
    unsupported = assignment_candidates()
    unsupported["application_interface"] = [
        {
            "source": file_source("HTTP JSON API"),
            "value": {"kind": "literal", "value": "graphql"},
        }
    ]

    for candidates in (missing, unsupported):
        payload = assignment_payload(project_root)
        payload["operation"] = {**valid_operation(identity), "candidates": candidates}
        write_payload(request_path, payload)
        result = invoke_helper("apply", request_path)
        assert result.returncode == 2, result.stderr


def test_inspect_recognizes_schema_valid_approval_for_the_current_revision(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    apply_body, original = initialize(project_root, request_path)
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    revision = cast(dict[str, object], apply_body["guide"])["revision"]
    guide = cast(dict[str, object], json.loads(original))
    guide["guide_approval"] = {
        "confirmation_evidence": "looks good",
        "confirmed_at": "2026-08-03T02:00:00Z",
        "confirmed_by": "requester",
        "revision": revision,
    }
    guide_path.write_text(
        json.dumps(guide, separators=(",", ":"), sort_keys=True), encoding="utf-8"
    )

    result = invoke_helper_after_writing_assignment(project_root, request_path)

    assert result.returncode == 0, result.stderr
    assert cast(dict[str, object], response_json(result)["guide"])["state"] == "approved"


@pytest.mark.parametrize(
    ("revision", "confirmed_at"),
    [
        (f"sha256:{'0' * 64}", "2026-08-03T02:00:00Z"),
        ("current", "2026-08-03T03:00:00+01:00"),
        ("current", "not-a-time"),
    ],
)
def test_inspect_rejects_stale_or_non_utc_approval(
    tmp_path: Path,
    revision: str,
    confirmed_at: str,
) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    apply_body, original = initialize(project_root, request_path)
    current_revision = cast(dict[str, object], apply_body["guide"])["revision"]
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    guide = cast(dict[str, object], json.loads(original))
    guide["guide_approval"] = {
        "confirmation_evidence": "looks good",
        "confirmed_at": confirmed_at,
        "confirmed_by": "requester",
        "revision": current_revision if revision == "current" else revision,
    }

    result = write_guide_and_inspect(guide, guide_path, project_root, request_path)

    assert artifact_classification(result) == "invalid"


def canonical_identity(value: dict[str, object]) -> str:
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"


def test_inspect_classifies_other_non_reusable_artifacts(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    _, original = initialize(project_root, request_path)
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    guide_path.write_bytes(b"not json")
    invalid = invoke_helper_after_writing_assignment(project_root, request_path)
    guide_path.write_text('{"schema_version":"2"}', encoding="utf-8")
    unsupported = invoke_helper_after_writing_assignment(project_root, request_path)
    guide_path.write_bytes(original)
    mismatch_payload = assignment_payload(project_root)
    cast(dict[str, object], mismatch_payload["assignment"])["request"] = "A different Assignment"
    write_payload(request_path, mismatch_payload)
    mismatch = invoke_helper("inspect", request_path)

    assert artifact_classification(invalid) == "invalid"
    assert artifact_classification(unsupported) == "unsupported_schema"
    assert artifact_classification(mismatch) == "assignment_mismatch"


def invoke_helper_after_writing_assignment(
    project_root: Path,
    request_path: Path,
) -> subprocess.CompletedProcess[str]:
    write_payload(request_path, assignment_payload(project_root))
    return invoke_helper("inspect", request_path)


def artifact_classification(result: subprocess.CompletedProcess[str]) -> object:
    assert result.returncode == 0, result.stderr
    return cast(dict[str, object], response_json(result)["artifact"])["classification"]


def test_inspect_rejects_incomplete_and_future_sourced_initialize_guides(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    _, original = initialize(project_root, request_path)
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    guide = cast(dict[str, object], json.loads(original))
    choices = cast(dict[str, object], guide["project_choices"])
    del choices["logging"]
    guide_path.write_text(
        json.dumps(guide, separators=(",", ":"), sort_keys=True), encoding="utf-8"
    )
    incomplete = invoke_helper_after_writing_assignment(project_root, request_path)

    guide = cast(dict[str, object], json.loads(original))
    choices = cast(dict[str, object], guide["project_choices"])
    framework = cast(dict[str, object], choices["web_framework"])
    candidate = cast(dict[str, object], cast(list[object], framework["candidates"])[0])
    candidate["source"] = {
        "answer": "FastAPI",
        "evidence": "FastAPI",
        "kind": "user_answer",
        "locator": {"end": 7, "start": 0},
    }
    candidate["id"] = canonical_identity(
        {"choice": "web_framework", "source": candidate["source"], "value": candidate["value"]}
    )
    guide_path.write_text(
        json.dumps(guide, separators=(",", ":"), sort_keys=True), encoding="utf-8"
    )
    future_source = invoke_helper_after_writing_assignment(project_root, request_path)

    guide = cast(dict[str, object], json.loads(original))
    choices = cast(dict[str, object], guide["project_choices"])
    framework = cast(dict[str, object], choices["web_framework"])
    candidate = cast(dict[str, object], cast(list[object], framework["candidates"])[0])
    candidate["source"] = {
        "answer": "FastAPI",
        "evidence": "astAPI",
        "kind": "user_answer",
        "locator": {"end": 6, "start": 0},
    }
    candidate["id"] = canonical_identity(
        {"choice": "web_framework", "source": candidate["source"], "value": candidate["value"]}
    )
    guide_path.write_text(
        json.dumps(guide, separators=(",", ":"), sort_keys=True), encoding="utf-8"
    )
    broken_user_span = invoke_helper_after_writing_assignment(project_root, request_path)

    assert artifact_classification(incomplete) == "invalid"
    assert artifact_classification(future_source) == "invalid"
    assert artifact_classification(broken_user_span) == "invalid"


def write_guide_and_inspect(
    guide: dict[str, object],
    guide_path: Path,
    project_root: Path,
    request_path: Path,
) -> subprocess.CompletedProcess[str]:
    guide_path.write_text(
        json.dumps(guide, separators=(",", ":"), sort_keys=True), encoding="utf-8"
    )
    return invoke_helper_after_writing_assignment(project_root, request_path)


def test_inspect_rejects_empty_unnormalized_and_tampered_default_candidates(
    tmp_path: Path,
) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    _, original = initialize(project_root, request_path)
    guide_path = project_root / ".bootstrap" / "project-guide.json"

    empty = cast(dict[str, object], json.loads(original))
    choices = cast(dict[str, object], empty["project_choices"])
    cast(dict[str, object], choices["logging"])["candidates"] = []
    empty_result = write_guide_and_inspect(empty, guide_path, project_root, request_path)

    unnormalized = cast(dict[str, object], json.loads(original))
    choices = cast(dict[str, object], unnormalized["project_choices"])
    framework = cast(dict[str, object], choices["web_framework"])
    candidate = cast(dict[str, object], cast(list[object], framework["candidates"])[0])
    cast(dict[str, object], candidate["value"]).pop("version")
    candidate["id"] = canonical_identity(
        {"choice": "web_framework", "source": candidate["source"], "value": candidate["value"]}
    )
    unnormalized_result = write_guide_and_inspect(
        unnormalized, guide_path, project_root, request_path
    )

    tampered = cast(dict[str, object], json.loads(original))
    choices = cast(dict[str, object], tampered["project_choices"])
    runtime = cast(dict[str, object], choices["python_runtime"])
    candidate = cast(dict[str, object], cast(list[object], runtime["candidates"])[0])
    cast(dict[str, object], candidate["source"])["evidence"] = "tampered rationale"
    candidate["id"] = canonical_identity(
        {"choice": "python_runtime", "source": candidate["source"], "value": candidate["value"]}
    )
    tampered_result = write_guide_and_inspect(tampered, guide_path, project_root, request_path)

    assert artifact_classification(empty_result) == "invalid"
    assert artifact_classification(unnormalized_result) == "invalid"
    assert artifact_classification(tampered_result) == "invalid"


def test_apply_returns_json_for_an_unexpected_filesystem_failure(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    bootstrap = project_root / ".bootstrap"
    bootstrap.mkdir()
    bootstrap.chmod(0o500)
    write_payload(request_path, apply_payload(project_root, identity))

    try:
        result = invoke_helper("apply", request_path)
    finally:
        bootstrap.chmod(0o700)

    assert result.returncode == 1
    assert cast(dict[str, object], response_json(result)["error"])["code"] == "unexpected_failure"


def test_apply_rejects_a_bootstrap_symlink_without_writing_outside_root(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (project_root / ".bootstrap").symlink_to(outside, target_is_directory=True)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    write_payload(request_path, apply_payload(project_root, identity))

    result = invoke_helper("apply", request_path)

    assert result.returncode == 4
    assert cast(dict[str, object], response_json(result)["error"])["code"] == "artifact_conflict"
    assert not (outside / "project-guide.json").exists()


def test_inspect_rejects_a_guide_symlink_without_reading_outside_root(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    bootstrap = project_root / ".bootstrap"
    bootstrap.mkdir()
    outside = tmp_path / "outside-guide.json"
    outside.write_text('{"schema_version":"1"}', encoding="utf-8")
    (bootstrap / "project-guide.json").symlink_to(outside)
    request_path = tmp_path / "request.json"
    write_payload(request_path, assignment_payload(project_root))

    result = invoke_helper("inspect", request_path)

    assert result.returncode == 0, result.stderr
    artifact = cast(dict[str, object], response_json(result)["artifact"])
    assert artifact["classification"] == "invalid"
    assert outside.read_text(encoding="utf-8") == '{"schema_version":"1"}'
