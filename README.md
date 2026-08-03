# Python Application Builder

Python Application Builder is being designed to turn an explicit Assignment
into one authoritative Project Guide before generating application code. The
current repository contains the domain model and planning evidence; production
implementation has not started.

## Development status

The Python 3.14 quality foundation is installed and proven. Run
`./scripts/quality fast` during implementation, `./scripts/quality complete`
for milestones, and `./scripts/quality prove` after changing the gate or its
scope. The Project Guide Resolver itself is not implemented yet.

## Start here

- [CONTEXT.md](CONTEXT.md) defines the Project Guide Resolver's domain language.
- [CONTRIBUTING.md](CONTRIBUTING.md) defines the contributor workflow and the
  current readiness gate.
- [docs/engineering.md](docs/engineering.md) is the normative Python engineering
  standard.
- [docs/engineering-exceptions.md](docs/engineering-exceptions.md) records all
  approved deviations; there are currently none.
- [docs/first.txt](docs/first.txt) is retained as historical design input and is
  not an engineering authority.

Automated agents must also follow [AGENTS.md](AGENTS.md).
