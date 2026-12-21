# Stage 4: voice

Module: `src/storyforge/stages/voice.py`; engines in `src/storyforge/tts/`. Run folder:
`04_voice/`.

## Purpose

Synthesise the narration line by line, produce word timings that stay valid through
trimming, joining and loudness normalisation, and write one normalised narration file.

## Inputs

| Input | Use |
|---|---|
| `03_critique/script.json` (or `02_script/script.json` if absent) | Lines, voice, speed |
| `00_prepare/brief.json` | Target duration, for the duration warning |
| Cross-run TTS cache | `<cas_dir or user cache>/storyforge/tts/<key>.wav` and `.json` |

## Outputs

| File | Content |
|---|---|
| `L001.wav`, `L002.wav`, ... | Trimmed line audio, 24 kHz mono 16-bit |
| `timings.json` | List of `WordTiming`: `line_id`, `index`, `word`, `start_s`, `end_s` |
| `voice.wav` | Full narration after two-pass loudnorm, 48 kHz stereo `pcm_s16le` |

## Configuration keys

The whole `tts` group (engine, voice, speed, `lang_code`, `pause_within_beat_ms` 200,
`pause_section_ms` 500, `trim_threshold_db` -50, `aligner`, `min_match_ratio` 0.9,
`voicestudio`), the whole `audio` group, `script.duration_tolerance`. The pause lengths and
`min_match_ratio` are proposed values.

## Algorithm

1. Fail with exit 5 if `ffmpeg` is not on `PATH`.
2. For each line, look up the cross-run cache by SHA-256 of
   `(text, voice, speed, engine name, engine version, lang_code)`. On a miss, synthesise;
   resample to 24 kHz if the engine returns another rate; store WAV and word list.
3. Trim leading and trailing silence below `trim_threshold_db` (20 ms kept), and subtract
   the removed front duration from every native word time.
4. Time the display words:
   - engine timings present (Kokoro with `lang_code` `a` or `b`, the fake engine):
     reconcile them with the display words (`tts/align.py`);
   - otherwise `aligner: faster-whisper` transcribes the trimmed line and reconciles;
   - `aligner: ctc` fails (research-only weights, no adapter);
   - `aligner: native` with no engine timings uses a character-proportional estimate and
     warns.
5. If the match ratio is below `min_match_ratio`, re-synthesise the line once bypassing the
   cache, then fail.
6. Join lines with silence of known length: `pause_within_beat_ms` inside a beat,
   `pause_section_ms` at a beat change. Add the running offset to each word.
7. Check the invariants: starts non-decreasing, `start <= end`, no word past the audio end.
8. Run two-pass `loudnorm` (`audio.target_lufs` -14, `true_peak_db` -1.5, `lra` 11) on the
   joined narration. If pass 2 is not `linear`, warn.
9. Write `timings.json`; warn if the total is outside `script.duration_tolerance` of the
   target; record `voice.engine`.

## Cache-key components

Code version `1`; `03_critique/script.json` and `00_prepare/brief.json`; the config keys
above plus `commercial`; tool version: first line of `ffmpeg -version`; upstream `prepare`
and `critique` keys and output hashes. No prompts, no model.

The TTS package version is not in the stage key; it is in the per-line cache key.

## External tools and timeouts

| Tool | Call | Timeout |
|---|---|---|
| ffmpeg | `loudnorm1` (measure), `loudnorm2` (apply, `-ar 48000`) | `tool_timeout_s` (900 s), process group killed on expiry |
| Kokoro | in process | none |
| VoiceStudio | HTTP to `tts.voicestudio.url` | 660 s |
| faster-whisper | in process, `small` model on CPU | none |

Logs go to `logs/voice.ffmpeg.<label>.<n>.stderr.log`.

## Decisions recorded

| Id | decided_by | principle_refs |
|---|---|---|
| `voice.engine` | `config` | none |

`config` means the choice comes straight from settings rather than from a rule or a model.

## Failure modes

| Condition | Result |
|---|---|
| ffmpeg not on `PATH` | `ToolMissingError`, exit 5 |
| A line synthesises to silence | `StageFailedError`, exit 1 |
| Match ratio below threshold twice | `StageFailedError` naming the line, exit 1 |
| `aligner: ctc` with an engine that has no timings | `StageFailedError`, exit 1 |
| Timing invariants violated | `StageFailedError` with up to five problems, exit 1 |
| ffmpeg exits non-zero or times out | `ToolError` wrapped as `StageFailedError` with the log path, exit 1 |
| Kokoro not installed | `RuntimeError` naming `uv sync --extra tts-kokoro`, exit 1 |
| Cloned VoiceStudio voice without `consent_ref` | `VoiceRefusedError`, exit 1 |

## Tests

- `tests/unit/test_timing.py`: proportional timing, reconciliation of numbers and gaps,
  monotonic clamping, exact front offset after trimming, fake TTS word shift,
  `check_invariants`.
- `tests/golden/test_media_builders.py::test_audio_and_final_builders` snapshots the
  loudnorm command lines.
- `tests/integration/test_e2e.py::test_missing_ffmpeg_exits_5`.

## Acceptance criteria

- `timings.json` satisfies the three invariants.
- `voice.wav` is 48 kHz `pcm_s16le` (checked again by [verify](verify.md)).
- A repeated run with unchanged lines hits the cross-run cache for every line.
