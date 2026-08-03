from __future__ import annotations

from _common import (
    CliFailure,
    JsonObject,
    JsonValue,
    array_member,
    object_member,
    require_exact_keys,
    strict_json_object,
)
from _models import (
    AbsenceValue,
    AssignmentFileSource,
    AssignmentManifest,
    AssignmentRequestSource,
    AssignmentSnapshot,
    AssignmentSource,
    Candidate,
    CandidateInput,
    CatalogDefaultSource,
    ChoiceName,
    ChoiceSource,
    ComponentItem,
    ComponentListValue,
    ComponentValue,
    GuideApproval,
    LiteralValue,
    ManifestFile,
    TypedValue,
    UserAnswerSource,
)


def choice_name(value: str, location: str) -> ChoiceName:
    try:
        return ChoiceName(value)
    except ValueError as error:
        raise CliFailure("malformed_request", f"{location} is unknown: {value}", 2) from error


def nonempty_string(value: JsonValue, location: str) -> str:
    if not isinstance(value, str) or not value:
        raise CliFailure("malformed_request", f"{location} must be a non-empty string", 2)
    return value


def optional_string(value: JsonValue, location: str) -> str | None:
    if value is None:
        return None
    return nonempty_string(value, location)


def component_item(value: JsonValue, location: str) -> ComponentItem:
    item = strict_json_object(value, location)
    expected = {"name", "version"} if "version" in item else {"name"}
    require_exact_keys(item, expected, location)
    return ComponentItem(
        name=nonempty_string(item.get("name"), f"{location}.name"),
        version=optional_string(item.get("version"), f"{location}.version"),
    )


def typed_value(value: object, location: str) -> TypedValue:
    raw = strict_json_object(value, location)
    kind = raw.get("kind")
    if kind == "component":
        expected = {"kind", "name", "version"} if "version" in raw else {"kind", "name"}
        require_exact_keys(raw, expected, location)
        return ComponentValue(
            name=nonempty_string(raw.get("name"), f"{location}.name"),
            version=optional_string(raw.get("version"), f"{location}.version"),
        )
    if kind == "literal":
        require_exact_keys(raw, {"kind", "value"}, location)
        return LiteralValue(nonempty_string(raw.get("value"), f"{location}.value"))
    if kind == "absence":
        require_exact_keys(raw, {"kind"}, location)
        return AbsenceValue()
    if kind == "component_list":
        require_exact_keys(raw, {"items", "kind"}, location)
        items = array_member(raw, "items", location)
        return ComponentListValue(
            tuple(component_item(item, f"{location}.items[]") for item in items)
        )
    raise CliFailure("malformed_request", f"{location}.kind is not supported", 2)


def source_span(locator: JsonObject, location: str, text: str) -> tuple[int, int]:
    start = locator.get("start")
    end = locator.get("end")
    if isinstance(start, bool) or not isinstance(start, int):
        raise CliFailure("malformed_request", f"{location}.start must be an integer", 2)
    if isinstance(end, bool) or not isinstance(end, int):
        raise CliFailure("malformed_request", f"{location}.end must be an integer", 2)
    if start < 0 or end <= start or end > len(text):
        raise CliFailure(
            "malformed_request",
            f"{location} must identify a non-empty in-bounds span",
            2,
        )
    return start, end


def assignment_source(value: object, assignment: AssignmentSnapshot) -> AssignmentSource:
    source = strict_json_object(value, "candidate.source")
    evidence = nonempty_string(source.get("evidence"), "candidate.source.evidence")
    kind = source.get("kind")
    if kind == "assignment_request":
        require_exact_keys(source, {"evidence", "kind", "locator"}, "candidate.source")
        locator = object_member(source, "locator", "candidate.source")
        require_exact_keys(locator, {"end", "start"}, "candidate.source.locator")
        start, end = source_span(locator, "candidate.source.locator", assignment.source.request)
        if assignment.source.request[start:end] != evidence:
            raise CliFailure(
                "malformed_request",
                "candidate evidence does not match its Assignment request span",
                2,
            )
        return AssignmentRequestSource(evidence=evidence, start=start, end=end)
    if kind == "assignment_file":
        require_exact_keys(source, {"evidence", "kind", "locator"}, "candidate.source")
        locator = object_member(source, "locator", "candidate.source")
        require_exact_keys(locator, {"end", "path", "start"}, "candidate.source.locator")
        path = nonempty_string(locator.get("path"), "candidate.source.locator.path")
        identified = next((item for item in assignment.files if item.stored_path == path), None)
        if identified is None:
            raise CliFailure(
                "malformed_request",
                f"candidate source path is not in the Assignment Manifest: {path}",
                2,
            )
        start, end = source_span(locator, "candidate.source.locator", identified.content)
        if identified.content[start:end] != evidence:
            raise CliFailure(
                "malformed_request",
                "candidate evidence does not match its Assignment file span",
                2,
            )
        return AssignmentFileSource(evidence=evidence, path=path, start=start, end=end)
    raise CliFailure(
        "malformed_request",
        "initialize candidates require an Assignment request or file source",
        2,
    )


