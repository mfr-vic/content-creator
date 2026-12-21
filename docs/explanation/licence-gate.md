# The licence gate

A finished short combines many third-party parts: a language model, a voice model, a
phonemiser, stock footage, a font, Python packages. One part with the wrong licence can make
the whole video unusable for a monetised channel. The gate makes that check explicit and
repeatable. The decision record is [ADR 0007](../decisions/0007-licence-gate-semantics.md).

## The registry

`config/components.yaml` lists every component the configuration can select. Each entry has:

| Field | Meaning |
|---|---|
| `kind` | `llm`, `tts`, `aligner`, `phonemiser`, `stock`, `font`, `route` and so on |
| `licence` | The licence as written by its owner |
| `commercial_use` | Whether that licence allows commercial use |
| `source` | Where the licence was read |
| `pinned_commit` | For code taken from a repository |
| `verified_on` | The date a person checked the licence, or `null` |

Unknown fields are rejected. A licence of `""`, `unknown`, `per-model` or `uploader-label`
counts as unknown.

## Which components are judged

`enabled_components` in `src/storyforge/licence/gate.py` derives the list from the resolved
settings, not from what a run happens to touch:

- the LLM provider (`anthropic-api`, `fake-llm` for demo and fixture, `ollama-local`);
- the TTS engine, with `espeak-ng` for Kokoro and the selected engine for VoiceStudio;
- the aligner, when the engine needs one (VoiceStudio, or a Kokoro language other than
  English) and `tts.aligner` is not `native`;
- each visual route, expanded to its providers or components (`gbro` adds `gemini-omni`);
- the `montserrat` font, always.

## The rules

| Situation | Commercial mode | Non-commercial mode |
|---|---|---|
| Component not in the registry | Refuse | Refuse |
| `commercial_use: false` | Refuse | Warn |
| `verified_on: null` | Refuse | Warn |
| Unknown licence | Refuse | Warn |
| Asset with `commercial_use: false` | Refuse | Warn |

Warnings are recorded in the manifest. The component map (id to licence) is stored in
`manifest.components` for later audit.

## When it runs

1. At the start of every pipeline execution (`Pipeline.run`, used by `run` and `resume`),
   over the configuration. `storyforge doctor` also reports the result.
2. Before `assemble` and before `publish`, over the configuration and over every asset in
   `05_visuals/assets.json`. An asset is judged by its own `commercial_use` flag and, when
   it names a `component`, by that component's registry entry.
3. In CI, as `uv run python -m storyforge.licence.gate`.

A refusal raises `GateRefusedError` and the CLI exits 3. Nothing is cached around the gate,
so editing the registry takes effect on the next command.

## Why the default configuration cannot run commercially

`anthropic-api` has `verified_on: null` in the shipped registry, because no person has
recorded a review of the provider's commercial terms for this project. With `commercial:
true` and the Anthropic provider the gate therefore refuses. This is deliberate: the
registry should only claim what someone has checked. To run commercially, read the terms,
then set `verified_on` to the date you did so.

## Python packages

With `--pip-licenses <file>` the CLI form also reads `pip-licenses --format=json` output:

- A licence matching the allowlist pattern passes. The pattern accepts MIT, BSD, Apache,
  ISC, PSF, MPL, Unlicense, CC0, Zlib, HPND, 0BSD, LGPL, Historical Permission and Public
  Domain.
- `overrides` in `config/licence_overrides.yaml` replace a package's reported licence, for
  packages with empty or misleading metadata.
- `dev_only` in the same file lists development tools that are never imported by storyforge
  or shipped with a video. They are reported as warnings and not judged.
- Empty or `UNKNOWN` metadata is an error in both modes; add an override.
- Anything else is an error in commercial mode and a warning otherwise.

LGPL is on the allowlist because the packages are used as unmodified, dynamically imported
libraries. That is a project judgement, not legal advice.

## What the gate does not cover

- Music files in `assemble.music_dir` are not listed in `assets.json` and are not judged.
  See [how-to/music](../how-to/music.md).
- Model weights are covered only through their registry entry, such as `kokoro-82m`. The
  gate does not inspect downloaded files.
- Platform rules (YouTube altered-content disclosure, TikTok and Instagram AI labels) are
  handled by the publish stage, not the gate.
- A licence can change after `verified_on`. Re-verify entries when you update a component.
