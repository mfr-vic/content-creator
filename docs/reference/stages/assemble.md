# Stage 7: assemble

Module: `src/storyforge/stages/assemble.py`; command builders in
`src/storyforge/media/ffmpeg.py`, captions in `src/storyforge/media/ass.py`. Run folder:
`07_assemble/`.

## Purpose

Encode one scene per shot, join them, build captions, optionally mix music, and write
`final.mp4` in one final pass that burns the captions and muxes the audio.

## Inputs

`03_critique/script.json` (or the draft), `04_voice/timings.json`, `04_voice/voice.wav`,
`05_visuals/shots.json`, the assets under `05_visuals/assets/`, the caption font
(`captions.font_file`, default `assets/fonts/Montserrat-ExtraBold.ttf`), and tracks in
`audio.music_dir` if set.

## Outputs

| File | Content |
|---|---|
| `final.mp4` | H.264 High 4.2 `yuv420p`, AAC 192 kb/s 48 kHz stereo, `+faststart` |
| `subtitles.ass` | Burned captions in the configured mode |
| `subtitles.srt` | Full captions for accessibility, both modes |
| `cmd.json` | Every argv run in this stage, with its log path |

Intermediate files (`scenes/`, `video.mp4`, `concat.txt`, `mix.wav`, `fonts/`) are deleted
before the stage commits.

## Configuration keys

The whole `video` group (1080x1920, 30 fps, `crf` 18, `preset` slow, `maxrate` 12M,
`bufsize` 24M, `duration_tolerance_s` 0.5, `max_duration_s` 180), the whole `audio` group,
the whole `captions` group, `visuals.title_card_colors`.

## Algorithm

1. Fail with exit 5 if `ffmpeg` or `ffprobe` is missing.
2. Scene lengths are whole frames: shot boundaries are rounded to frames and each scene is
   the difference, so the joined video does not drift from the narration.
3. Encode each scene video-only with the shared encoder options (`enc_v`): stock video,
   gameplay, collage and agent renders are cover-fitted (scale up with lanczos,
   centre-crop); stills get a slow zoom; `test` uses `testsrc2`; title cards are a moving
   two-colour gradient.
4. Join with the concat demuxer and stream copy. This is valid because every scene shares
   `enc_v`.
5. Write `subtitles.ass` and `subtitles.srt` from the timings. `engage` mode: chunks of up
   to `max_words` words or `max_chars` characters, split at gaps over `max_gap_s`, one
   event per word with the active word highlighted (`highlight_bgr`, optional pop).
   `signal` mode: only each line's `on_screen_text`.
6. Copy the font into `fonts/`; fail if it is missing.
7. Music: if `audio.music_dir` holds tracks with a `<track>.licence.yaml` sidecar, pick one
   by the SHA-256 of the run id. In a commercial run a track without
   `commercial_use: true` is not used. The music is looped, lowered by `music_gain_db`
   (-15 dB, proposed), and ducked under the voice with a sidechain compressor (voice as the
   sidechain); the mix gets two-pass loudnorm. Unlike voice, this stage does not check that
   pass 2 was `linear`. Without music the already normalised `voice.wav` is used.
8. Final pass: `ass=subtitles.ass:fontsdir=fonts`, map video and audio, `-shortest`.
9. Post-conditions with ffprobe: size, fps, `h264`, `yuv420p`, `aac`, one audio stream,
   duration within `duration_tolerance_s` of the narration, at most `max_duration_s`; and
   `ebur128` integrated loudness within `tolerance_lu` of the target.

The orchestrator reruns the licence gate, including the assets, before this stage.

## Cache-key components

Code version `1`; `03_critique/script.json`, `04_voice/timings.json`,
`04_voice/voice.wav`, `05_visuals/shots.json`; the caption font file; the config keys above
plus `commercial`; tool versions of `ffmpeg` and `ffprobe`; upstream `critique`, `voice`,
`visuals` and `verify` keys and output hashes.

Music files are not in the key; only the `audio.music_dir` path is.

## External tools and timeouts

All ffmpeg calls go through `ctx.tool` with `tool_timeout_s` (900 s) and process-group
kill: one per scene (`scene-S001`...), `concat`, optionally `duck`, `loudnorm1`,
`loudnorm2`, then `final` and `ebur128`. ffprobe has a 60 s timeout. ffmpeg failures are
not retried. ffmpeg must be built with libass for the `ass` filter.

## Decisions recorded

| Id | decided_by | principle_refs |
|---|---|---|
| `assemble.music` | `rule` (only when music is used) | none |
| `assemble.output` | `rule` | `mm.signal_sparse` |

The stage also sets `totals.output_duration_s` in the manifest.

## Failure modes

| Condition | Result |
|---|---|
| ffmpeg or ffprobe missing | `ToolMissingError`, exit 5 |
| Licence gate refuses before the stage | exit 3 |
| Caption font missing | `StageFailedError`, exit 1 |
| ffmpeg exits non-zero or times out | `StageFailedError` with the stderr log path, exit 1 |
| Post-condition fails | `StageFailedError` listing the problems, exit 1 |

Music tracks without a sidecar are skipped with a warning.

## Tests

- `tests/golden/test_media_builders.py::test_scene_builders`,
  `test_audio_and_final_builders`, `test_ass_engage_and_signal` (syrupy snapshots in
  `tests/golden/__snapshots__/`).
- `tests/unit/test_timing.py::test_chunks_partition_words`.
- `tests/integration/test_e2e.py::test_full_run_to_publish_dry_run` probes `final.mp4`
  (slow, needs ffmpeg with libass). Rendered video is never hashed in tests.

## Acceptance criteria

- `final.mp4` passes the ffprobe and loudness post-conditions.
- Captions render in the bundled font.
- `cmd.json` lists every command used.
