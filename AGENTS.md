# Python Application Builder agent instructions

These instructions apply to the entire repository.

## Required reading

Before changing Python code, tests, dependencies, quality configuration, or CI,
read and follow [CONTRIBUTING.md](CONTRIBUTING.md) and
[docs/engineering.md](docs/engineering.md) in full. Use [CONTEXT.md](CONTEXT.md)
for the project's domain language. `docs/first.txt` is retained as historical
design input and is not an engineering authority.

## Quality gate first

Do not write production Python until the source-controlled quality gate has
been installed and its `prove` gate has passed. At present this repository has
no Python metadata, lockfile, command owner, or quality gate, so production code
is blocked until a dedicated quality-foundation change establishes them.

Every non-trivial implementation slice must pass `fast`. Milestones and merge
must pass `complete`. Changes to gate commands, configuration, checked scope, or
exceptions must also pass `prove`. Run every Python command through
`uv run --frozen --python 3.14`, and do not change `uv.lock` unless dependency
changes are explicitly in scope.

Passing tests alone never establishes completion. Before handoff, report the
commands and results, all approved exceptions, and every unresolved structural
concern. Never weaken a gate merely to make a change pass.

## Change discipline

- Preserve the Project Guide Resolver vocabulary and boundaries in
  `CONTEXT.md`.
- Prefer explicit domain-named code and visible side-effect boundaries.
- Do not add compatibility surfaces or fallbacks without a demonstrated
  external consumer and a removal condition.
- Test observable behavior rather than private topology.
- Keep `CHANGELOG.md` current for meaningful behavior or engineering-policy
  changes.
