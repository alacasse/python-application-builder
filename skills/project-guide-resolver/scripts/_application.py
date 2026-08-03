from __future__ import annotations

import hashlib

from _assignment import apply_request, initialize_operation, inspect_request
from _catalog import build_project_choices, load_catalog
from _codec import assignment_manifest
from _common import CliFailure, JsonObject, canonical_json
from _guide import (
    decode_guide,
    guide_view,
    parse_project_guide,
    validate_guide_integrity,
    validate_guide_schema,
)
from _models import ArtifactView, AssignmentSnapshot, ProjectGuide
from _storage import (
    ArtifactInspection,
    artifact_path_is_absent,
    inspect_artifact,
    publish_no_replace,
)


def invalid_artifact(artifact: ArtifactView, diagnostic: str) -> ArtifactView:
    return ArtifactView(
        classification="invalid",
        identity=artifact.identity,
        path=artifact.path,
        diagnostics=(diagnostic,),
    )


def inspect_existing(
    inspection: ArtifactInspection,
    assignment: AssignmentSnapshot,
) -> tuple[ArtifactView, JsonObject | None]:
    if inspection.content is None:
        raise RuntimeError("existing artifact inspection has no content")
    try:
        raw = decode_guide(inspection.content)
    except CliFailure as error:
        return invalid_artifact(inspection.view, error.message), None
    if raw.get("schema_version") != "1":
        return (
            ArtifactView(
                classification="unsupported_schema",
                identity=inspection.view.identity,
                path=inspection.view.path,
                diagnostics=("schema_version is not supported by this helper",),
            ),
            None,
        )
    try:
        validate_guide_schema(raw)
        stored_manifest = assignment_manifest(raw.get("assignment_manifest"))
        if stored_manifest != assignment.manifest:
            return (
                ArtifactView(
                    classification="assignment_mismatch",
                    identity=inspection.view.identity,
                    path=inspection.view.path,
                    diagnostics=("current Assignment Manifest does not match the Project Guide",),
                ),
                None,
            )
        catalog = load_catalog()
        guide = parse_project_guide(raw, assignment)
        validate_guide_integrity(guide, catalog)
        projection = guide_view(guide)
    except CliFailure as error:
        return invalid_artifact(inspection.view, error.message), None
    return (
        ArtifactView(
            classification="approved" if guide.approval is not None else "draft",
            identity=inspection.view.identity,
            path=inspection.view.path,
        ),
        projection,
    )


def inspect(request_path: str) -> JsonObject:
    assignment = inspect_request(request_path)
    inspection = inspect_artifact(assignment)
    artifact = inspection.view
    projection: JsonObject | None = None
    if artifact.classification == "existing":
        artifact, projection = inspect_existing(inspection, assignment)
    response: JsonObject = {
        "artifact": artifact.to_json(),
        "assignment": {
            "identity": assignment.manifest.identity(),
            "manifest": assignment.manifest.to_json(),
            "snapshot": assignment.source_json(),
        },
        "ok": True,
    }
    if projection is not None:
        response["guide"] = projection
    return response


def apply(request_path: str) -> JsonObject:
    assignment, guard, candidate_payload = apply_request(request_path)
    if guard.observed_artifact_identity != "absent":
        raise CliFailure(
            "artifact_conflict", "initialize requires observed artifact identity absent", 4
        )
    if assignment.manifest.identity() != guard.assignment_manifest_identity:
        raise CliFailure("stale_assignment", "Assignment evidence changed after inspection", 4)
    if not artifact_path_is_absent(assignment):
        raise CliFailure("artifact_conflict", "Project Guide path is not absent", 4)

    operation = initialize_operation(guard, candidate_payload, assignment)
    catalog = load_catalog()
    guide = ProjectGuide(
        schema_version="1",
        assignment_manifest=assignment.manifest,
        project_choices=build_project_choices(operation, catalog),
    )
    validate_guide_schema(guide.to_json())
    fresh_assignment = publish_no_replace(
        assignment.source,
        guard.assignment_manifest_identity,
        guide,
    )
    artifact_bytes = canonical_json(guide.to_json())
    return {
        "artifact": {
            "classification": "draft",
            "identity": f"sha256:{hashlib.sha256(artifact_bytes).hexdigest()}",
            "path": (
                fresh_assignment.source.project_root / ".bootstrap" / "project-guide.json"
            ).as_posix(),
        },
        "guide": guide_view(guide),
        "ok": True,
    }