def candidate_input(value: JsonValue, assignment: AssignmentSnapshot) -> CandidateInput:
    raw = strict_json_object(value, "candidate")
    require_exact_keys(raw, {"source", "value"}, "candidate")
    return CandidateInput(
        value=typed_value(raw.get("value"), "candidate.value"),
        source=assignment_source(raw.get("source"), assignment),
    )


def choice_source(value: object, assignment: AssignmentSnapshot) -> ChoiceSource:
    source = strict_json_object(value, "candidate.source")
    kind = source.get("kind")
    if kind in {"assignment_request", "assignment_file"}:
        return assignment_source(source, assignment)
    evidence = nonempty_string(source.get("evidence"), "candidate.source.evidence")
    if kind == "catalog_default":
        require_exact_keys(source, {"evidence", "kind", "locator"}, "candidate.source")
        locator = object_member(source, "locator", "candidate.source")
        require_exact_keys(locator, {"choice", "schema_version"}, "candidate.source.locator")
        return CatalogDefaultSource(
            evidence=evidence,
            choice=choice_name(
                nonempty_string(locator.get("choice"), "candidate.source.locator.choice"),
                "candidate.source.locator.choice",
            ),
            schema_version=nonempty_string(
                locator.get("schema_version"),
                "candidate.source.locator.schema_version",
            ),
        )
    if kind == "user_answer":
        require_exact_keys(
            source,
            {"answer", "evidence", "kind", "locator"},
            "candidate.source",
        )
        answer = nonempty_string(source.get("answer"), "candidate.source.answer")
        locator = object_member(source, "locator", "candidate.source")
        require_exact_keys(locator, {"end", "start"}, "candidate.source.locator")
        start, end = source_span(locator, "candidate.source.locator", answer)
        if answer[start:end] != evidence:
            raise CliFailure(
                "malformed_request",
                "candidate evidence does not match its user answer span",
                2,
            )
        return UserAnswerSource(answer=answer, evidence=evidence, start=start, end=end)
    raise CliFailure("malformed_request", "candidate source kind is unsupported", 2)


def stored_candidate(
    value: JsonValue,
    choice: ChoiceName,
    assignment: AssignmentSnapshot,
) -> Candidate:
    raw = strict_json_object(value, f"guide.project_choices.{choice.value}.candidates[0]")
    require_exact_keys(
        raw,
        {"id", "source", "value"},
        f"guide.project_choices.{choice.value}.candidates[0]",
    )
    return Candidate(
        identity=nonempty_string(raw.get("id"), "candidate.id"),
        value=typed_value(raw.get("value"), "candidate.value"),
        source=choice_source(raw.get("source"), assignment),
    )


def assignment_manifest(value: object) -> AssignmentManifest:
    raw = strict_json_object(value, "guide.assignment_manifest")
    require_exact_keys(raw, {"files", "request"}, "guide.assignment_manifest")
    request = raw.get("request")
    if not isinstance(request, str):
        raise CliFailure(
            "malformed_request", "guide.assignment_manifest.request must be a string", 2
        )
    files: list[ManifestFile] = []
    for item in array_member(raw, "files", "guide.assignment_manifest"):
        record = strict_json_object(item, "guide.assignment_manifest.files[]")
        require_exact_keys(record, {"path", "sha256"}, "guide.assignment_manifest.files[]")
        files.append(
            ManifestFile(
                path=nonempty_string(record.get("path"), "manifest file path"),
                sha256=nonempty_string(record.get("sha256"), "manifest file sha256"),
            )
        )
    return AssignmentManifest(request=request, files=tuple(files))


def guide_approval(value: object) -> GuideApproval:
    raw = strict_json_object(value, "guide.guide_approval")
    require_exact_keys(
        raw,
        {"confirmation_evidence", "confirmed_at", "confirmed_by", "revision"},
        "guide.guide_approval",
    )
    return GuideApproval(
        revision=nonempty_string(raw.get("revision"), "guide.guide_approval.revision"),
        confirmed_by=nonempty_string(raw.get("confirmed_by"), "guide.guide_approval.confirmed_by"),
        confirmed_at=nonempty_string(raw.get("confirmed_at"), "guide.guide_approval.confirmed_at"),
        confirmation_evidence=nonempty_string(
            raw.get("confirmation_evidence"),
            "guide.guide_approval.confirmation_evidence",
        ),
    )
