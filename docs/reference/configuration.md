# Configuration reference

Source of truth: `src/storyforge/settings.py`. The JSON Schema is exported to
`schemas/settings.schema.json`.

## Sources and precedence

Highest first:

1. Init arguments. The CLI passes `--llm`, `--tts` and `--commercial/--non-commercial`
   this way.
2. Environment variables with prefix `STORYFORGE_` and `__` between levels, for example
   `STORYFORGE_LLM__SCRIPT_MODEL=claude-sonnet-5-5` or `STORYFORGE_COMMERCIAL=true`.
3. `.env` in the working directory.
4. The YAML file: `config/storyforge.yaml`, or the file given with `-c/--config`. A
   missing file means no YAML layer.
5. The secrets directory source of pydantic-settings.
6. The defaults below.

Unknown top-level keys are ignored (`extra="ignore"`); unknown keys inside a group are
rejected (`extra="forbid"`).

The resolved settings, without secrets, are written to `runs/<id>/config.snapshot.yaml` and
hashed into `manifest.config_sha256`. Each stage's cache key includes only the keys that
stage reads; see the stage pages.

## Status column

| Value | Meaning |
|---|---|
| proposed | The spec or the code marks it as a design default with no cited source. Keep it in configuration and calibrate it. |
| open | The spec lists it as an open question with no figure (section 17). |
| fact | A platform or format value the spec cites, or a technical constant. |
| unread | Defined in `settings.py` but not read by any code in this version. |
| (blank) | An implementation choice. |

The spec states that all groups beyond `llm` and the top level are proposed (section 4).
The table marks the individual values the spec or the code calls proposed.

## Top level

| Key | Default | Status | Notes |
|---|---|---|---|
| `commercial` | `false` | | `true` makes the licence gate refuse non-commercial or unverified components. Fixed per run at creation. |
| `runs_dir` | `runs` | | Move it outside the repository if you enable agent skills ([security](../explanation/security.md)) |
| `max_parallel` | `2` | unread | |
| `max_cost_usd` | `2.0` | proposed | Per-run LLM spend guard, checked before every LLM call |
| `tool_timeout_s` | `900.0` | | Default timeout for every external tool run through `ctx.tool` |
| `principles_dir` | `principles` | | |
| `prompts_dir` | `prompts` | | |
| `components_file` | `config/components.yaml` | | Licence registry |
| `cas_dir` | `null` | | Cross-run cache; `null` means `platformdirs.user_cache_dir("storyforge")` |

## llm

| Key | Default | Status | Notes |
|---|---|---|---|
| `provider` | `anthropic` | | `anthropic`, `fake` (offline demo), `fixture` (recorded replies), `ollama` |
| `ideate_model` | `claude-sonnet-5-5` | proposed | Used by prepare and ideate |
| `script_model` | `claude-opus-5-5` | proposed | Used by script, and by critique for revisions |
| `critique_model` | `claude-haiku-5-5` | proposed | Judges |
| `arbitration_model` | `claude-opus-5-5` | unread | Optional arbitration pass in the spec, not implemented |
| `ideate_effort` | `medium` | proposed | |
| `script_effort` | `high` | proposed | |
| `critique_effort` | `medium` | proposed | |
| `effort` | `high` | unread | |
| `max_tokens` | `8000` | | Doubled once on a `max_tokens` stop |
| `refusal_fallback` | `true` | | Server-side refusal fallback beta for Opus 5.5 and Sonnet 5.5 ([ADR 0005](../decisions/0005-default-models-per-stage.md)) |
| `fixtures_dir` | `tests/fixtures/llm` | | Where the fixture provider reads and recording writes |
| `record` | `false` | | `true` writes each parsed reply as a fixture ([how-to](../how-to/record-llm-fixtures.md)) |
| `ollama_base_url` | `http://127.0.0.1:11434/v1` | | |

## tts

