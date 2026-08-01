# Codex composition constraints for the Project Guide Resolver

_Evidence checked: 2026-08-01_

## Resolution

Design the resolver as **one public skill with a self-contained internal
library**, not as a public skill that calls private subskills. Put reusable
guidance and examples in `references/`, templates in `assets/`, and deterministic
operations in `scripts/`; use MCP tools only where the resolver needs live data
or controlled actions. A skill may instruct Codex to delegate bounded work to
subagents, but that is native agent orchestration rather than skill composition.

Current Codex documentation defines skill selection and instruction injection,
including programmatic injection by an App Server client, but does **not** define
a skill-to-skill call API or a way to mark a bundled skill private. Therefore,
the resolver must not depend on either behavior.

## Supported composition mechanisms

| Need | Current mechanism | Resolver consequence |
| --- | --- | --- |
| One user-facing workflow | A focused `SKILL.md` with a unique `name` and a precise `description`; Codex can select it implicitly or the user can invoke it explicitly. The full instructions load only after selection. | Make the resolver the only required public entry point, and make its description independently discoverable. |
| Reusable internal knowledge | Colocated `references/` for policies, schemas, examples, and background; `assets/` for templates or files to transform. `SKILL.md` tells Codex when to read them. | Split internal material by responsibility and reference it with paths relative to the skill. These files are library resources, not independently routed capabilities. |
| Deterministic internal behavior | Colocated `scripts/`, used when deterministic computation or file processing is warranted. | Give scripts narrow inputs, outputs, and failure behavior. Keep orchestration in `SKILL.md`; do not make script discovery depend on another installed skill. |
| Live data or controlled actions | An MCP server exposes tools; the skill supplies workflow and tool-ordering guidance. OpenAI skill metadata supports tool dependencies, not skill dependencies. | If the resolver later needs an external system, expose a small tool contract and declare it in `agents/openai.yaml`; do not encode it as a helper skill. |
| Parallel or specialized reasoning | Applicable skill instructions can request bounded subagent delegation, and Codex handles spawning and result collection. | Delegation may accelerate independent research or review, but the main resolver must own final synthesis and retain a single-agent path. |
| Installable distribution | A plugin packages one or more skills and optional MCP servers, hooks, and presentation assets. Standalone filesystem skills remain the local/repository authoring form. | Package the resolver as a plugin when distribution is needed, while keeping the resolver skill self-contained. Do not split internals into skills merely to obtain packaging. |
| External programmatic invocation | An App Server client can start a turn with text plus a `skill` input item so the server injects that skill's instructions. | This is a client-to-Codex invocation boundary, not a callable primitive available from inside `SKILL.md`. It does not justify nested skill calls. |

These mechanisms and boundaries are documented in OpenAI's guides for
[building skills](https://learn.chatgpt.com/docs/build-skills#how-chatgpt-and-codex-use-skills),
[plugin skill resources](https://developers.openai.com/plugins/build/skills#add-supporting-resources),
[plugin architecture](https://developers.openai.com/plugins/concepts/plugins),
[subagent triggering](https://learn.chatgpt.com/docs/agent-configuration/subagents#triggering-subagent-workflows), and
[App Server skill invocation](https://learn.chatgpt.com/docs/app-server#start-a-turn-invoke-a-skill).

## Discovery and exposure constraints

1. **Discovery is metadata-first and budgeted.** Codex initially exposes skill
   names, descriptions, and paths, then loads the selected `SKILL.md`. The
   initial skill list is capped at 2% of the model context window (or 8,000
   characters when unknown); descriptions can be shortened and skills can be
   omitted when the set is large. Internal correctness therefore cannot rely on
   a separate helper skill being visible to the model.
2. **Filesystem scope is contextual.** Codex discovers repository skills in
   `.agents/skills` from the current working directory through the repository
   root, plus user, administrator, and system locations. Same-named skills are
   not merged and can both appear in selectors. The resolver needs a stable,
   collision-resistant name and must not assume precedence among duplicates.
3. **A bundled skill is still exposed as a skill.** Installed plugins let users
   invoke the plugin or one of its bundled skills. The documented
   `allow_implicit_invocation: false` policy only prevents automatic matching;
   explicit invocation remains available. Product targeting (`CHAT`, `CODEX`)
   limits products, not public visibility within a supported product. Neither is
   a private-helper mechanism. The documented metadata schema has no `private`,
   `hidden`, or `internal` skill flag, and accepts only tool dependencies rather
   than skill dependencies.
4. **Installation and activation are session boundaries.** Bundled skills and
   tools become available in a new chat or CLI session after installation.
   Resolver behavior must not assume a just-installed dependency is already in
   the active context.
5. **Surfaces differ.** Standalone skills are documented for the desktop app,
   Codex CLI, and IDE extension. Plugins are available on supported Work,
   desktop, and CLI surfaces, but not the IDE extension. If IDE support matters,
   a plugin-only distribution is insufficient.

See [Build skills](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills),
[Use plugins](https://learn.chatgpt.com/docs/plugins),
[Package your plugin](https://developers.openai.com/plugins/build/plugins#plugin-structure),
[skill metadata constraints](https://developers.openai.com/plugins/deploy/submission-errors#skill-agent-metadata-errors), and
[Skill controls](https://learn.chatgpt.com/docs/enterprise/skills).

## Portability rules for the resolver

- Keep the portable core to the standard skill shape: `SKILL.md` plus
  self-contained supporting files. Treat `agents/openai.yaml`, plugin manifests,
  hooks, App Server inputs, and Codex subagent behavior as host-specific adapters.
- Resolve every internal file from the skill or plugin root. Plugin manifest and
  asset paths are relative, must remain inside the package, and should not depend
  on the author's home directory or repository layout.
- Prefer instructions for judgment and scripts only for deterministic work.
  Scripts still run under the host's sandbox, approval policy, available
  runtime, and filesystem permissions; failures must degrade to a clear error or
  an instruction-only path.
- Declare MCP requirements as tool dependencies, and handle missing setup or
  authorization explicitly. Installing a plugin does not grant connector or MCP
  access.
- Treat subagents as an optional execution strategy. They can be disabled or
  concurrency-limited, inherit permission constraints, and cost additional
  tokens. Correct resolver output must not require parallelism.
- Do not require a separately installed helper skill. If a future design elects
  to use one, it needs an explicit availability check, a user-visible dependency,
  and a fallback; it cannot be considered private.

## Bounded uncertainty

The reviewed OpenAI docs do not state that a running skill can invoke another
skill as a nested, private, programmatic operation. They document user/model
selection, instruction injection at turn start, reusable supporting files, tool
dependencies, and native subagent delegation. Writing `$helper` inside a
`SKILL.md` may be interpreted by a model as a request to locate another skill,
but no public contract found specifies resolution, call/return semantics,
isolation, failure behavior, or hidden exposure for that pattern. The safe design
position is therefore **unsupported until documented**, not “impossible.”

Likewise, the docs do not define precedence for duplicate skill names or promise
that every enabled skill survives initial-list truncation. Avoid both conditions
rather than depending on current observed behavior. Recheck these constraints
before implementation because plugin and multi-agent surfaces are evolving.
