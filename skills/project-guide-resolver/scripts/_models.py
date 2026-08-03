from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from _common import JsonObject, JsonValue, sha256_identity


class ChoiceName(StrEnum):
    PYTHON_RUNTIME = "python_runtime"
    APPLICATION_INTERFACE = "application_interface"
    WEB_FRAMEWORK = "web_framework"
    APPLICATION_SERVER = "application_server"
    VALIDATION_LIBRARY = "validation_library"
    CONFIGURATION_LIBRARY = "configuration_library"
    DEPENDENCY_MANAGER = "dependency_manager"
    PERSISTENCE = "persistence"
    DATABASE = "database"
    ORM = "orm"
    MIGRATION_TOOL = "migration_tool"
    QUALITY_PROFILE = "quality_profile"
    TEST_FRAMEWORK = "test_framework"
    HTTP_TEST_CLIENT = "http_test_client"
    COVERAGE_TOOL = "coverage_tool"
    FORMATTER = "formatter"
    LINTER = "linter"
    TYPE_CHECKER = "type_checker"
    APPLICATION_EXECUTION = "application_execution"
    TEST_EXECUTION = "test_execution"
    DEPLOYMENT_PACKAGING = "deployment_packaging"
    AUTHENTICATION = "authentication"
    EXTERNAL_HTTP = "external_http"
    CACHE = "cache"
    BACKGROUND_JOBS = "background_jobs"
    MESSAGE_BROKER = "message_broker"
    LOGGING = "logging"
    METRICS = "metrics"
    TRACING = "tracing"
    ERROR_REPORTING = "error_reporting"
    CI = "ci"
    CONTAINER_ORCHESTRATOR = "container_orchestrator"
    DEPLOYMENT_PLATFORM = "deployment_platform"
    SECRETS_SOURCE = "secrets_source"
    SECRETS_MANAGER = "secrets_manager"
    ADDITIONAL_COMPONENTS = "additional_components"


@dataclass(frozen=True)
class AssignmentInput:
    project_root: Path
    request: str
    specified_files: tuple[str, ...]


@dataclass(frozen=True)
class ManifestFile:
    path: str
    sha256: str

    def to_json(self) -> JsonObject:
        return {"path": self.path, "sha256": self.sha256}


@dataclass(frozen=True)
class AssignmentManifest:
    request: str
    files: tuple[ManifestFile, ...]

    def to_json(self) -> JsonObject:
        return {
            "files": [manifest_file.to_json() for manifest_file in self.files],
            "request": self.request,
        }

    def identity(self) -> str:
        return sha256_identity(self.to_json())


@dataclass(frozen=True)
class IdentifiedFile:
    stored_path: str
    absolute_path: Path
    content: str
    sha256: str


@dataclass(frozen=True)
class AssignmentSnapshot:
    source: AssignmentInput
    files: tuple[IdentifiedFile, ...]

    @property
    def manifest(self) -> AssignmentManifest:
        return AssignmentManifest(
            request=self.source.request,
            files=tuple(
                ManifestFile(path=identified.stored_path, sha256=identified.sha256)
                for identified in self.files
            ),
        )

    def source_json(self) -> JsonObject:
        return {
            "files": [
                {"content": identified.content, "path": identified.stored_path}
                for identified in self.files
            ],
            "request": self.source.request,
        }


@dataclass(frozen=True)
class ComponentValue:
    name: str
    version: str | None = None

    def to_json(self) -> JsonObject:
        value: JsonObject = {"kind": "component", "name": self.name}
        if self.version is not None:
            value["version"] = self.version
        return value


@dataclass(frozen=True)
class LiteralValue:
    value: str

    def to_json(self) -> JsonObject:
        return {"kind": "literal", "value": self.value}


@dataclass(frozen=True)
class AbsenceValue:
    def to_json(self) -> JsonObject:
        return {"kind": "absence"}


@dataclass(frozen=True)
class ComponentItem:
    name: str
    version: str | None = None

    def to_json(self) -> JsonObject:
        item: JsonObject = {"name": self.name}
        if self.version is not None:
            item["version"] = self.version
        return item


@dataclass(frozen=True)
class ComponentListValue:
    items: tuple[ComponentItem, ...]

    def to_json(self) -> JsonObject:
        return {"items": [item.to_json() for item in self.items], "kind": "component_list"}


type TypedValue = ComponentValue | LiteralValue | AbsenceValue | ComponentListValue


@dataclass(frozen=True)
class AssignmentRequestSource:
    evidence: str
    start: int
    end: int

    def to_json(self) -> JsonObject:
        return {
            "evidence": self.evidence,
            "kind": "assignment_request",
            "locator": {"end": self.end, "start": self.start},
        }


