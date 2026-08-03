from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from _catalog import default_candidate, normalized_value
from _codec import assignment_manifest, guide_approval, stored_candidate
from _common import CliFailure, JsonObject, JsonValue, array_member, require_exact_keys
from _models import (
    AssignmentFileSource,
    AssignmentRequestSource,
    AssignmentSnapshot,
    Candidate,
    CatalogDefaultSource,
    ChoiceEntry,
    ChoiceName,
    ProjectGuide,
    SupportCatalog,
)
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.protocols import Validator

ASSET_ROOT = Path(__file__).resolve().parent.parent / "assets"


def load_schema() -> JsonObject:
    path = ASSET_ROOT / "project-guide-schema.v1.json"
    try:
        parsed = cast(object, json.loads(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RuntimeError(f"cannot load immutable asset {path}: {error}") from error
    from _common import strict_json_object

    return strict_json_object(parsed, "project-guide-schema.v1.json")


def validate_guide_schema(guide: JsonObject) -> None:
    validator = cast(
        Validator,
        Draft202012Validator(load_schema(), format_checker=FormatChecker()),
    )
    error = next(iter(validator.iter_errors(guide)), None)
    if error is not None:
        path = ".".join(str(item) for item in error.absolute_path)
        location = path or "guide"
        raise CliFailure(
            "malformed_request",
            f"Project Guide Schema violation at {location}: {error.message}",
            2,
        )


def decode_guide(artifact_bytes: bytes) -> JsonObject:
    from _common import strict_json_object

    try:
        parsed = cast(object, json.loads(artifact_bytes.decode("utf-8")))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise CliFailure(
            "invalid_guide_artifact", f"guide is not valid JSON: {error}", 2
        ) from error
    return strict_json_object(parsed, "guide")


def stored_choice_entry(
    raw_entry: JsonValue,
    choice: ChoiceName,
    assignment: AssignmentSnapshot,
) -> ChoiceEntry:
    from _common import strict_json_object

    entry = strict_json_object(raw_entry, f"guide.project_choices.{choice.value}")
    require_exact_keys(entry, {"candidates"}, f"guide.project_choices.{choice.value}")
    candidates = array_member(entry, "candidates", f"guide.project_choices.{choice.value}")
    if len(candidates) != 1:
        raise CliFailure(
            "invalid_guide_artifact",
            f"initialize Draft requires one candidate: {choice.value}",
            2,
        )
    return ChoiceEntry(candidate=stored_candidate(candidates[0], choice, assignment))


def parse_project_guide(
    raw: JsonObject,
    assignment: AssignmentSnapshot,
) -> ProjectGuide:
    from _common import object_member

    raw_choices = object_member(raw, "project_choices", "guide")
    choices: dict[ChoiceName, ChoiceEntry] = {}
    try:
        names = tuple(ChoiceName(name) for name in raw_choices)
    except ValueError as error:
        raise CliFailure("invalid_guide_artifact", f"unknown Project Choice: {error}", 2) from error
    if set(names) != set(ChoiceName):
        raise CliFailure(
            "invalid_guide_artifact",
            "project_choices does not contain the complete catalog 1 choice set",
            2,
        )
    for name in ChoiceName:
        choices[name] = stored_choice_entry(raw_choices[name.value], name, assignment)
    approval_value = raw.get("guide_approval")
    return ProjectGuide(
        schema_version="1",
        assignment_manifest=assignment_manifest(raw.get("assignment_manifest")),
        project_choices=choices,
        approval=guide_approval(approval_value) if approval_value is not None else None,
    )


def validate_candidate_integrity(
    choice: ChoiceName,
    candidate: Candidate,
    catalog: SupportCatalog,
) -> None:
    expected = Candidate.create(choice, candidate.value, candidate.source)
    if candidate.identity != expected.identity:
        raise CliFailure(
            "invalid_guide_artifact",
            f"candidate identity does not match: {choice.value}",
            2,
        )
    definition = catalog.choices[choice]
    if isinstance(candidate.source, (AssignmentRequestSource, AssignmentFileSource)):
        if normalized_value(definition, candidate.value) != candidate.value:
            raise CliFailure(
                "invalid_guide_artifact",
                f"candidate value is not normalized: {choice.value}",
                2,
            )
        return
    if isinstance(candidate.source, CatalogDefaultSource):
        expected_default = default_candidate(definition, catalog.schema_version)
        if expected_default != candidate:
            raise CliFailure(
                "invalid_guide_artifact",
                f"catalog default does not match immutable catalog 1: {choice.value}",
                2,
            )
        return
    raise CliFailure(
        "invalid_guide_artifact",
        f"candidate source is not supported by the initialize slice: {choice.value}",
        2,
    )


def validate_guide_integrity(guide: ProjectGuide, catalog: SupportCatalog) -> None:
    for choice, entry in guide.project_choices.items():
        validate_candidate_integrity(choice, entry.candidate, catalog)
    if guide.approval is not None and guide.approval.revision != guide.revision():
        raise CliFailure(
            "invalid_guide_artifact",
            "Guide Approval does not confirm the current Guide Revision",
            2,
        )


def guide_view(guide: ProjectGuide) -> JsonObject:
    effective_choices: JsonObject = {}
    for choice, entry in guide.project_choices.items():
        candidate = entry.candidate
        effective_choices[choice.value] = {
            "candidate_ids": [candidate.identity],
            "source": candidate.source.to_json(),
            "value": candidate.value.to_json(),
        }
    revision = guide.revision()
    state = "approved" if guide.approval is not None else "draft"
    return {
        "assignment_manifest_identity": guide.assignment_manifest.identity(),
        "blockers": [],
        "effective_choices": effective_choices,
        "revision": revision,
        "state": state,
    }
