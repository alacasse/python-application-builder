# Python Application Builder

This context describes how a requested Python application is turned into an
authoritative set of project choices before any application files are generated.
It owns domain language; [docs/engineering.md](docs/engineering.md) owns
repository engineering and quality requirements.

## Version 1 resolver policy

A fresh, clear Assignment must supply direct or unambiguous evidence for three
Supported Path anchors: `application_interface=http_json_api`,
`web_framework=fastapi`, and `persistence=process_memory`. The resolver must not
infer any of these anchors merely because version 1 has only one Supported
Path.

When the Assignment supplies no candidate for another fixed Project Choice,
the resolver records that choice's documented catalog default, including
explicit absences and empty `additional_components`. A default never overrides
Assignment evidence and remains visible with its rationale at final review.
The first implementation slice supports only blocker-free initialization when
no Project Guide exists; questioning, approval, and existing-guide lifecycle
behavior remain later slices.

## Language

**Assignment**:
The project request contained in the user's message and any files the user explicitly identifies as part of that request.
_Avoid_: Repository contents, inferred requirements, project context

**Assignment Manifest**:
An immutable record of the Assignment containing the user's request verbatim and each explicitly identified file's path and content digest.
_Avoid_: Input bundle, repository snapshot, source archive

**Assignment Match**:
Exact equality between the current Assignment Manifest and the one recorded by an existing Project Guide. Only an Assignment Match permits the resolver to resume that guide as the same resolution effort.
_Avoid_: Similar assignment, compatible assignment, partial match

**Guide Start-over**:
The user's explicit authorization to destructively replace an existing Project Guide with a fresh Draft for the current Assignment. It carries forward no candidates, resolutions, or approval from the replaced guide.
_Avoid_: Resume, merge, automatic reset

**Material Question**:
A question whose answer would change the documented technical stack, its required capabilities, or whether it fits a Supported Path. Questions about resources, endpoints, CRUD operations, and business behavior are outside the current resolver.
_Avoid_: Preference question, configuration question, setup prompt

**Project Choice**:
A material technical-stack decision represented by a fixed name in a versioned Project Guide schema. Its schema-defined value may be scalar or structured; it preserves every candidate value with its Choice Source and records whether each candidate was incorporated or explicitly rejected by the normalized selection.
_Avoid_: Configuration key, arbitrary setting, option

**Stack Component**:
A structured Project Choice value containing a selected technology name and, when applicable, a supported version constraint. Whether the selection was defaulted belongs to its Choice Source rather than its value.
_Avoid_: Dependency pin, default placeholder, installation instruction

**Explicit Absence**:
A sourced Project Choice value of `none` stating that a stack category intentionally has no component. It is complete and versionless, and it conflicts with any active non-`none` candidate for the same choice.
_Avoid_: Missing answer, omitted field, unanswered question

**Supported Version Range**:
The catalog-owned PEP 440 constraint admitted for a Python-distributed Stack Component in a Supported Path. A candidate constraint must be wholly contained by that range, and prereleases are unsupported unless the range explicitly includes them.
_Avoid_: Exact lock, latest version, overlapping range

**Support Catalog**:
The immutable snapshot of fixed Project Choices, allowed values, documented defaults, Supported Version Ranges, Supported Paths, and Quality Profiles identified by one Project Guide schema version. Changing any catalog entry requires a new schema version; an older guide continues to use its original snapshot.
_Avoid_: Live package registry, mutable defaults, latest-compatible stack

**Additional Components**:
The fixed Project Choice that preserves requested version-aware components that have no other schema category. Its version 1 default is an empty list, and any nonempty value is an Unsupported Choice until a later schema categorizes it.
_Avoid_: Arbitrary choice key, ignored dependency, extension field

**Candidate Value**:
A schema-typed interpretation of one Project Choice that is directly stated or unambiguously entailed by its source evidence. When the evidence supports multiple materially different interpretations, each remains a separate candidate until explicitly resolved.
_Avoid_: Likely intent, inferred preference, guessed choice

**Choice Source**:
The origin and evidence locator of a Candidate Value: the Assignment, an explicit user answer, or a documented default. A documented default may supply a missing Assignment choice only when it is explicitly safe for the current Supported Path, records why, and remains visible for final approval.
_Avoid_: Provenance metadata, audit field, decision owner

**Choice Conflict**:
A derived condition in which a Project Choice has incompatible active candidate values from different sources and no explicit selection resolving them. It must be shown to the user before the Project Guide can become usable.
_Avoid_: Automatic override, source precedence, merge result

