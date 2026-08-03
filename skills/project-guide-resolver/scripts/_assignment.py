from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import cast

from _codec import candidate_input, choice_name
from _common import CliFailure, JsonObject, JsonValue, require_exact_keys, strict_json_object
from _models import (
    AssignmentInput,
    AssignmentSnapshot,
    CandidateInput,
    CandidatePayload,
    ChoiceName,
    IdentifiedFile,
    InitializeGuard,
    InitializeOperation,
)


def read_request(path_value: str) -> JsonObject:
    try:
        text = (
            sys.stdin.read() if path_value == "-" else Path(path_value).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError) as error:
        raise CliFailure("malformed_request", f"request cannot be read: {error}", 2) from error
    try:
        parsed = cast(object, json.loads(text))
    except json.JSONDecodeError as error:
        raise CliFailure(
            "malformed_request", f"request is not valid JSON: {error.msg}", 2
        ) from error
    return strict_json_object(parsed, "request")


def parse_assignment(payload: JsonObject, expected_keys: set[str]) -> AssignmentInput:
    require_exact_keys(payload, expected_keys, "request")
    project_root_value = payload.get("project_root")
    if not isinstance(project_root_value, str) or not project_root_value:
        raise CliFailure("malformed_request", "project_root must be a non-empty string", 2)
    project_root = Path(project_root_value)
    if not project_root.is_absolute():
        raise CliFailure("malformed_request", "project_root must be absolute", 2)
    try:
        resolved_root = project_root.resolve(strict=True)
    except OSError as error:
        raise CliFailure(
            "malformed_request", f"project_root cannot be resolved: {error}", 2
        ) from error
    if not resolved_root.is_dir():
        raise CliFailure("malformed_request", "project_root must be a directory", 2)

    assignment = strict_json_object(payload.get("assignment"), "assignment")
    require_exact_keys(assignment, {"files", "request"}, "assignment")
    request = assignment.get("request")
    if not isinstance(request, str):
        raise CliFailure("malformed_request", "assignment.request must be a string", 2)
    files_value = assignment.get("files")
    if not isinstance(files_value, list):
        raise CliFailure("malformed_request", "assignment.files must be an array", 2)
    files = cast(list[JsonValue], files_value)
    if not all(isinstance(item, str) and item for item in files):
        raise CliFailure(
            "malformed_request",
            "assignment.files must contain only non-empty strings",
            2,
        )
    return AssignmentInput(
        project_root=resolved_root,
        request=request,
        specified_files=tuple(cast(str, item) for item in files),
    )


def stored_path(project_root: Path, absolute_path: Path) -> str:
    try:
        return absolute_path.relative_to(project_root).as_posix()
    except ValueError:
        return absolute_path.as_posix()


def read_identified_file(source: AssignmentInput, specified_path: str) -> IdentifiedFile:
    unresolved = Path(specified_path)
    if not unresolved.is_absolute():
        unresolved = source.project_root / unresolved
    try:
        resolved = unresolved.resolve(strict=True)
    except FileNotFoundError as error:
        raise CliFailure(
            "assignment_read_failure",
            f"identified file does not exist: {specified_path}",
            3,
        ) from error
    except OSError as error:
        raise CliFailure(
            "assignment_read_failure",
            f"identified file cannot be resolved: {specified_path}: {error}",
            3,
        ) from error
    if not resolved.is_file():
        raise CliFailure(
            "assignment_read_failure",
            f"identified path is not a regular file: {specified_path}",
            3,
        )
    try:
        raw_content = resolved.read_bytes()
    except OSError as error:
        raise CliFailure(
            "assignment_read_failure",
            f"identified file cannot be read: {specified_path}: {error}",
            3,
        ) from error
    try:
        content = raw_content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise CliFailure(
            "assignment_read_failure",
            f"identified file is not valid UTF-8: {specified_path}",
            3,
        ) from error
    return IdentifiedFile(
        stored_path=stored_path(source.project_root, resolved),
        absolute_path=resolved,
        content=content,
        sha256=hashlib.sha256(raw_content).hexdigest(),
    )


def snapshot_assignment(source: AssignmentInput) -> AssignmentSnapshot:
    identified_files = tuple(
        sorted(
            (read_identified_file(source, path) for path in source.specified_files),
            key=lambda identified: identified.stored_path,
        )
    )
    seen: set[Path] = set()
    for identified in identified_files:
        if identified.absolute_path in seen:
            raise CliFailure(
                "assignment_read_failure",
                f"identified files resolve to a duplicate path: {identified.stored_path}",
                3,
            )
        seen.add(identified.absolute_path)
    return AssignmentSnapshot(source=source, files=identified_files)


def inspect_request(request_path: str) -> AssignmentSnapshot:
    source = parse_assignment(
        read_request(request_path),
        {"assignment", "project_root"},
    )
    return snapshot_assignment(source)


def parse_candidates(
    value: object, assignment: AssignmentSnapshot
) -> dict[ChoiceName, CandidateInput]:
    raw_candidates = strict_json_object(value, "operation.candidates")
    candidates: dict[ChoiceName, CandidateInput] = {}
    for raw_choice, supplied_value in raw_candidates.items():
        choice = choice_name(raw_choice, "operation candidate choice")
        if not isinstance(supplied_value, list) or len(supplied_value) != 1:
            raise CliFailure(
                "malformed_request",
                f"initialize requires exactly one candidate for {choice.value}",
                2,
            )
        candidates[choice] = candidate_input(supplied_value[0], assignment)
    return candidates


def apply_request(
    request_path: str,
) -> tuple[AssignmentSnapshot, InitializeGuard, CandidatePayload]:
    payload = read_request(request_path)
    source = parse_assignment(payload, {"assignment", "operation", "project_root"})
    assignment = snapshot_assignment(source)
    operation = strict_json_object(payload.get("operation"), "operation")
    require_exact_keys(
        operation,
        {"assignment_manifest_identity", "candidates", "observed_artifact_identity", "type"},
        "operation",
    )
    if operation.get("type") != "initialize":
        raise CliFailure("malformed_request", "apply supports only initialize", 2)
    manifest_identity = operation.get("assignment_manifest_identity")
    if not isinstance(manifest_identity, str):
        raise CliFailure("malformed_request", "assignment_manifest_identity must be a string", 2)
    observed_identity = operation.get("observed_artifact_identity")
    if not isinstance(observed_identity, str):
        raise CliFailure("malformed_request", "observed_artifact_identity must be a string", 2)
    return (
        assignment,
        InitializeGuard(
            assignment_manifest_identity=manifest_identity,
            observed_artifact_identity=observed_identity,
        ),
        CandidatePayload(value=operation.get("candidates")),
    )


def initialize_operation(
    guard: InitializeGuard,
    payload: CandidatePayload,
    assignment: AssignmentSnapshot,
) -> InitializeOperation:
    return InitializeOperation(
        assignment_manifest_identity=guard.assignment_manifest_identity,
        observed_artifact_identity=guard.observed_artifact_identity,
        candidates=parse_candidates(payload.value, assignment),
    )
