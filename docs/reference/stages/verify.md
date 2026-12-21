# Stage 6: verify

Module: `src/storyforge/stages/verify.py`. Run folder: `06_verify/`.

## Purpose

Stop the run before the final encode if narration, a source clip, the caption layout or an
asset licence is wrong. Verify runs before [assemble](assemble.md) for this reason.

## Inputs

`03_critique/script.json` (or the draft), `02_script/beats.json`,
`04_voice/timings.json`, `04_voice/voice.wav`, `05_visuals/shots.json`, the files under
`05_visuals/assets/`, `config/components.yaml`, and the `script.json` of up to
`verify.similarity_window` earlier runs.

## Outputs

| File | Content |
|---|---|
| `report.json` | `VerifyReport`: list of checks (`id`, `label`, `blocking`, `status`, `detail`) and `passed` |

## Configuration keys

The whole `verify` group (`hook_window_s` 3.0, `contiguity_s` 0.5, `similarity_window` 10,
`similarity_max` 0.6), the whole `audio` group, the whole `captions` group, the whole
`safe_zone` group.

## Algorithm

Fail with exit 5 if `ffprobe` or `ffmpeg` is missing, then run these checks:

| Id | Label | Blocking | Method |
|---|---|---|---|
| `clip.format` | fact | yes | ffprobe parses every asset; it has a size; video and gameplay sources are long enough for their shot |
| `voice.format` | fact | yes | `voice.wav` is `pcm_s16le` at 48 kHz |
| `voice.loudness` | proposed | yes | `ebur128` integrated loudness within `audio.tolerance_lu` (1 LU) of `audio.target_lufs` |
| `mm.temporal_contiguity` | proposed | no | for stock shots whose query words are spoken in the shot's lines, the first such word starts within `contiguity_s` of the shot |
| `captions.safe_zone` | third-party | yes | the estimated caption band (from `captions.y`, `font_size`, `outline`, `margin_x`) lies inside `safe_zone` |
| `hook.first_3_seconds` | lore | no | the hook words start within `hook_window_s` and a shot carrying a hook line starts inside the window |
| `licence.assets` | rule | yes | the licence gate over every shot asset, in the run's commercial mode |
| `similarity.recent` | proposed | no | max cosine (`hashing-bow-512`) between this narration and recent scripts, against `similarity_max` |
| `cut.at_action_change` | proposed | no | counts cuts at beat boundaries and inside beats; always `pass` (descriptive) |
| `collage.qa` | fact | no | `skipped` when no collage shots exist |
| `onetake.continuity` | non-commercial tool | no | `skipped` when no onetake shots exist |

Non-blocking warnings and fails are added to the stage warnings, which `storyforge approve`
prints. The stage fails if any blocking check has status `fail`.

`clip.format` does not compare codec, frame rate or pixel format of source files; those
are normalised when assemble re-encodes each scene. Assemble checks its own output.

`collage.qa` and `onetake.continuity` are placeholders because the agent-skill routes are
boundaries only. With a collage or onetake shot present, nothing is reported for them.

## Cache-key components

Code version `1`; `03_critique/script.json`, `02_script/beats.json`,
`04_voice/timings.json`, `04_voice/voice.wav`, `05_visuals/shots.json`;
`config/components.yaml`; the config keys above plus `commercial`; tool versions of
`ffmpeg` and `ffprobe`; upstream `script`, `critique`, `voice` and `visuals` keys and output
hashes (the latter include every file under `05_visuals/assets/`).

Earlier runs used by `similarity.recent` are not in the key.

## External tools and timeouts

| Tool | Call | Timeout |
|---|---|---|
| ffprobe | one probe per asset and one for `voice.wav` | 60 s each |
| ffmpeg | `ebur128` on `voice.wav` | `tool_timeout_s` (900 s) |

## Decisions recorded

None. The result is `report.json` and the stage warnings.

## Failure modes

| Condition | Result |
|---|---|
| ffmpeg or ffprobe missing | `ToolMissingError`, exit 5 |
| Any blocking check fails | `StageFailedError` naming the checks and the report path, exit 1 |
| ffmpeg error | `StageFailedError` with the log path, exit 1 |

When a blocking check fails, the error points at `06_verify.failed/report.json`: the orchestrator keeps the stage folder of a failed stage as `NN_stage.failed/` for inspection (it is never cached and is replaced by the next attempt). The
check ids are also in the error message and the warnings are in the manifest.

## Tests

- `tests/golden/test_media_builders.py::test_default_caption_band_is_inside_safe_zone`.
- `tests/unit/test_licence_gate.py::test_asset_licences`.
- `tests/integration/test_e2e.py::test_full_run_to_publish_dry_run` asserts
  `report.json` has `passed: true` (marked `slow` and `integration`; needs ffmpeg).

## Acceptance criteria

- A wrong-format narration, an unreadable or too-short clip, a caption band outside the
  safe zone, or a non-commercial asset in a commercial run fails the stage.
- Lore and proposed checks never block, except `voice.loudness`, which is a configured
  target and blocks.
