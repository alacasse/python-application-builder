from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from test_initialize_cli import assignment_payload, create_project, initialize, write_payload
from test_manifest_cli import invoke_helper, response_json


def inspect_project(project_root: Path, request_path: Path) -> tuple[dict[str, object], bytes]:
    write_payload(request_path, assignment_payload(project_root))
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    before = guide_path.read_bytes()
    result = invoke_helper("inspect", request_path)
    assert result.returncode == 0, result.stderr
    assert guide_path.read_bytes() == before
    return response_json(result), before


def test_inspect_revalidates_the_blocker_free_unapproved_draft(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    apply_body, _ = initialize(project_root, request_path)

    inspect_body, _ = inspect_project(project_root, request_path)

    assert inspect_body["ok"] is True
    assert inspect_body["artifact"] == apply_body["artifact"]
    assert inspect_body["guide"] == apply_body["guide"]
    guide = cast(dict[str, object], inspect_body["guide"])
    assert guide["state"] == "draft"
    assert guide["blockers"] == []
    assert len(cast(dict[str, object], guide["effective_choices"])) == 36


def test_inspect_classifies_unknown_guide_properties_as_invalid(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    _, guide_bytes = initialize(project_root, request_path)
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    guide = cast(dict[str, object], json.loads(guide_bytes))
    guide["derived_state"] = "draft"
    changed_bytes = json.dumps(guide, separators=(",", ":"), sort_keys=True).encode()
    guide_path.write_bytes(changed_bytes)

    inspect_body, preserved = inspect_project(project_root, request_path)

    assert preserved == changed_bytes
    artifact = cast(dict[str, object], inspect_body["artifact"])
    assert artifact["classification"] == "invalid"
    assert "guide" not in inspect_body
    assert "Additional properties are not allowed" in cast(list[str], artifact["diagnostics"])[0]


def test_inspect_classifies_broken_candidate_identity_as_invalid(tmp_path: Path) -> None:
    project_root = create_project(tmp_path)
    request_path = tmp_path / "request.json"
    _, guide_bytes = initialize(project_root, request_path)
    guide_path = project_root / ".bootstrap" / "project-guide.json"
    guide = cast(dict[str, object], json.loads(guide_bytes))
    choices = cast(dict[str, object], guide["project_choices"])
    interface = cast(dict[str, object], choices["application_interface"])
    candidate = cast(dict[str, object], cast(list[object], interface["candidates"])[0])
    candidate["id"] = f"sha256:{'0' * 64}"
    changed_bytes = json.dumps(guide, separators=(",", ":"), sort_keys=True).encode()
    guide_path.write_bytes(changed_bytes)

    inspect_body, preserved = inspect_project(project_root, request_path)

    assert preserved == changed_bytes
    artifact = cast(dict[str, object], inspect_body["artifact"])
    assert artifact["classification"] == "invalid"
    assert artifact["diagnostics"] == ["candidate identity does not match: application_interface"]
