# 0006. Isolation level for agent skills

- Status: accepted (boundary only; no agent is run in this version)
- Date: 2026-12-21

## Context and Problem Statement

Three visual routes, gbro-collage-broll, lemo-opuscar and onetake, are agent skills:
folders of Markdown instructions and scripts that a coding agent reads and drives. A skill
is prompt text plus code that runs with the agent's permissions, and all three write
outside their working folder by default (spec section 9.3). How much isolation does
Storyforge require before it runs one, and what ships now?

## Considered Options

1. Run the skill with the developer's normal Claude Code configuration.
2. Run it through the Claude Agent SDK with restricted settings, tools and environment, in
   a per-shot working folder outside the repository.
3. Option 2 inside a hardened container.
4. Ship only the adapter boundary and defer execution.

## Decision Outcome

Chosen: option 4 for this version, with option 2 as the minimum and option 3 for skills
that run a browser, as conditions for implementing `author()`.

What exists (`src/storyforge/adapters/agents.py`, `gbro.py`, `opuscar.py`, `onetake.py`):

- Each route has `prepare()`, `author()` and `collect()`. `prepare()` returns why the route
  is unusable: non-commercial skill in a commercial run (onetake), no `claude` CLI on
  `PATH`, `claude-agent-sdk` not installed, or "adapter boundary only in this version". The
  router falls through to the next route.
- `author()` and `collect()` raise `RouteUnavailableError`.
- Each skill is in `config/components.yaml` with a pinned commit and its licence, so the
  gate already judges it.

Isolation required before `author()` is implemented (spec sections 9.3 and 13):

| Layer | Requirement |
|---|---|
| Working folder | Fresh per shot, holding only its inputs and a copied, pinned `.claude/skills/<skill>/`; outside the Storyforge Git repository |
| Settings | `setting_sources=["project"]`; never copy the skill repository's own `.claude/settings.json` or `.mcp.json` |
| Tools | `skills=[name]`, minimal `allowed_tools`, `disallowed_tools=["WebFetch", "WebSearch"]`, `permission_mode="dontAsk"`, `max_turns`, `max_budget_usd`, an outer wall-clock timeout; never `bypassPermissions` |
| Environment | Explicit `env`; no upload tokens in the parent process |
| Home | A dedicated `HOME` per job |
| Sandbox | Bash sandbox with writes limited to the work folder when Bash is needed |
| Container | For browser-driven skills: `--cap-drop ALL`, `--security-opt no-new-privileges`, `--read-only`, `--network none` with a key-injecting proxy |

## Consequences

- No agent runs, so no agent cost is incurred and `visuals.agent_budget_usd` and
  `visuals.agent_timeout_s` are not read.
- Choosing `gbro`, `opuscar` or `onetake` in `visuals.routes` is safe but has no effect
  beyond log lines; shots fall through to later routes.
- The `collage.qa` and `onetake.continuity` verify checks are placeholders.
- The spec states the sandbox settings JSON and the Python `SandboxSettings` type were not
  read; check them before implementing.
- See [agent skills how-to](../how-to/agent-skills.md) and
  [security](../explanation/security.md).
