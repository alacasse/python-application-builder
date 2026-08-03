# Contributing

This project treats quality as part of correctness. Tests are necessary, but a
change is incomplete when it leaves serious responsibility, coupling,
type-design, complexity, security, or maintainability problems unresolved.

The normative requirements are in [docs/engineering.md](docs/engineering.md).
Approved deviations, if any, are recorded in
[docs/engineering-exceptions.md](docs/engineering-exceptions.md). Read both
before working on Python code, tests, dependencies, tooling, or CI.

## Current readiness

The repository is currently documentation-only. It does not yet contain Python
project metadata, `uv.lock`, a quality command owner, or a proven quality gate.
That means production Python is not ready to be added.

The first implementation change must be a dedicated quality-foundation slice
that:

1. targets Python 3.14 in project metadata, local tooling, tests, and CI;
2. commits the exact dependency resolution in `uv.lock`;
3. installs the source-controlled Ruff, basedpyright, pytest, coverage, Bandit,
   and pip-audit configuration described by the engineering standard;
4. provides one repository command owner with `fast`, `complete`, and `prove`
   gates;
5. demonstrates that `prove` rejects every required negative fixture before
   any production Python is written; and
6. replaces the temporary readiness notices in `README.md`, `AGENTS.md`, and
   this file with the proven commands and current status.

Until that slice lands, do not substitute undocumented ad hoc commands and do
not claim the repository meets the gate.

## Development workflow

1. Define the intended behavior and the responsible module before editing.
2. Confirm that the quality gate is installed and that its checked scope covers
   every production and test code root.
3. Run Python commands with `uv run --frozen --python 3.14`.
4. Run `fast` after every non-trivial change and before handoff.
5. Run `complete` before a milestone or merge.
6. Run `prove` whenever gate commands, configuration, scope, or exceptions
   change.
7. Review all automatic-fix diffs. Never apply Ruff unsafe fixes automatically.
8. Report the exact commands and results, approved exceptions, and unresolved
   structural concerns in the handoff or pull request.

Do not modify `uv.lock` unless a dependency change is explicitly part of the
work. Do not add a suppression, ignore, warning downgrade, coverage exclusion,
security exception, or scope reduction unless it is narrowly approved and
recorded in the exception register.

Documentation-only work should run the repository's applicable documentation
checks once they exist. It must not be represented as proof that an absent
Python gate passes.
