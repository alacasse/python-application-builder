from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from typing import cast

type JsonValue = None | bool | int | float | str | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]


class CliFailure(Exception):
    def __init__(self, code: str, message: str, exit_code: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def canonical_json(value: JsonValue) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()


def sha256_identity(value: JsonValue) -> str:
    return f"sha256:{hashlib.sha256(canonical_json(value)).hexdigest()}"


def json_value(value: object, location: str) -> JsonValue:
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CliFailure("malformed_request", f"{location} must contain finite numbers", 2)
        return value
    if isinstance(value, list):
        items = cast(list[object], value)
        return [json_value(item, f"{location}[]") for item in items]
    if isinstance(value, dict):
        items = cast(dict[object, object], value)
        if not all(isinstance(key, str) for key in items):
            raise CliFailure("malformed_request", f"{location} keys must be strings", 2)
        return {
            cast(str, key): json_value(item, f"{location}.{key}") for key, item in items.items()
        }
    raise CliFailure("malformed_request", f"{location} contains an unsupported JSON value", 2)


def strict_json_object(value: object, location: str) -> JsonObject:
    converted = json_value(value, location)
    if not isinstance(converted, dict):
        raise CliFailure("malformed_request", f"{location} must be an object", 2)
    return converted


def object_member(parent: JsonObject, key: str, location: str) -> JsonObject:
    return strict_json_object(parent.get(key), f"{location}.{key}")


def array_member(parent: JsonObject, key: str, location: str) -> list[JsonValue]:
    value = parent.get(key)
    if not isinstance(value, list):
        raise CliFailure("malformed_request", f"{location}.{key} must be an array", 2)
    return value


def require_exact_keys(value: Mapping[str, object], expected: set[str], location: str) -> None:
    missing = sorted(expected - value.keys())
    unknown = sorted(value.keys() - expected)
    if missing:
        raise CliFailure(
            "malformed_request",
            f"{location} is missing required properties: {', '.join(missing)}",
            2,
        )
    if unknown:
        raise CliFailure(
            "malformed_request",
            f"{location} has unknown properties: {', '.join(unknown)}",
            2,
        )
