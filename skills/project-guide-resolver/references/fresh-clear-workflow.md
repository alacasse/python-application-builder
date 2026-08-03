# Fresh clear Assignment workflow

Use this workflow only when `.bootstrap/project-guide.json` is absent and the Assignment contains unambiguous evidence for all three v1 anchors. The helper accepts JSON from a UTF-8 file or standard input and emits exactly one JSON value on stdout.

## Invoke the helper

From any directory, run the helper by absolute path:

```text
uv run --frozen --python 3.14 --script <skill-root>/scripts/project_guide.py inspect --request <file-or->
uv run --frozen --python 3.14 --script <skill-root>/scripts/project_guide.py apply --request <file-or->
```

Use an isolated temporary request file or `-` for standard input. Do not place orchestration files in the target project.

## Inspect envelope

```json
{
  "project_root": "/absolute/target/project",
  "assignment": {
    "request": "exact user request",
    "files": ["explicit-relative-file.md", "/explicit/absolute/file.txt"]
  }
}
```

Relative files resolve from `project_root`. The response supplies the immutable manifest, its identity, exact request/file contents for interpretation, and the fixed artifact classification. Source paths in candidates must use the normalized paths returned in the snapshot.

## Candidate representation

Use zero-based Unicode code-point offsets. `start` is inclusive and `end` is exclusive. The excerpt must equal the exact text at that span.

Request evidence:

```json
{
  "value": {"kind": "component", "name": "fastapi"},
  "source": {
    "kind": "assignment_request",
    "evidence": "FastAPI",
    "locator": {"start": 9, "end": 16}
  }
}
```

File evidence adds the normalized `path` to its locator. Use `literal` values for `http_json_api` and `process_memory`. Omit the FastAPI version when the Assignment does not state one; the helper normalizes it to the immutable catalog range. The machine-readable catalog, not this reference, owns all other values, ranges, defaults, and rationales.

## Initialize envelope

Reuse the exact inspect envelope and add:

```json
{
  "operation": {
    "type": "initialize",
    "assignment_manifest_identity": "sha256:<inspect identity>",
    "observed_artifact_identity": "absent",
    "candidates": {
      "application_interface": [{"value": {}, "source": {}}],
      "web_framework": [{"value": {}, "source": {}}],
      "persistence": [{"value": {}, "source": {}}]
    }
  }
}
```

Include any other explicit, unambiguous Assignment candidate rather than allowing a default to cover it. Supply exactly one candidate per included choice. The helper adds documented defaults only for choices with no Assignment candidate, validates every locator and value, re-reads the Assignment immediately before publication, and atomically publishes without replacement.

## Review

After applying, inspect again and report all entries in `guide.effective_choices`. For Assignment sources, show the exact excerpt and locator. For catalog defaults, show the returned rationale. Finish with the empty blocker list and exact `guide.revision`, then state that no Guide Approval exists.
