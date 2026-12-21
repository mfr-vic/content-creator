# Storyforge: instructions for coding agents

Storyforge turns a topic into a narrated 1080x1920 short video through nine cached stages
(prepare, ideate, script, critique, voice, visuals, verify, assemble, publish). The manifest
in `runs/<id>/manifest.json` is the only state store and explains every creative choice. The
storytelling rules live in `principles/` as labelled data (F finding, P proposed, L lore).

## Commands

```bash
uv sync --locked --all-extras --dev          # or --dev only: no torch/kokoro
uv run pytest -m "not slow and not live"     # fast tests, no network, no media tools
uv run pytest -m "slow and not live"         # needs ffmpeg + ffprobe with libass
uv run ruff check . && uv run ruff format --check .
uv run mypy src
uv run storyforge schema --check             # exported JSON Schemas are current
uv run python -m storyforge.licence.gate     # licence gate for the current config
uv run storyforge --llm fake --tts fake run "Why octopuses have three hearts" --until critique
```

## Map

| Path | What |
|---|---|
| `src/storyforge/stages/` | one module per stage; `stages/__init__.py` lists them with their cache inputs |
| `src/storyforge/pipeline/` | orchestrator (`dag.py`), cache keys, run directory, manifest I/O |
| `src/storyforge/principles/` | rule loader and evaluators; YAML in `principles/` |
| `src/storyforge/llm/` | provider protocol, Anthropic, Ollama, demo and fixture providers, prompts |
| `src/storyforge/tts/`, `media/` | narration engines and alignment; ffmpeg builders, ASS captions |
| `src/storyforge/adapters/` | visual routes (stock, title card, gameplay, agent-skill boundaries) |
| `src/storyforge/publish/` | disclosure, YouTube upload, TikTok/Instagram checklists, metrics |
| `src/storyforge/licence/gate.py` | licence gate over `config/components.yaml` |
| `prompts/<stage>/<name>.v<N>.j2` | versioned prompts; never edit a released version |
| `docs/reference/stages/` | one page per stage: read it before changing that stage |

## Hard rules

- Never commit secrets and never read `.env`. Keys come from the environment or the keyring.
- Never call a paid API in tests. Tests use the demo or fixture LLM and fake TTS.
- All file writes go through `storyforge.proc.atomic.atomic_write_*` or `ctx.write*`.
- All subprocess calls go through `storyforge.proc.run.run_tool` (via `ctx.tool`).
- Every creative decision is recorded as a `Decision` with `ctx.decide`.
- The licence gate must pass; commercial mode must refuse non-commercial components.
- A prompt change means a new `.vN.j2` file; a stage output change means a `version` bump.
- Do not create `CLAUDE.local.md` without an `@AGENTS.md` import: it would stop this file loading.
