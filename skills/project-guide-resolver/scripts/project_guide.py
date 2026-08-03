# /// script
# requires-python = ">=3.14,<3.15"
# dependencies = ["jsonschema==4.26.0", "packaging==26.2"]
# ///

from __future__ import annotations

import sys

from _application import apply, inspect
from _common import CliFailure, JsonObject, canonical_json


def run(arguments: list[str]) -> JsonObject:
    if len(arguments) != 3 or arguments[1] != "--request":
        raise CliFailure(
            "malformed_request",
            "usage: project_guide.py {inspect|apply} --request <file-or->",
            2,
        )
    if arguments[0] == "inspect":
        return inspect(arguments[2])
    if arguments[0] == "apply":
        return apply(arguments[2])
    raise CliFailure("malformed_request", f"unsupported command: {arguments[0]}", 2)


def emit(value: JsonObject) -> None:
    print(canonical_json(value).decode())


def main() -> int:
    try:
        emit(run(sys.argv[1:]))
    except CliFailure as error:
        emit({"error": {"code": error.code, "message": error.message}, "ok": False})
        print(f"{error.code}: {error.message}", file=sys.stderr)
        return error.exit_code
    except Exception as error:
        message = f"unexpected failure: {error}"
        emit({"error": {"code": "unexpected_failure", "message": message}, "ok": False})
        print(message, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
