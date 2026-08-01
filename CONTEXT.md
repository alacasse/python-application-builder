# Python Application Builder

This context describes how a requested Python application is turned into an authoritative set of project choices before any application files are generated.

## Language

**Assignment**:
The project request contained in the user's message and any files the user explicitly identifies as part of that request.
_Avoid_: Repository contents, inferred requirements, project context

**Material Question**:
A question whose answer would change the structure, dependencies, capabilities, or runtime behavior selected for the generated project.
_Avoid_: Preference question, configuration question, setup prompt

**Choice Source**:
The origin of a resolved project choice: the Assignment, an explicit user answer, or a documented default. A default also carries the reason it was safe to use.
_Avoid_: Provenance metadata, audit field, decision owner

**Choice Conflict**:
A disagreement between project choices from different sources that must be shown to the user and explicitly resolved before the Project Guide can become usable.
_Avoid_: Automatic override, source precedence, merge result

**Supported Path**:
A combination of project choices that the current version of the Python Application Builder is able to generate. The first Supported Path is a FastAPI application with in-memory persistence.
_Avoid_: Preferred stack, suggested combination, future capability

**Unsupported Choice**:
A requested project choice that does not belong to any current Supported Path. It remains visible in a Draft Project Guide and cannot be silently replaced.
_Avoid_: Invalid preference, automatic fallback, ignored requirement

**Project Guide Resolver**:
The component that reads an assignment, resolves only the choices that materially affect the project, and produces a validated Project Guide.
_Avoid_: Decision skill, choice creator, project wizard

**Project Guide**:
The authoritative record of the resolved project choices that all later capabilities must follow without changing.
_Avoid_: Decision file, configuration dump, scaffold settings

**Draft Project Guide**:
A Project Guide that still contains unanswered Material Questions and therefore cannot authorize project generation.
_Avoid_: Partial configuration, usable guide, best-effort guide

**Approved Project Guide**:
A Project Guide with no unanswered Material Questions or Unsupported Choices that the user has reviewed and confirmed. It can authorize later project generation.
_Avoid_: Valid file, completed questionnaire, generated configuration