| Key | Default | Status | Notes |
|---|---|---|---|
| `engine` | `kokoro` | | `kokoro`, `voicestudio`, `fake` |
| `voice` | `af_heart` | | Kokoro voice id |
| `speed` | `1.0` | | |
| `lang_code` | `a` | | Kokoro language; native word times only for `a` and `b` |
| `pause_within_beat_ms` | `200` | proposed | Spec range 150 to 250 ms, "a convention with no source" |
| `pause_section_ms` | `500` | proposed | Spec range 400 to 600 ms |
| `trim_threshold_db` | `-50.0` | | Silence threshold for trimming |
| `aligner` | `native` | | `native`, `faster-whisper`, `ctc` (research only; fails) |
| `min_match_ratio` | `0.9` | proposed | Below this a line is re-synthesised once |

### tts.voicestudio

| Key | Default | Notes |
|---|---|---|
| `url` | `http://127.0.0.1:3900` | |
| `model` | `tts-1` | |
| `engine_component` | `voicestudio-omnivoice` | Registry id judged by the gate (CC-BY-NC) |
| `voice` | `default` | |
| `clone` | `false` | |
| `consent_ref` | `null` | Required when `clone` is true |

## visuals

| Key | Default | Status | Notes |
|---|---|---|---|
| `routes` | `[stock_video, stock_photo, title_card]` | proposed | Tried in order per shot; also `test`, `gameplay`, `gbro`, `opuscar`, `onetake` |
| `stock_video_providers` | `[pexels, pixabay]` | proposed | |
| `stock_photo_providers` | `[pexels, pixabay]` | proposed | |
| `gameplay_dir` | `null` | | Folder of clips with `.licence.yaml` sidecars |
| `max_download_mb` | `200` | | Per file |
| `max_source_duration_s` | `1800` | unread | |
| `search_cache_hours` | `24` | proposed | Spec adapter rule |
| `agent_budget_usd` | `2.0` | unread | For agent-skill routes, not implemented |
| `agent_timeout_s` | `3600` | unread | Same |
| `title_card_colors` | `[0x1d3557, 0x457b9d, 0xe63946, 0x2a9d8f]` | | |

## captions

| Key | Default | Status | Notes |
|---|---|---|---|
| `mode` | `engage` | proposed | `engage` (word by word) or `signal` (key terms only) |
| `max_words` | `3` | proposed | Spec: 2 to 5 word chunks |
| `max_chars` | `18` | | |
| `max_gap_s` | `0.6` | | A longer pause starts a new chunk |
| `font_name` | `Montserrat ExtraBold` | | |
| `font_file` | `assets/fonts/Montserrat-ExtraBold.ttf` | | OFL-1.1; part of the assemble cache key |
| `font_size` | `84` | | |
| `outline` | `6` | | |
| `shadow` | `2` | | |
| `y` | `1250` | proposed | Spec band about y 1150 to 1400 |
| `margin_x` | `120` | proposed | 840 px line width centred at x = 540 |
| `highlight_bgr` | `00E5FF` | | ASS colour of the active word |
| `pop` | `true` | | Short scale animation on the active word |

## safe_zone

In 1080x1920 coordinates. Proposed values from third-party estimates (spec section 11); no
platform publishes official figures.

| Key | Default |
|---|---|
| `top` | `260` |
| `bottom` | `1500` |
| `left` | `60` |
| `right` | `960` |

## audio

| Key | Default | Status | Notes |
|---|---|---|---|
| `target_lufs` | `-14.0` | proposed | The spec found no official loudness target for Shorts, Reels or TikTok |
| `true_peak_db` | `-1.5` | proposed | |
| `lra` | `11.0` | | |
| `tolerance_lu` | `1.0` | proposed | Verify and assemble fail outside it |
| `music_dir` | `null` | | Tracks with `.licence.yaml` sidecars ([how-to](../how-to/music.md)) |
| `music_gain_db` | `-15.0` | proposed | Spec: bed 12 to 18 dB below the voice |

## video

| Key | Default | Status | Notes |
|---|---|---|---|
| `width` | `1080` | fact | One master format for all three platforms |
| `height` | `1920` | fact | |
| `fps` | `30` | | |
| `crf` | `18` | | |
| `preset` | `slow` | | |
| `maxrate` | `12M` | | |
| `bufsize` | `24M` | | |
| `duration_tolerance_s` | `0.5` | | `final.mp4` against the narration |
| `max_duration_s` | `180.0` | fact | YouTube Shorts limit, spec section 11 |

