---
paths:
  - "src/storyforge/stages/**"
  - "src/storyforge/pipeline/**"
---
# Stages and the orchestrator

- Read `docs/reference/stages/<stage>.md` before changing a stage.
- A stage writes only through its `StageContext` (`ctx.write*`, `ctx.out`), into its temporary
  folder; the orchestrator commits it with `os.replace`.
- Anything a stage reads must be in its `StageSpec` (config keys, prompts, inputs, tools), or
  the cache will serve stale output. Bump `version` when a code change alters output.
- Record every creative choice with `ctx.decide(...)` and cite rule ids in `principle_refs`.
- External tools go through `ctx.tool(...)`; raise `ToolMissingError` when one is absent.
