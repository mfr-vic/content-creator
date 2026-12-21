# Storyforge documentation

Storyforge turns a topic into a narrated 1080x1920 short through nine cached stages. These
pages follow the Diátaxis layout. Where the code and the specification differ, the page
says "Deviation from the spec". The code is the source of truth.

## Tutorials

| Page | What you will do |
|---|---|
| [First run](tutorials/first-run.md) | Install, run the offline demo pipeline, inspect the manifest |

## How-to guides

| Page | Task |
|---|---|
| [Stock footage](how-to/stock-footage.md) | Use Pexels and Pixabay keys and the search cache |
| [YouTube upload](how-to/youtube-upload.md) | Set up OAuth, approve, upload as private |
| [Agent skills](how-to/agent-skills.md) | The gbro, opuscar and onetake boundaries |
| [Gameplay clips](how-to/gameplay-clips.md) | Use your own gameplay footage |
| [Record LLM fixtures](how-to/record-llm-fixtures.md) | Record and replay LLM calls for tests |
| [Kokoro](how-to/kokoro.md) | Install the local Kokoro TTS engine |
| [Music](how-to/music.md) | Add a background music bed |

## Reference

| Page | Content |
|---|---|
| [CLI](reference/cli.md) | Commands, options, exit codes |
| [Configuration](reference/configuration.md) | Every setting, its default and its environment variable |
| [prepare](reference/stages/prepare.md) | Topic and sources to a brief |
| [ideate](reference/stages/ideate.md) | Candidate ideas, scoring, structure choice |
| [script](reference/stages/script.md) | Beats and narration |
| [critique](reference/stages/critique.md) | Rule checks and LLM judges |
| [voice](reference/stages/voice.md) | Narration audio and word timings |
| [visuals](reference/stages/visuals.md) | Shot plan and assets |
| [verify](reference/stages/verify.md) | Pre-assembly checks |
| [assemble](reference/stages/assemble.md) | Captions, mix, final render |
| [publish](reference/stages/publish.md) | Disclosure, metadata, upload |

## Explanation

| Page | Topic |
|---|---|
| [Why Storyforge](explanation/why-storyforge.md) | The problem and the design choices |
| [Evidence](explanation/evidence.md) | What the research does and does not support |
| [Caching and the manifest](explanation/caching-and-manifest.md) | Cache keys, run layout, what is recorded |
| [Licence gate](explanation/licence-gate.md) | Component registry and gate rules |
| [Security](explanation/security.md) | Secrets, redaction, untrusted text, paths |

## Decisions

| ADR | Title |
|---|---|
| [0001](decisions/0001-python-3-12-and-uv.md) | Python 3.12 and uv |
| [0002](decisions/0002-hand-written-stage-dag.md) | Hand-written stage DAG |
| [0003](decisions/0003-manifest-as-single-source-of-truth.md) | Manifest as single source of truth |
| [0004](decisions/0004-replay-based-reproducibility.md) | Replay-based reproducibility |
| [0005](decisions/0005-default-models-per-stage.md) | Default models per stage |
| [0006](decisions/0006-agent-skill-isolation.md) | Agent-skill isolation |
| [0007](decisions/0007-licence-gate-semantics.md) | Licence gate semantics |
| [0008](decisions/0008-windows-support-in-run-tool.md) | Windows support in run_tool |
| [0009](decisions/0009-manifest-schema-starts-at-v1.md) | Manifest schema starts at v1 |

## Known defects

Found while writing these pages; see the stage pages for detail.

- ffmpeg-based stages and the slow tests were not run while writing these docs, because
  ffmpeg was not installed on the machine used.

## Known gaps against the specification

Found while writing these pages; the stage pages give file and line references.

- `--force` reruns later stages only when the forced stage's outputs change, because
  upstream output hashes are part of each cache key.
- Some inputs are not in any cache key: run history (ideate variation window, verify
  `similarity.recent`), the TTS engine version at stage level, music files and stock
  search results.
- The cross-run cache uses flat `tts/`, `stock-search/` and `stock-files/` folders and
  always copies, instead of a `cas/<sha[:2]>/<sha>` store with hard links.
- ffmpeg writes final file names directly; only the stage temporary folder makes the
  output atomic.
- Retries (tenacity) cover the YouTube upload only, not LLM calls or stock downloads. The
  LLM client retries on `max_tokens` only.
- There is no Coverr adapter, although `coverr` is in the registry.
- Not implemented: the face-avoidance rule, a `--safe-zone-overlay` flag, an
  `approval.recorded` log event, a libass check in `doctor`, and codec/fps/pix_fmt checks
  in verify's `clip.format`.
- Music is not listed in the credits and is not checked by the licence gate.
- Unused settings: `max_parallel`, `llm.arbitration_model`, `llm.effort`,
  `visuals.max_source_duration_s`, `agent_budget_usd`, `agent_timeout_s` and
  `gemini_api_key`.
