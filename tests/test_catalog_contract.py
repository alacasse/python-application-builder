from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import cast

from test_manifest_cli import invoke_helper, response_json, write_request

SKILL_ROOT = Path(__file__).parents[1] / "skills" / "project-guide-resolver"
SCHEMA_PATH = SKILL_ROOT / "assets" / "project-guide-schema.v1.json"
CATALOG_PATH = SKILL_ROOT / "assets" / "support-catalog.v1.json"
HELPER_PATH = SKILL_ROOT / "scripts" / "project_guide.py"
HELPER_LOCK_PATH = HELPER_PATH.with_suffix(".py.lock")

CHOICE_NAMES = (
    "python_runtime",
    "application_interface",
    "web_framework",
    "application_server",
    "validation_library",
    "configuration_library",
    "dependency_manager",
    "persistence",
    "database",
    "orm",
    "migration_tool",
    "quality_profile",
    "test_framework",
    "http_test_client",
    "coverage_tool",
    "formatter",
    "linter",
    "type_checker",
    "application_execution",
    "test_execution",
    "deployment_packaging",
    "authentication",
    "external_http",
    "cache",
    "background_jobs",
    "message_broker",
    "logging",
    "metrics",
    "tracing",
    "error_reporting",
    "ci",
    "container_orchestrator",
    "deployment_platform",
    "secrets_source",
    "secrets_manager",
    "additional_components",
)

SUPPORTED_RANGES = {
    "basedpyright": ">=1.39.9,<1.40",
    "coverage": ">=7.15.2,<7.16",
    "fastapi": ">=0.139.2,<0.140",
    "httpx2": ">=2.7.0,<2.8",
    "pydantic": ">=2.13.4,<2.14",
    "pydantic-settings": ">=2.14.2,<2.15",
    "pytest": ">=9.1.1,<9.2",
    "ruff": ">=0.15.22,<0.16",
    "uv": ">=0.11.29,<0.12",
    "uvicorn": ">=0.52.0,<0.53",
}

ABSENT_CHOICES = {
    "authentication",
    "background_jobs",
    "cache",
    "container_orchestrator",
    "database",
    "deployment_platform",
    "error_reporting",
    "external_http",
    "message_broker",
    "metrics",
    "migration_tool",
    "orm",
    "secrets_manager",
    "tracing",
}


def load_json_object(path: Path) -> dict[str, object]:
    return cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))


def object_value(parent: dict[str, object], key: str) -> dict[str, object]:
    return cast(dict[str, object], parent[key])


def test_schema_freezes_the_v1_envelope_and_choice_names() -> None:
    schema = load_json_object(SCHEMA_PATH)

    assert schema["$id"] == "https://python-application-builder.dev/project-guide-schema/v1"
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["schema_version", "assignment_manifest", "project_choices"]
    properties = object_value(schema, "properties")
    assert set(properties) == {
        "assignment_manifest",
        "guide_approval",
        "project_choices",
        "schema_version",
    }
    project_choices = object_value(
        cast(dict[str, object], properties["project_choices"]),
        "properties",
    )
    assert tuple(project_choices) == CHOICE_NAMES
    choices_schema = cast(dict[str, object], properties["project_choices"])
    assert choices_schema["additionalProperties"] is False
    assert tuple(cast(list[object], choices_schema["required"])) == CHOICE_NAMES

    definitions = object_value(schema, "$defs")
    source = object_value(definitions, "source")
    variants = cast(list[object], source["oneOf"])
    kinds = [
        cast(dict[str, object], cast(dict[str, object], variant)["properties"])["kind"]
        for variant in variants
    ]
    assert kinds == [
        {"const": "assignment_request"},
        {"const": "assignment_file"},
        {"const": "user_answer"},
        {"const": "catalog_default"},
    ]


def test_catalog_freezes_choices_ranges_and_defaults() -> None:
    catalog = load_json_object(CATALOG_PATH)

    assert catalog["schema_version"] == "1"
    assert catalog["prereleases_supported"] is False
    assert catalog["supported_version_ranges"] == SUPPORTED_RANGES
    choices = object_value(catalog, "choices")
    assert tuple(choices) == CHOICE_NAMES
    assert {
        name
        for name, definition in choices.items()
        if cast(dict[str, object], definition)["assignment_required"] is True
    } == {"application_interface", "persistence", "web_framework"}

    for definition_value in choices.values():
        definition = cast(dict[str, object], definition_value)
        if definition["assignment_required"] is True:
            assert definition["default"] is None
        else:
            default = cast(dict[str, object], definition["default"])
            assert isinstance(default["rationale"], str)
            assert default["rationale"]

    for name in ABSENT_CHOICES:
        definition = cast(dict[str, object], choices[name])
        default = cast(dict[str, object], definition["default"])
        assert default["value"] == {"kind": "absence"}

    additional = cast(dict[str, object], choices["additional_components"])
    assert additional["supported_values"] == [{"items": [], "kind": "component_list"}]
    assert cast(dict[str, object], additional["default"])["value"] == {
        "items": [],
        "kind": "component_list",
    }


def test_catalog_contains_the_sole_supported_path_and_quality_profile() -> None:
    catalog = load_json_object(CATALOG_PATH)
    paths = cast(list[object], catalog["supported_paths"])
    assert len(paths) == 1
    supported_path = cast(dict[str, object], paths[0])
    assert supported_path["id"] == "fastapi-process-memory-v1"
    path_choices = cast(dict[str, object], supported_path["choices"])
    assert tuple(path_choices) == CHOICE_NAMES
    assert path_choices["application_interface"] == {"kind": "literal", "value": "http_json_api"}
    assert path_choices["persistence"] == {"kind": "literal", "value": "process_memory"}
    assert path_choices["web_framework"] == {
        "kind": "component",
        "name": "fastapi",
        "version": ">=0.139.2,<0.140",
    }
    profiles = object_value(catalog, "quality_profiles")
    assert profiles == {
        "strict-v1": {
            "branch_coverage_minimum": 90,
            "formatter": "ruff",
            "linter": "ruff",
            "statement_coverage_minimum": 90,
            "test_framework": "pytest",
            "type_checker": "basedpyright",
        }
    }


def test_helper_dependency_contract_is_exact_and_locked() -> None:
    helper = HELPER_PATH.read_text(encoding="utf-8")
    lock = tomllib.loads(HELPER_LOCK_PATH.read_text(encoding="utf-8"))

    assert '# requires-python = ">=3.14,<3.15"' in helper
    assert '# dependencies = ["jsonschema==4.26.0", "packaging==26.2"]' in helper
    assert lock["requires-python"] == ">=3.14, <3.15"
    manifest = cast(dict[str, object], lock["manifest"])
    assert manifest["requirements"] == [
        {"name": "jsonschema", "specifier": "==4.26.0"},
        {"name": "packaging", "specifier": "==26.2"},
    ]


def test_manifest_identity_uses_canonical_utf8_json(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    request_path = tmp_path / "request.json"
    write_request(request_path, project_root, "Build café\r\n", [])

    result = invoke_helper("inspect", request_path)

    assert result.returncode == 0, result.stderr
    body = response_json(result)
    assignment = cast(dict[str, object], body["assignment"])
    assert assignment["identity"] == (
        "sha256:3c665d4cafc2cc3455bac1d02a3443104853739ef5ed0362681a86a2e55793b5"
    )