## variation

| Key | Default | Status |
|---|---|---|
| `window` | `10` | proposed |
| `max_reuse` | `{style: 3, arc: 4, template: 3, hook_archetype: 3}` | proposed |

## ideate

| Key | Default | Status | Notes |
|---|---|---|---|
| `n_directions` | `8` | proposed | Spec: 8 to 12 |
| `ideas_per_direction` | `2` | proposed | |
| `novelty_min` | `0.25` | proposed | Against the default idea; calibrated for no embedder |
| `pool_min_distance` | `0.15` | proposed | |
| `min_pool` | `6` | proposed | |

## script

| Key | Default | Status | Notes |
|---|---|---|---|
| `words_per_minute` | `155.0` | open | The spec gives no figure |
| `duration_tolerance` | `0.25` | proposed | Fraction of the target duration |
| `default_audience` | `curious general audience, 18-45` | | |
| `default_platform` | `youtube_shorts` | | Also `tiktok`, `reels` |
| `default_duration_s` | `45.0` | | |

## critique

| Key | Default | Status | Notes |
|---|---|---|---|
| `max_rounds` | `2` | open | Revisions; up to `max_rounds + 1` evaluation rounds |
| `judge_samples` | `3` | proposed | |
| `hook_pass` | `7.0` | proposed | Fallback only: `params.pass` on `hook.rubric_total` in `principles/hooks.yaml` takes precedence |

## verify

| Key | Default | Status |
|---|---|---|
| `hook_window_s` | `3.0` | lore (the 3-second hook is practitioner lore) |
| `contiguity_s` | `0.5` | proposed |
| `similarity_window` | `10` | proposed |
| `similarity_max` | `0.6` | proposed |

## publish

| Key | Default | Status | Notes |
|---|---|---|---|
| `platforms` | `[youtube]` | | `youtube`, `tiktok`, `instagram` |
| `privacy` | `private` | | Any other value blocks the YouTube upload |
| `dry_run` | `true` | | Nothing leaves the machine until this is `false` |
| `disclosure_default` | `true` | proposed | |
| `category_id` | `"22"` | | Placeholder from memory in the spec; look it up with `videoCategories.list` |
| `max_uploads_per_day` | `3` | proposed | Real uploads across all runs in 24 hours |
| `oauth_client_file` | `null` | | OAuth client JSON for YouTube |

## Secrets

Secrets are `SecretStr` fields, excluded from the snapshot and the manifest. Each accepts
the conventional variable name or the `STORYFORGE_` form.

| Field | Variables | Read by |
|---|---|---|
| `anthropic_api_key` | `ANTHROPIC_API_KEY`, `STORYFORGE_ANTHROPIC_API_KEY` | Anthropic provider |
| `pexels_api_key` | `PEXELS_API_KEY`, `STORYFORGE_PEXELS_API_KEY` | stock routes |
| `pixabay_api_key` | `PIXABAY_API_KEY`, `STORYFORGE_PIXABAY_API_KEY` | stock routes |
| `gemini_api_key` | `GEMINI_API_KEY`, `STORYFORGE_GEMINI_API_KEY` | unread (gbro route not implemented) |
| `omnivoice_api_key` | `OMNIVOICE_API_KEY`, `STORYFORGE_OMNIVOICE_API_KEY` | VoiceStudio engine |

The YouTube OAuth token is not a setting; it is kept in the OS keyring
([YouTube upload](../how-to/youtube-upload.md)).

## Values in principles YAML

Some thresholds also appear as `check.params` in `principles/*.yaml`. Where both exist, the
code is not consistent: `hook.rubric_total` uses the YAML `pass` before
`critique.hook_pass`, while ideate uses `ideate.novelty_min` and
`ideate.pool_min_distance` and ignores the YAML `min` and `min_distance`. Change both when
you change one.
