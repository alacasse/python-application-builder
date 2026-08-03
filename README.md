# Python Application Builder

Python Application Builder turns an explicit Assignment into one authoritative
Project Guide before application generation begins. The first delivered slice
produces a review-ready Draft for the sole v1 Supported Path.

## Development status

The Python 3.14 quality foundation is installed and proven. Run
`./scripts/quality fast` during implementation, `./scripts/quality complete`
for milestones, and `./scripts/quality prove` after changing the gate or its
scope. The Project Guide Resolver's fresh-clear Draft path is implemented.

## Use the Project Guide Resolver

Invoke the public `project-guide-resolver` skill with an exact request and any
UTF-8 files that are explicitly part of that Assignment. Version 1 can proceed
only when the Assignment unambiguously supplies all three anchors: an HTTP JSON
API, FastAPI, and process-memory persistence.

The resolver snapshots only that request and those named files. It never treats
other repository contents as evidence. It writes exactly one artifact at:

```text
.bootstrap/project-guide.json
```

Safe publication requires POSIX directory-relative, no-follow filesystem
operations. The helper fails closed on platforms that cannot provide those
operations.

This slice supports only a fresh project with no existing Project Guide. A
missing, conflicting, ambiguous, or unsupported anchor fails without writing;
questioning, approval, reruns, recovery, replacement, and downstream approved
reads remain deferred. A successful run shows every Effective Choice and its
Assignment source or documented catalog-default rationale, an empty blocker
list, and the exact Guide Revision. The resulting Draft is not approved.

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
