from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest
from test_catalog_contract import CHOICE_NAMES
from test_manifest_cli import invoke_helper, response_json

REQUEST_TEXT = "Build this with FastAPI and keep data in process memory."
SPEC_TEXT = "The service exposes an HTTP JSON API."


def assignment_payload(project_root: Path) -> dict[str, object]:
    return {
        "assignment": {"files": ["specification.txt"], "request": REQUEST_TEXT},
        "project_root": str(project_root),
    }


def request_source(evidence: str) -> dict[str, object]:
    start = REQUEST_TEXT.index(evidence)
    return {
        "evidence": evidence,
        "kind": "assignment_request",
        "locator": {"end": start + len(evidence), "start": start},
    }


def file_source(evidence: str) -> dict[str, object]:
    start = SPEC_TEXT.index(evidence)
    return {
        "evidence": evidence,
        "kind": "assignment_file",
        "locator": {
            "end": start + len(evidence),
            "path": "specification.txt",
            "start": start,
        },
    }


def assignment_candidates() -> dict[str, object]:
    return {
        "application_interface": [
            {
                "source": file_source("HTTP JSON API"),
                "value": {"kind": "literal", "value": "http_json_api"},
            }
        ],
        "web_framework": [
            {
                "source": request_source("FastAPI"),
                "value": {"kind": "component", "name": "fastapi"},
            }
        ],
        "persistence": [
            {
                "source": request_source("process memory"),
                "value": {"kind": "literal", "value": "process_memory"},
            }
        ],
    }


def write_payload(path: Path, payload: dict[str, object]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def inspect_absent(project_root: Path, request_path: Path) -> str:
    write_payload(request_path, assignment_payload(project_root))
    result = invoke_helper("inspect", request_path)
    assert result.returncode == 0, result.stderr
    assignment = cast(dict[str, object], response_json(result)["assignment"])
    return cast(str, assignment["identity"])


def apply_payload(project_root: Path, manifest_identity: str) -> dict[str, object]:
    payload = assignment_payload(project_root)
    payload["operation"] = {
        "assignment_manifest_identity": manifest_identity,
        "candidates": assignment_candidates(),
        "observed_artifact_identity": "absent",
        "type": "initialize",
    }
    return payload


def initialize(project_root: Path, request_path: Path) -> tuple[dict[str, object], bytes]:
    manifest_identity = inspect_absent(project_root, request_path)
    write_payload(request_path, apply_payload(project_root, manifest_identity))
    result = invoke_helper("apply", request_path)
    assert result.returncode == 0, result.stderr
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    return response_json(result), guide_path.read_bytes()


def create_project(tmp_path: Path, name: str = "project") -> Path:
    project_root = tmp_path / name
    project_root.mkdir()
    (project_root / "specification.txt").write_text(SPEC_TEXT, encoding="utf-8")
    return project_root


def test_initialize_publishes_one_blocker_free_unapproved_draft(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"

    apply_body, guide_bytes = initialize(project_root, request_path)
    guide = cast(dict[str, object], json.loads(guide_bytes))

    assert apply_body["ok"] is True
    guide_result = cast(dict[str, object], apply_body["guide"])
    assert guide_result["state"] == "draft"
    assert guide_result["blockers"] == []
    assert isinstance(guide_result["revision"], str)
    assert "guide_approval" not in guide
    assert set(guide) == {"assignment_manifest", "project_choices", "schema_version"}
    choices = cast(dict[str, object], guide["project_choices"])
    assert tuple(sorted(choices)) == tuple(sorted(CHOICE_NAMES))

    interface = cast(dict[str, object], choices["application_interface"])
    interface_candidate = cast(dict[str, object], cast(list[object], interface["candidates"])[0])
    assert cast(dict[str, object], interface_candidate["source"])["kind"] == "assignment_file"
    assert interface_candidate["value"] == {"kind": "literal", "value": "http_json_api"}

    framework = cast(dict[str, object], choices["web_framework"])
    framework_candidate = cast(dict[str, object], cast(list[object], framework["candidates"])[0])
    assert framework_candidate["id"] == (
        "sha256:188360116b880b375a2ee79f311070f989a1d6d31d00cef5cdbbb53296dcc7bd"
    )
    assert guide_result["revision"] == (
        "sha256:2aea66348f0b5cd70252073bdf54f9b37bb0ddc64f9c7d89624ae66de42db58e"
    )

    runtime = cast(dict[str, object], choices["python_runtime"])
    runtime_candidate = cast(dict[str, object], cast(list[object], runtime["candidates"])[0])
    runtime_source = cast(dict[str, object], runtime_candidate["source"])
    assert runtime_source["kind"] == "catalog_default"
    assert runtime_source["evidence"] == "Python 3.14 is the sole runtime supported by catalog 1."


def test_initialize_is_canonical_across_project_locations(tmp_path: Path) -> None:
    first_root = create_project(tmp_path, "first")
    second_root = create_project(tmp_path, "second")

    first_body, first_bytes = initialize(first_root, tmp_path / "first-request.json")
    second_body, second_bytes = initialize(second_root, tmp_path / "second-request.json")

    assert first_bytes == second_bytes
    assert (
        cast(dict[str, object], first_body["guide"])["revision"]
        == cast(dict[str, object], second_body["guide"])["revision"]
    )


@pytest.mark.parametrize(
    "version",
    [
        ">=0.139.3,<0.139.9",
        ">=0.139.3,<0.139.9,!=0.139.5",
        ">0.139.2,<=0.139.9",
        "~=0.139.3",
        "==0.139.3",
        "==0.139.3.*",
        ">=0.139.3,<0.139.6,!=0.139.3.*,!=0.139.5.*",
        ">=0.139.3,<=0.139.4,!=0.139.3.*",
    ],
)
def test_initialize_accepts_a_component_constraint_inside_catalog_support(
    tmp_path: Path,
    version: str,
) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    payload = apply_payload(project_root, identity)
    operation = cast(dict[str, object], payload["operation"])
    candidates = cast(dict[str, object], operation["candidates"])
    framework = cast(list[object], candidates["web_framework"])
    candidate = cast(dict[str, object], framework[0])
    candidate["value"] = {
        "kind": "component",
        "name": "fastapi",
        "version": version,
    }
    write_payload(request_path, payload)

    result = invoke_helper("apply", request_path)

    assert result.returncode == 0, result.stderr
    guide = cast(dict[str, object], response_json(result)["guide"])
    choices = cast(dict[str, object], guide["effective_choices"])
    selected_framework = cast(dict[str, object], choices["web_framework"])
    assert selected_framework["value"] == candidate["value"]


@pytest.mark.parametrize(
    "candidate_change",
    [
        {"unknown_choice": []},
        {"web_framework": []},
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {"kind": "component", "name": "flask"},
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": ">=0.139.2rc1,<0.140",
                    },
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": ">=0.139.3",
                    },
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": "==0.139.*",
                    },
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": ">0.139.3,<=0.139.3",
                    },
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": "==0.139.3,!=0.139.3",
                    },
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": "===0.139.3",
                    },
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": ">=0.139.3,<0.139.4,!=0.139.3.*",
                    },
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": ">=0.139.3,<0.139.5,!=0.139.3.*,!=0.139.4.*",
                    },
                }
            ]
        },
        {
            "web_framework": [
                {
                    "source": request_source("FastAPI"),
                    "value": {
                        "kind": "component",
                        "name": "fastapi",
                        "version": ">=0.139.3,<=0.139.4,!=0.139.3.*,!=0.139.4",
                    },
                }
            ]
        },
    ],
)
def test_initialize_rejects_unknown_missing_or_unsupported_candidates(
    tmp_path: Path,
    candidate_change: dict[str, object],
) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    payload = apply_payload(project_root, identity)
    operation = cast(dict[str, object], payload["operation"])
    candidates = cast(dict[str, object], operation["candidates"])
    candidates.update(candidate_change)
    write_payload(request_path, payload)

    result = invoke_helper("apply", request_path)

    assert result.returncode == 2
    assert cast(dict[str, object], response_json(result)["error"])["code"] == "malformed_request"
    assert not (project_root / ".bootstrap" / "project-guide.json").exists()