@dataclass(frozen=True)
class AssignmentFileSource:
    evidence: str
    path: str
    start: int
    end: int

    def to_json(self) -> JsonObject:
        return {
            "evidence": self.evidence,
            "kind": "assignment_file",
            "locator": {"end": self.end, "path": self.path, "start": self.start},
        }


@dataclass(frozen=True)
class CatalogDefaultSource:
    evidence: str
    choice: ChoiceName
    schema_version: str

    def to_json(self) -> JsonObject:
        return {
            "evidence": self.evidence,
            "kind": "catalog_default",
            "locator": {"choice": self.choice.value, "schema_version": self.schema_version},
        }


@dataclass(frozen=True)
class UserAnswerSource:
    answer: str
    evidence: str
    start: int
    end: int

    def to_json(self) -> JsonObject:
        return {
            "answer": self.answer,
            "evidence": self.evidence,
            "kind": "user_answer",
            "locator": {"end": self.end, "start": self.start},
        }


type AssignmentSource = AssignmentRequestSource | AssignmentFileSource
type ChoiceSource = AssignmentSource | CatalogDefaultSource | UserAnswerSource


@dataclass(frozen=True)
class CandidateInput:
    value: TypedValue
    source: AssignmentSource


@dataclass(frozen=True)
class Candidate:
    identity: str
    value: TypedValue
    source: ChoiceSource

    @classmethod
    def create(
        cls,
        choice: ChoiceName,
        value: TypedValue,
        source: ChoiceSource,
    ) -> Candidate:
        identity_input: JsonObject = {
            "choice": choice.value,
            "source": source.to_json(),
            "value": value.to_json(),
        }
        return cls(identity=sha256_identity(identity_input), value=value, source=source)

    def to_json(self) -> JsonObject:
        return {
            "id": self.identity,
            "source": self.source.to_json(),
            "value": self.value.to_json(),
        }


@dataclass(frozen=True)
class ChoiceEntry:
    candidate: Candidate

    def to_json(self) -> JsonObject:
        return {"candidates": [self.candidate.to_json()]}


@dataclass(frozen=True)
class GuideApproval:
    revision: str
    confirmed_by: str
    confirmed_at: str
    confirmation_evidence: str

    def to_json(self) -> JsonObject:
        return {
            "confirmation_evidence": self.confirmation_evidence,
            "confirmed_at": self.confirmed_at,
            "confirmed_by": self.confirmed_by,
            "revision": self.revision,
        }


@dataclass(frozen=True)
class ProjectGuide:
    schema_version: str
    assignment_manifest: AssignmentManifest
    project_choices: dict[ChoiceName, ChoiceEntry]
    approval: GuideApproval | None = None

    def authoritative_json(self) -> JsonObject:
        return {
            "assignment_manifest": self.assignment_manifest.to_json(),
            "project_choices": {
                choice.value: entry.to_json() for choice, entry in self.project_choices.items()
            },
            "schema_version": self.schema_version,
        }

    def to_json(self) -> JsonObject:
        value = self.authoritative_json()
        if self.approval is not None:
            value["guide_approval"] = self.approval.to_json()
        return value

    def revision(self) -> str:
        return sha256_identity(self.authoritative_json())


@dataclass(frozen=True)
class CatalogDefault:
    value: TypedValue
    rationale: str


@dataclass(frozen=True)
class CatalogChoice:
    name: ChoiceName
    value_kind: str
    assignment_required: bool
    supported_value: TypedValue
    default: CatalogDefault | None


@dataclass(frozen=True)
class SupportCatalog:
    schema_version: str
    choices: dict[ChoiceName, CatalogChoice]


@dataclass(frozen=True)
class InitializeOperation:
    assignment_manifest_identity: str
    observed_artifact_identity: str
    candidates: dict[ChoiceName, CandidateInput]


@dataclass(frozen=True)
class InitializeGuard:
    assignment_manifest_identity: str
    observed_artifact_identity: str


@dataclass(frozen=True)
class CandidatePayload:
    value: JsonValue


@dataclass(frozen=True)
class ArtifactView:
    classification: str
    identity: str
    path: Path
    diagnostics: tuple[str, ...] = ()

    def to_json(self) -> JsonObject:
        value: JsonObject = {
            "classification": self.classification,
            "identity": self.identity,
            "path": self.path.as_posix(),
        }
        if self.diagnostics:
            value["diagnostics"] = list(self.diagnostics)
        return value
