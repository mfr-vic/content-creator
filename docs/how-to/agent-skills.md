# How to implement an agent-skill route

Three visual routes, `gbro` (gbro-collage-broll), `opuscar` (lemo-opuscar) and `onetake`,
are adapter boundaries only. Listing them in `visuals.routes` is safe: each reports why it is
unavailable and the router falls through to the next route. This guide describes the
boundary and what an implementation must do. Read
[ADR 0006](../decisions/0006-agent-skill-isolation.md) and
[security](../explanation/security.md) first.

## The boundary

`src/storyforge/adapters/agents.py`, class `AgentSkillRoute`:

| Method | Now | Contract |
|---|---|---|
| `prepare(ctx)` | Returns a reason: non-commercial skill in a commercial run (onetake only), `claude` CLI not on `PATH`, `claude-agent-sdk` not installed (`uv sync --extra agent`), or "adapter boundary only in this version" | Return `None` when the environment is ready |
| `author(ctx, req)` | Raises `RouteUnavailableError` | The only LLM-dependent phase: run the headless agent, return `AgentJob(session_id, cost_usd, workdir)` |
| `collect(ctx, req, job)` | Raises `RouteUnavailableError` | Deterministic: re-render or verify by calling the skill's scripts directly, check the file with ffprobe, copy the MP4 into `05_visuals/assets/`, return `Fetched` |
| `fetch(ctx, req)` | Calls the three in order and adds `job.cost_usd` to `ctx.extra["agent_cost_usd"]`, which the orchestrator adds to `totals.agent_cost_usd` | Keep as is |

Each skill is in `config/components.yaml` with a pinned commit and licence. The gate
refuses `onetake` (PolyForm Noncommercial) in commercial runs, and the route refuses
itself as well.

## Steps to implement `author()` and `collect()`

1. Remove the "adapter boundary only" return from `prepare()` for that route, and check
   whatever else the skill needs (node, ffmpeg 7 for lemo-opuscar, an image source for
   gbro stills).
2. Create a fresh working folder per shot, outside the Storyforge Git repository. Set
   `runs_dir` outside the repository, or use a temporary folder and copy vetted outputs
   back. Copy the pinned skill into `<workdir>/.claude/skills/<skill>/`. Never use the
   skill's own clone as the working folder and never copy its `.claude/settings.json` or
   `.mcp.json`.
3. Call the Claude Agent SDK with:
   - `cwd=<workdir>`, `setting_sources=["project"]`, `skills=[<skill>]`;
   - minimal `allowed_tools`, `disallowed_tools=["WebFetch", "WebSearch"]`,
     `permission_mode="dontAsk"` (never `bypassPermissions`);
   - `max_turns`, `max_budget_usd=visuals.agent_budget_usd`, and an outer
     `asyncio.timeout(visuals.agent_timeout_s)`;
   - an explicit, minimal `env` and a dedicated `HOME`;
   - scoped Bash rules such as `Bash(ffmpeg *)` only with the Bash sandbox enabled and
     writes limited to the work folder.
   Check at the `init` message that the skill loaded. Record `total_cost_usd`, turns,
   session id and subtype.
4. In `collect()`, assume the agent may have exited 0 without a valid file. Check that the
   file exists, ffprobe parses it, and size, frame rate and duration are within tolerance.
   For gbro the spec gives 720x1280, 24 fps, about 5 s, no audio stream; assemble upscales
   with lanczos.
5. Run skills that drive a browser in a hardened container: `--cap-drop ALL`,
   `--security-opt no-new-privileges`, `--read-only`, `--network none` with a proxy that
   injects the API key.
6. Cache results by script-line hash in the cross-run cache, since agent renders are slow
   or paid.
7. Fill in the verify placeholders `collage.qa` and `onetake.continuity`.
8. Add the agent cost to the per-run budget check (`max_cost_usd` is currently checked only
   before LLM calls).

## Open items from the spec

| Skill | Open before implementing |
|---|---|
| gbro-collage-broll | Its default Google video model is shut down; the request body against `gemini-omni-1.1-flash`, price per second, quotas and Google's commercial terms for generated video are unverified; no image generator for stills outside Codex |
| lemo-opuscar | Portrait quality untested; 30 to 60 minutes of agent time per film; needs ffmpeg 7 or later |
| onetake | Non-commercial unless a Pro licence is recorded; its verifier probes at 1920x1080 |

The spec also notes that the sandbox settings JSON and the Python `SandboxSettings` type
were not read.