**Effective Choice**:
The single supported value currently determined for a Project Choice from unambiguous Candidate Values or an explicit resolution. It may guide the remaining conversation without separate confirmation, but only Guide Approval confirms it.
_Avoid_: Approved choice, assumed preference, final answer

**Quality Profile**:
A stable, versioned bundle of code-quality expectations selected by a Project Guide and named for its stringency. Version 1 begins with `strict-v1`; later profiles receive distinct identifiers rather than changing an existing profile's meaning.
_Avoid_: Tool configuration, lint settings, test mode

**Supported Path**:
A versioned, complete combination of Project Choice values that the current Python Application Builder can approve. Version 1 has exactly one Supported Path, fixed to Python 3.14, FastAPI served by Uvicorn, Pydantic v2 validation, `pydantic-settings` configuration, process-local in-memory persistence without a database, ORM, or migration tool, `uv` dependency management, host application execution, host pytest execution through HTTPX2, Ruff formatting and linting, BasedPyright type checking, Docker deployment packaging, and the `strict-v1` Quality Profile; future capabilities may add new paths without changing what this path approves.
_Avoid_: Preferred stack, suggested combination, future capability

**Unsupported Choice**:
A derived condition in which an active or selected Project Choice value does not belong to any current Supported Path. Explicitly rejected candidates remain visible as history but no longer block approval.
_Avoid_: Invalid preference, automatic fallback, ignored requirement

**Unsupported Combination**:
A derived condition in which Project Choice values are individually supported but do not occur together in any Supported Path. It identifies every involved choice without mislabeling one component as independently unsupported.
_Avoid_: Unsupported Choice, dependency conflict, invalid component

**Project Guide Resolver**:
The component that reads an Assignment, resolves only its material technical-stack choices, and produces a validated Project Guide.
_Avoid_: Decision skill, choice creator, project wizard

**Resolver Acceptance Scenario**:
An end-to-end behavioral example that fixes an Assignment and existing-guide state, exercises the Project Guide Resolver, and asserts its observable interaction and resulting Project Guide state. It excludes helper calls and exact serialized fixtures except where their effects are observable at the resolver boundary.
_Avoid_: Helper test, JSON fixture, component test

**Project Guide**:
The complete, authoritative record of the resolved technical-stack choices and the sole generated artifact of the current Python Application Builder. Each project has one Project Guide, edited in place as Draft and Approved revisions; future capabilities may consume an Approved revision without rereading the Assignment or making new stack decisions.
_Avoid_: Decision file, configuration dump, scaffold settings

**Project Guide Schema**:
The versioned contract defining the Project Guide envelope and the required names and value shapes of its Project Choices. Its schema version also identifies the immutable Support Catalog used to interpret and validate those choices.
_Avoid_: Configuration schema, generator settings, support matrix

**Guide Revision**:
The deterministic identity derived from a Project Guide's schema version, Assignment Manifest, and Project Choices. It excludes approval data and changes whenever authoritative guide content changes.
_Avoid_: Version number, edit counter, generation run

**Guide Approval**:
The user's unambiguous positive confirmation, without requiring a fixed phrase, after reviewing all Effective Choices and their sources for one exact Guide Revision. Silence, uncertainty, or requests for more work do not qualify, and the approval does not authorize a different or subsequently changed revision.
_Avoid_: Status flag, completion marker, blanket consent

**Invalid Guide Artifact**:
Data presented as a Project Guide that fails its schema or integrity rules. It has neither Draft nor Approved state and cannot authorize project generation.
_Avoid_: Draft Project Guide, incomplete guide, unsupported guide

**Draft Project Guide**:
A structurally valid Project Guide whose derived state shows that it has unanswered Material Questions, unresolved Choice Conflicts, Unsupported Choices, Unsupported Combinations, or no user approval matching its current contents. It is edited in place until its current revision can be validated and approved, and it cannot authorize project generation.
_Avoid_: Partial configuration, usable guide, best-effort guide

**Approved Project Guide**:
A Project Guide whose derived state shows that it has no unanswered Material Questions, unresolved Choice Conflicts, Unsupported Choices, or Unsupported Combinations and that the user has reviewed and confirmed its current revision. It can authorize later project generation; editing its authoritative contents creates a new Draft revision of the same Project Guide.
_Avoid_: Valid file, completed questionnaire, generated configuration