def test_initialize_rejects_a_broken_evidence_locator(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    payload = apply_payload(project_root, identity)
    operation = cast(dict[str, object], payload["operation"])
    candidates = cast(dict[str, object], operation["candidates"])
    framework = cast(list[object], candidates["web_framework"])
    candidate = cast(dict[str, object], framework[0])
    source = cast(dict[str, object], candidate["source"])
    source["evidence"] = "Django"
    write_payload(request_path, payload)

    result = invoke_helper("apply", request_path)

    assert result.returncode == 2
    assert "does not match its Assignment request span" in result.stderr
    assert not (project_root / ".bootstrap" / "project-guide.json").exists()


def test_initialize_rejects_changed_assignment_evidence(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    payload = apply_payload(project_root, identity)
    (project_root / "specification.txt").write_text(
        f"{SPEC_TEXT}\nChanged after inspection.",
        encoding="utf-8",
    )
    write_payload(request_path, payload)

    result = invoke_helper("apply", request_path)

    assert result.returncode == 4
    error = cast(dict[str, object], response_json(result)["error"])
    assert error["code"] == "stale_assignment"
    assert not (project_root / ".bootstrap" / "project-guide.json").exists()


def test_initialize_reports_replaced_cited_evidence_as_stale(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    payload = apply_payload(project_root, identity)
    (project_root / "specification.txt").write_text(
        SPEC_TEXT.replace("HTTP JSON API", "HTTP text API"),
        encoding="utf-8",
    )
    write_payload(request_path, payload)

    result = invoke_helper("apply", request_path)

    assert result.returncode == 4
    error = cast(dict[str, object], response_json(result)["error"])
    assert error["code"] == "stale_assignment"
    assert not (project_root / ".bootstrap" / "project-guide.json").exists()


def test_initialize_never_replaces_a_newly_existing_artifact(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    identity = inspect_absent(project_root, request_path)
    payload = apply_payload(project_root, identity)
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    guide_path.parent.mkdir()
    existing = b'{"belongs":"to another session"}'
    guide_path.write_bytes(existing)
    write_payload(request_path, payload)

    result = invoke_helper("apply", request_path)

    assert result.returncode == 4
    error = cast(dict[str, object], response_json(result)["error"])
    assert error["code"] == "artifact_conflict"
    assert guide_path.read_bytes() == existing
    assert list(guide_path.parent.iterdir()) == [guide_path]
