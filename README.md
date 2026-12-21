# Storyforge

Short-form video platforms reward a recognisable formula: a hook in the first three seconds,
a question held open, a payoff near the end, captions that pop word by word, stock footage
that keeps moving. This project started from a simple observation about that pattern:
content with very little depth reliably holds attention, and it is surprisingly easy to
produce automatically.

The first version of this repository proved the point crudely. It turned a Reddit post into
a narrated video with screenshots and MoviePy
([output of the original version](https://github.com/mfr-vic/content-creator/assets/149529717/bdafbcd9-81b0-4d37-b8ec-3ce736fa7762)).
Storyforge is a full rewrite that makes the formula explicit. Every storytelling "rule" the
pipeline applies is written down as data, labelled by how much evidence supports it, checked
by code, and recorded in a manifest that explains why each video looks the way it does.

The result is two things at once: a working generator for vertical videos, and an audit of
how little of the short-form formula is backed by research.

## What it does

A topic goes through nine cached stages and comes out as one 1080x1920, 30 fps H.264/AAC
file that YouTube Shorts, Instagram Reels and TikTok all accept.

| # | Stage | What happens |
|---|---|---|
| 0 | prepare | topic and optional sources become a brief with checkable facts; research text is treated as untrusted |
| 1 | ideate | several directions and creativity operators generate an idea pool; ideas are scored for novelty and usefulness, then a template, emotional arc, tension mode and style card are chosen under a variation budget |
| 2 | script | a beat sheet is built from the template, and the narration is drafted against it |
| 3 | critique | deterministic rules, measured descriptors and sampled LLM judges check the script; it is revised or regenerated |
| 4 | voice | each line is synthesised (Kokoro-82M by default), silence-trimmed with exact word-time shifts, and loudness-normalised in two linear passes |
| 5 | visuals | a router picks stock video, stock photo, gameplay or a title card per shot and records the licence of every asset |
| 6 | verify | clip format, loudness, caption safe zone, hook timing, licences and similarity to recent scripts are checked before the final encode |
| 7 | assemble | scenes share one encoding so they join by stream copy; ASS captions are burned in by ffmpeg |
| 8 | publish | refuses to run without a human approval bound to the exact file hash; uploads to YouTube as private, writes manual checklists for TikTok and Instagram |

## What makes it different

- **The principles library is data, not prompt folklore.** `principles/*.yaml` holds 58 rules,
  each labelled **F** (study finding), **P** (proposed default) or **L** (practitioner lore),
  with a source and a check. Critique writes one result per rule. The library also records
  what the evidence does *not* support: narrative arc shape did not predict popularity, and
  no peer-reviewed study links hook wording, cut rate or caption style to retention. See
  [docs/explanation/evidence.md](docs/explanation/evidence.md).
- **The manifest explains the video.** `runs/<id>/manifest.json` records every decision
  (template, arc, style, idea, payoff), every LLM call with prompt hashes and cost, every
  external command, and the licence of every component used.
- **Content-addressed caching.** Each stage's cache key covers its input files, the config keys
  it reads, prompt template hashes, model ids, tool versions and the upstream keys. Rerunning
  is free, and changing one prompt invalidates exactly the stages that depend on it.
- **A licence gate.** `config/components.yaml` declares every model, tool, font and stock
  provider. A commercial run refuses any non-commercial or unverified component, and the gate
  runs again over the actual downloaded assets before assembly and before publishing.
- **Honest publishing.** AI disclosure is on by default, uploads go up as private, and nothing
  leaves the machine until `publish.dry_run` is turned off and a person has approved the file.

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/) (Python 3.12 is installed by uv). Rendering
also needs ffmpeg and ffprobe built with libass.

```bash
uv sync --locked --dev

# Offline: deterministic demo LLM and fake TTS, no keys, no network
uv run storyforge --llm fake --tts fake run "Why octopuses have three hearts" --until critique
uv run storyforge report <run-id>

# Full offline render with ffmpeg's test pattern instead of stock footage
uv run storyforge -c tests/fixtures/config_smoke.yaml run "Why octopuses have three hearts"
uv run storyforge approve <run-id>
uv run storyforge stage publish <run-id>      # dry run by default: writes upload.json only
```

For real output, set `ANTHROPIC_API_KEY` (and `PEXELS_API_KEY` or `PIXABAY_API_KEY` for stock
footage), install the narrator with `uv sync --extra tts-kokoro` plus `espeak-ng`, and run
without `--llm fake --tts fake`. Copy `.env.example` to `.env` to keep keys out of your shell
history. `uv run storyforge doctor` checks tools, keys and the licence gate.

## Repository map

| Path | Contents |
|---|---|
| `src/storyforge/stages/` | one module per stage |
| `src/storyforge/pipeline/` | the orchestrator, cache keys, run directory, manifest I/O |
| `src/storyforge/principles/` and `principles/` | rule evaluators and the YAML rules, templates, arcs, style cards, lexicons |
| `src/storyforge/llm/`, `prompts/` | provider layer (Anthropic, Ollama, demo, fixture) and versioned Jinja prompts |
| `src/storyforge/tts/`, `src/storyforge/media/` | narration and word alignment; ffmpeg command builders and ASS captions |
| `src/storyforge/adapters/`, `src/storyforge/publish/` | visual routes; disclosure, upload and checklists |
| `config/` | settings, component licence registry, licence overrides |
| `docs/` | tutorials, how-to guides, reference (one page per stage), explanations, ADRs |
| `tests/` | unit, golden (syrupy), property (Hypothesis) and end-to-end tests |

## Development

```bash
uv run pytest -m "not slow and not live"   # no network, no paid APIs
uv run pytest -m "slow and not live"       # needs ffmpeg with libass
uv run ruff check . && uv run ruff format --check . && uv run mypy src
uv run python -m storyforge.licence.gate
```

CI runs lint, type checks, schema drift, the fast and media test suites, REUSE and the
licence gate in both modes. Contributor and coding-agent rules are in [AGENTS.md](AGENTS.md).

## Status and limits

- Built and tested: stages 0 to 8 with the offline providers, the licence gate, caching,
  approval binding and dry-run publishing. Media stages are exercised in CI with ffmpeg.
- Written but not run against live services: the Anthropic provider, Kokoro narration, the
  Pexels and Pixabay adapters, and YouTube upload.
- Adapter boundaries only: the agent-skill routes (gbro-collage-broll, lemo-opuscar, onetake).
  They report themselves unavailable and the router falls through to the next route.
- The demo LLM exists to exercise the pipeline. Its scripts satisfy every rule and say
  nothing, which is rather the point of the project.

## Licence

MIT for the code (see [LICENSE](LICENSE)). The bundled Montserrat font is under the SIL Open
Font License 1.1 (`assets/fonts/OFL.txt`). Stock footage, music and voices you use carry
their own licences, which the gate records per asset.
