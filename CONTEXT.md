# Python Application Builder

This context describes how a requested Python application is turned into an authoritative set of project choices before any application files are generated.

## Language

**Assignment**:
The project request contained in the user's message and any files the user explicitly identifies as part of that request.
_Avoid_: Repository contents, inferred requirements, project context

**Assignment Manifest**:
An immutable record of the Assignment containing the user's request verbatim and each explicitly identified file's path and content digest.
_Avoid_: Input bundle, repository snapshot, source archive

**Material Question**:
A question whose answer would change the structure, dependencies, capabilities, or runtime behavior selected for the generated project.
_Avoid_: Preference question, configuration question, setup prompt

**Project Choice**:
A material project decision represented by a fixed name in a versioned Project Guide schema. Its schema-defined value may be scalar or structured; it preserves every candidate value with its Choice Source and records whether each candidate was incorporated or explicitly rejected by the normalized selection.
_Avoid_: Configuration key, arbitrary setting, option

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

**Supported Path**:
A combination of project choices that the current version of the Python Application Builder is able to generate. The first Supported Path is a FastAPI application with in-memory persistence.
_Avoid_: Preferred stack, suggested combination, future capability

**Unsupported Choice**:
A derived condition in which an active or selected Project Choice value does not belong to any current Supported Path. Explicitly rejected candidates remain visible as history but no longer block approval.
_Avoid_: Invalid preference, automatic fallback, ignored requirement

**Project Guide Resolver**:
The component that reads an assignment, resolves only the choices that materially affect the project, and produces a validated Project Guide.
_Avoid_: Decision skill, choice creator, project wizard

**Project Guide**:
The complete, authoritative record of the resolved project choices and requested behavior that later capabilities must follow without rereading the Assignment or making new project decisions.
_Avoid_: Decision file, configuration dump, scaffold settings

**Project Guide Schema**:
The versioned contract defining the Project Guide envelope and the required names and value shapes of its Project Choices. Supported values and combinations are defined separately by the Supported Paths.
_Avoid_: Configuration schema, generator settings, support matrix

**Guide Revision**:
The deterministic identity derived from a Project Guide's schema version, Assignment Manifest, and Project Choices. It excludes approval data and changes whenever authoritative guide content changes.
_Avoid_: Version number, edit counter, generation run

**Guide Approval**:
The user's explicit confirmation, after reviewing all Effective Choices and their sources, of one exact Guide Revision. Silence or ambiguous assent does not qualify, and the approval does not authorize a different or subsequently changed revision.
_Avoid_: Status flag, completion marker, blanket consent

**Invalid Guide Artifact**:
Data presented as a Project Guide that fails its schema or integrity rules. It has neither Draft nor Approved state and cannot authorize project generation.
_Avoid_: Draft Project Guide, incomplete guide, unsupported guide

**Draft Project Guide**:
A structurally valid Project Guide whose derived state shows that it has unanswered Material Questions, unresolved Choice Conflicts, Unsupported Choices, or no user approval matching its current contents. It cannot authorize project generation.
_Avoid_: Partial configuration, usable guide, best-effort guide

**Approved Project Guide**:
A Project Guide whose derived state shows that it has no unanswered Material Questions, unresolved Choice Conflicts, or Unsupported Choices and that the user has reviewed and confirmed its current contents. It can authorize later project generation.
_Avoid_: Valid file, completed questionnaire, generated configuration
