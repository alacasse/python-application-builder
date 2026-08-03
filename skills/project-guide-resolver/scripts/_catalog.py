from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from _codec import typed_value
from _common import (
    CliFailure,
    JsonObject,
    array_member,
    object_member,
    require_exact_keys,
    strict_json_object,
)
from _models import (
    Candidate,
    CatalogChoice,
    CatalogDefault,
    CatalogDefaultSource,
    ChoiceEntry,
    ChoiceName,
    ComponentValue,
    InitializeOperation,
    SupportCatalog,
    TypedValue,
)
from packaging.specifiers import InvalidSpecifier, Specifier, SpecifierSet
from packaging.version import InvalidVersion, Version

ASSET_ROOT = Path(__file__).resolve().parent.parent / "assets"
WILDCARD_VERSION = re.compile(r"^(?P<prefix>(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*)\.\*$")


@dataclass(frozen=True)
class VersionBound:
    value: Version
    inclusive: bool


@dataclass(frozen=True)
class VersionInterval:
    lower: VersionBound
    upper: VersionBound


def load_catalog_json() -> JsonObject:
    path = ASSET_ROOT / "support-catalog.v1.json"
    try:
        parsed = cast(object, json.loads(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RuntimeError(f"cannot load immutable asset {path}: {error}") from error
    return strict_json_object(parsed, "support-catalog.v1.json")


def catalog_default(value: object, location: str) -> CatalogDefault | None:
    if value is None:
        return None
    raw = strict_json_object(value, location)
    require_exact_keys(raw, {"rationale", "value"}, location)
    rationale = raw.get("rationale")
    if not isinstance(rationale, str) or not rationale:
        raise RuntimeError(f"{location}.rationale must be a non-empty string")
    return CatalogDefault(
        value=typed_value(raw.get("value"), f"{location}.value"),
        rationale=rationale,
    )


def catalog_choice(name: ChoiceName, value: object) -> CatalogChoice:
    location = f"catalog.choices.{name.value}"
    raw = strict_json_object(value, location)
    require_exact_keys(
        raw,
        {"assignment_required", "default", "supported_values", "value_kind"},
        location,
    )
    supported_values = array_member(raw, "supported_values", location)
    if len(supported_values) != 1:
        raise RuntimeError(f"{location} must have exactly one supported value in v1")
    value_kind = raw.get("value_kind")
    assignment_required = raw.get("assignment_required")
    if not isinstance(value_kind, str) or not isinstance(assignment_required, bool):
        raise RuntimeError(f"{location} has invalid immutable metadata")
    return CatalogChoice(
        name=name,
        value_kind=value_kind,
        assignment_required=assignment_required,
        supported_value=typed_value(supported_values[0], f"{location}.supported_values[0]"),
        default=catalog_default(raw.get("default"), f"{location}.default"),
    )


def load_catalog() -> SupportCatalog:
    raw = load_catalog_json()
    schema_version = raw.get("schema_version")
    if not isinstance(schema_version, str):
        raise RuntimeError("catalog.schema_version must be a string")
    raw_choices = object_member(raw, "choices", "catalog")
    try:
        names = tuple(ChoiceName(name) for name in raw_choices)
    except ValueError as error:
        raise RuntimeError(f"immutable catalog has an unknown choice: {error}") from error
    if names != tuple(ChoiceName):
        raise RuntimeError("immutable catalog does not contain the fixed ordered v1 choice set")
    return SupportCatalog(
        schema_version=schema_version,
        choices={name: catalog_choice(name, raw_choices[name.value]) for name in names},
    )


def parsed_specifiers(constraint: str, choice: ChoiceName) -> tuple[Specifier, ...]:
    try:
        specifiers = tuple(SpecifierSet(constraint))
        for specifier in specifiers:
            version_text = specifier.version.removesuffix(".*")
            if Version(version_text).is_prerelease:
                raise CliFailure(
                    "malformed_request",
                    f"{choice.value} uses a prerelease constraint, which catalog 1 rejects",
                    2,
                )
    except (InvalidSpecifier, InvalidVersion) as error:
        raise CliFailure(
            "malformed_request",
            f"{choice.value} has an invalid PEP 440 version constraint",
            2,
        ) from error
    return specifiers


def release_version(epoch: int, release: tuple[int, ...]) -> Version:
    prefix = f"{epoch}!" if epoch else ""
    return Version(f"{prefix}{'.'.join(str(part) for part in release)}")


def wildcard_interval(version: str) -> VersionInterval | None:
    match = WILDCARD_VERSION.fullmatch(version)
    if match is None:
        return None
    lower = Version(match.group("prefix"))
    next_release = (*lower.release[:-1], lower.release[-1] + 1)
    upper = release_version(lower.epoch, next_release)
    return VersionInterval(VersionBound(lower, True), VersionBound(upper, False))


def compatible_interval(version: str) -> VersionInterval:
    lower = Version(version)
    prefix = lower.release[:-1]
    upper_release = (*prefix[:-1], prefix[-1] + 1)
    upper = release_version(lower.epoch, upper_release)
    return VersionInterval(VersionBound(lower, True), VersionBound(upper, False))


def clause_interval(specifier: Specifier) -> VersionInterval | tuple[str, VersionBound] | None:
    operator = specifier.operator
    if operator == "==":
        wildcard = wildcard_interval(specifier.version)
        if wildcard is not None:
            return wildcard
        exact = Version(specifier.version)
        return VersionInterval(VersionBound(exact, True), VersionBound(exact, True))
    if operator == "~=":
        return compatible_interval(specifier.version)
    version = Version(specifier.version)
    if operator in {">", ">="}:
        return "lower", VersionBound(version, operator == ">=")
    if operator in {"<", "<="}:
        return "upper", VersionBound(version, operator == "<=")
    return None


def collect_clause(
    lower_bounds: list[VersionBound],
    upper_bounds: list[VersionBound],
    clause: VersionInterval | tuple[str, VersionBound],
) -> None:
    if isinstance(clause, VersionInterval):
        lower_bounds.append(clause.lower)
        upper_bounds.append(clause.upper)
    elif clause[0] == "lower":
        lower_bounds.append(clause[1])
    else:
        upper_bounds.append(clause[1])


def strongest_bounds(
    lower_bounds: list[VersionBound],
    upper_bounds: list[VersionBound],
) -> tuple[VersionBound | None, VersionBound | None]:
    lower = max(lower_bounds, key=lambda bound: (bound.value, not bound.inclusive), default=None)
    upper = min(upper_bounds, key=lambda bound: (bound.value, bound.inclusive), default=None)
    return lower, upper


def complete_interval(
    lower: VersionBound | None,
    upper: VersionBound | None,
    constraint: str,
) -> VersionInterval | None:
    if lower is None or upper is None:
        return None
    if lower.value > upper.value:
        return None
    if lower.value == upper.value:
        if not (lower.inclusive and upper.inclusive):
            return None
        if not SpecifierSet(constraint).contains(lower.value, prereleases=True):
            return None
    return VersionInterval(lower=lower, upper=upper)


def interval_is_contained(candidate: VersionInterval, supported: VersionInterval) -> bool:
    return lower_is_contained(candidate.lower, supported.lower) and upper_is_contained(
        candidate.upper, supported.upper
    )


def intervals_connect(left: VersionInterval, right: VersionInterval) -> bool:
    return right.lower.value < left.upper.value or (
        right.lower.value == left.upper.value and (left.upper.inclusive or right.lower.inclusive)
    )


def merge_intervals(intervals: tuple[VersionInterval, ...]) -> tuple[VersionInterval, ...]:
    merged: list[VersionInterval] = []
    for interval in sorted(intervals, key=lambda item: item.lower.value):
        if not merged or not intervals_connect(merged[-1], interval):
            merged.append(interval)
            continue
        previous = merged[-1]
        upper = max(
            (previous.upper, interval.upper),
            key=lambda bound: (bound.value, bound.inclusive),
        )
        merged[-1] = VersionInterval(previous.lower, upper)
    return tuple(merged)


def exclusion_interval(specifier: Specifier) -> VersionInterval:
    wildcard = wildcard_interval(specifier.version)
    if wildcard is not None:
        return wildcard
    exact = Version(specifier.version)
    bound = VersionBound(exact, True)
    return VersionInterval(bound, bound)


def exclusions_cover(
    candidate: VersionInterval,
    specifiers: tuple[Specifier, ...],
) -> bool:
    excluded_intervals = tuple(
        exclusion_interval(specifier) for specifier in specifiers if specifier.operator == "!="
    )
    return any(
        interval_is_contained(candidate, exclusion)
        for exclusion in merge_intervals(excluded_intervals)
    )


def version_interval(constraint: str, choice: ChoiceName) -> VersionInterval | None:
    lower_bounds: list[VersionBound] = []
    upper_bounds: list[VersionBound] = []
    specifiers = parsed_specifiers(constraint, choice)
    for specifier in specifiers:
        if specifier.operator == "!=":
            continue
        clause = clause_interval(specifier)
        if clause is None:
            return None
        collect_clause(lower_bounds, upper_bounds, clause)
    lower, upper = strongest_bounds(lower_bounds, upper_bounds)
    candidate = complete_interval(lower, upper, constraint)
    if candidate is None or exclusions_cover(candidate, specifiers):
        return None
    return candidate


def lower_is_contained(candidate: VersionBound, supported: VersionBound) -> bool:
    return candidate.value > supported.value or (
        candidate.value == supported.value and (supported.inclusive or not candidate.inclusive)
    )


def upper_is_contained(candidate: VersionBound, supported: VersionBound) -> bool:
    return candidate.value < supported.value or (
        candidate.value == supported.value and (supported.inclusive or not candidate.inclusive)
    )


def version_constraint_is_contained(
    candidate_constraint: str,
    supported_constraint: str,
    choice: ChoiceName,
) -> bool:
    candidate = version_interval(candidate_constraint, choice)
    supported = version_interval(supported_constraint, choice)
    return (
        candidate is not None
        and supported is not None
        and interval_is_contained(candidate, supported)
    )


def normalized_value(
    choice: CatalogChoice,
    supplied: TypedValue,
) -> TypedValue:
    supported = choice.supported_value
    if not isinstance(supplied, ComponentValue) or not isinstance(supported, ComponentValue):
        if supplied != supported:
            raise CliFailure(
                "malformed_request",
                f"{choice.name.value} is not supported by catalog 1",
                2,
            )
        return supplied
    if supplied.name != supported.name:
        raise CliFailure(
            "malformed_request", f"{choice.name.value} is not supported by catalog 1", 2
        )
    if supplied.version is None:
        return supported
    if supported.version is not None and version_constraint_is_contained(
        supplied.version,
        supported.version,
        choice.name,
    ):
        return supplied
    raise CliFailure("malformed_request", f"{choice.name.value} is not supported by catalog 1", 2)


def default_candidate(choice: CatalogChoice, schema_version: str) -> Candidate | None:
    if choice.default is None:
        return None
    source = CatalogDefaultSource(
        evidence=choice.default.rationale,
        choice=choice.name,
        schema_version=schema_version,
    )
    value = normalized_value(choice, choice.default.value)
    return Candidate.create(choice.name, value, source)


def build_project_choices(
    operation: InitializeOperation,
    catalog: SupportCatalog,
) -> dict[ChoiceName, ChoiceEntry]:
    choices: dict[ChoiceName, ChoiceEntry] = {}
    for name, definition in catalog.choices.items():
        supplied = operation.candidates.get(name)
        if supplied is not None:
            value = normalized_value(definition, supplied.value)
            selected = Candidate.create(name, value, supplied.source)
        else:
            selected = default_candidate(definition, catalog.schema_version)
            if selected is None:
                raise CliFailure(
                    "malformed_request",
                    f"initialize requires Assignment evidence for {name.value}",
                    2,
                )
        choices[name] = ChoiceEntry(candidate=selected)
    return choices
