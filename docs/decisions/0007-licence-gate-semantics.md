# 0007. Licence gate semantics

- Status: accepted
- Date: 2026-12-21

## Context and Problem Statement

Several components have licences that forbid commercial use (onetake, the default
VoiceStudio OmniVoice weights, the CTC aligner weights) or terms nobody has read yet. A
monetised channel must not use them, and a published video must be auditable later. What
exactly should the gate check, when, and what does "commercial" refuse?

## Considered Options

1. Documentation only: list the licences and trust the operator.
2. An allowlist of SPDX ids over package metadata.
3. A registry of every component with `commercial_use` and `verified_on`, judged against
   the resolved configuration and the actual assets, with an explicit commercial flag.

## Decision Outcome

Chosen: option 3, implemented in `src/storyforge/licence/gate.py` over
`config/components.yaml`.

Rules:

1. Every component the resolved configuration would use must be in the registry, in both
   modes. The set is derived from `llm.provider`, the TTS engine (Kokoro adds `espeak-ng`;
   VoiceStudio adds its engine component), a non-native aligner when one is needed, every
   visual route and its providers, and the `montserrat` font.
2. With `commercial: true`, a component is refused if `commercial_use` is false,
   `verified_on` is null, or the licence is empty, `unknown`, `per-model` or
   `uploader-label`.
3. With `commercial: false`, the same findings are warnings.
4. Every asset carries `licence` and `commercial_use`; the gate is rerun over the assets in
   verify and before assemble and publish.
5. The manifest stores `commercial` and the component-to-licence map.
6. The gate runs at CLI start, before assemble and before publish. Refusal exits 3.

`verified_on: null` means a person has not read the terms. It is never treated as cleared.

Python packages are checked separately from `pip-licenses --format=json`: licence text must
match a permissive allowlist; empty metadata is an error in both modes and needs an entry
in `overrides` of `config/licence_overrides.yaml`; packages in its `dev_only` list (now
`python-debian`, pulled in by the `reuse` linter) are reported as warnings and not judged.

## Consequences

- `anthropic-api` has `verified_on: null`, so every commercial run with the Anthropic
  provider is refused until someone reads the Anthropic commercial terms and sets the date.
  This is intended.
- `ollama-local` (`per-model`) and `gameplay-clips` (`uploader-label`) are refused in
  commercial mode by construction.
- The registry is a reading of licence files, not legal advice.
- A component's commercial status is decided by whoever edits `components.yaml`; review
  changes to that file like code.
- See [licence gate explanation](../explanation/licence-gate.md).
