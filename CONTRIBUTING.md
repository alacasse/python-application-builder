# Contributing

This project treats quality as part of correctness. Tests are necessary, but a
change is incomplete when it leaves serious responsibility, coupling,
type-design, complexity, security, or maintainability problems unresolved.

The normative requirements are in [docs/engineering.md](docs/engineering.md).
Approved deviations, if any, are recorded in
[docs/engineering-exceptions.md](docs/engineering-exceptions.md). Read both
before working on Python code, tests, dependencies, tooling, or CI.

## Quality commands

The quality foundation targets Python 3.14, commits exact dependency resolution
in `uv.lock`, and uses one command owner locally and in CI:

```bash
./scripts/quality fast
./scripts/quality complete
./scripts/quality prove
```

`fast` runs the check-only Ruff formatter and linter, strict basedpyright,
Bandit, and non-behavioral tests. `complete` adds independent statement and
branch coverage gates, behavioral tests, the full applicable suite, and strict
dependency audit. `prove` first runs `complete`, then demonstrates that every
protected negative fixture is rejected for the intended reason.

The initial `prove` run passed before production Python was added. Checks with
no applicable production or test files reported that fact rather than claiming
synthetic coverage.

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
