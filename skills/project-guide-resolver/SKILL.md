---
name: project-guide-resolver
description: Create one evidence-backed Project Guide Draft from a fresh, clear Assignment. Use when a user asks to resolve an explicit Python application request into the fixed `.bootstrap/project-guide.json` handoff and the Assignment clearly states the HTTP JSON API, FastAPI, and process-memory anchors required by Supported Path v1.
---

# Project Guide Resolver

Produce one review-ready, unapproved Draft from only the user's exact request and the UTF-8 files they explicitly identify. Support only a fresh project with a clear Assignment in this version.

Read [references/fresh-clear-workflow.md](references/fresh-clear-workflow.md) before acting. Treat the versioned files in `assets/` as the only Project Guide Schema and Support Catalog authority.

## Resolve the Assignment

1. Resolve this skill's directory and invoke `scripts/project_guide.py` by its absolute path. Pass the target project root explicitly; never derive assets or the guide path from the current directory.
2. Submit the exact request and only explicitly identified files to `inspect`. Use only the returned Assignment snapshot for interpretation. Do not read other project files as evidence.
3. Continue only when `inspect` reports the artifact as `absent`. Explain and stop for every existing-artifact classification; rerun, recovery, and replacement belong to later resolver slices.
4. Examine every fixed Project Choice against the snapshot. Record a candidate only when an exact excerpt states or unambiguously entails its value. Preserve the exact excerpt and its half-open source span.
5. Require one supported Assignment candidate for `application_interface=http_json_api`, `web_framework=fastapi`, and `persistence=process_memory`. If an anchor is missing, ambiguous, conflicting, or unsupported, explain that this fresh-clear slice cannot continue and stop without writing. Do not ask a Material Question.
6. Submit typed `initialize` to `apply` with the manifest identity and observed `absent` identity returned by `inspect`. Never construct, patch, or write the Project Guide directly.
7. Re-run `inspect` from the same Assignment. Require a `draft` classification, no blockers, the same manifest identity, and no approval.
8. Present every Effective Choice, its Assignment evidence or catalog-default rationale, the blocker-free state, and the exact Guide Revision. State explicitly that the Draft is not approved and do not request or record approval.

## Fail Closed

- Treat exit `2` as a malformed or unsupported initialize request, `3` as an Assignment read or integrity failure, `4` as stale evidence or an artifact conflict, and `1` as an unexpected helper failure.
- Use stdout only as the structured JSON result. Surface stderr as factual diagnostics.
- Do not retry a changed Assignment or artifact as though it were the inspected state.
- Do not offer `read-approved`; downstream reads are not implemented in this slice.
- Do not design endpoints, resources, CRUD behavior, package layout, or application architecture.
