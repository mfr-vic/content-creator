# Stage 5: visuals

Module: `src/storyforge/stages/visuals.py`; routes in `src/storyforge/adapters/`. Run
folder: `05_visuals/`.

## Purpose

Plan one shot per narration line, choose and fetch a source for each shot through an
ordered list of routes, check every downloaded file with ffprobe, and record the licence
of every asset. Scenes are rendered later, in [assemble](assemble.md).

## Inputs

| Input | Use |
|---|---|
| `03_critique/script.json` (or the draft) | Lines, `visual_intent` |
| `04_voice/timings.json` | First spoken word of each line |
| `04_voice/voice.wav` | Total duration |
| `config/components.yaml` | Licence and `commercial_use` per component |
| Stock APIs, `visuals.gameplay_dir` | Sources, depending on the routes |

## Outputs

| File | Content |
|---|---|
| `shots.json` | List of `Shot`: `id` (`S001`...), `line_ids`, `kind`, `start_s`, `end_s`, `asset`, `generator`, `source_in_s`, `query`, `params` |
| `credits.json` | `video_id`, `generated_at`, one entry per downloaded asset (provider, ids, URLs, creator, licence name and URL, `license_checked_at`, `commercial_use`, `search_query`, `in_s`, `out_s`, `sha256`), `description_credits` |
| `assets/` | Copies of the files used: `<provider>-<kind>-<id>.<ext>` or `gameplay-<clip>` |

## Configuration keys

The whole `visuals` group (`routes`, `stock_video_providers`, `stock_photo_providers`,
`gameplay_dir`, `max_download_mb` 200, `search_cache_hours` 24, `title_card_colors`, and
the currently unread `max_source_duration_s`, `agent_budget_usd`, `agent_timeout_s`),
`video.fps`. API keys `PEXELS_API_KEY` and `PIXABAY_API_KEY` decide route availability.

## Algorithm

1. Build the routes from `visuals.routes`. Known names: `stock_video`, `stock_photo`,
   `title_card`, `test`, `gameplay`, `gbro`, `opuscar`, `onetake`. An unknown name fails the
   stage. `title_card` is appended as the last fallback unless `title_card` or `test` is
   listed.
2. Plan shots: each line starts at its first spoken word (the first shot at 0) and ends
   where the next starts (the last at the narration end). A shot shorter than
   `MIN_SHOT_S = 1.2` s (proposed) is merged with its neighbour inside the same beat, so
   hard cuts fall on line and beat boundaries.
3. Query per shot: the first line's `visual_intent` (80 characters), else the three
   longest non-stop words, else `abstract texture`.
4. For each shot, try routes in order. `available()` returning a reason, or
   `RouteUnavailableError` from `fetch()`, falls through to the next route.
   - Stock routes search each provider in order (Pexels, then Pixabay), skip clips already
     used in this video and videos shorter than the shot, download into the cross-run cache
     by URL hash, and copy the file into `assets/`. See
     [stock footage](../../how-to/stock-footage.md).
   - `gameplay` picks a clip that has a `.licence.yaml` sidecar and a window offset, both
     from the SHA-256 of run id and shot id. See [gameplay clips](../../how-to/gameplay-clips.md).
   - `gbro`, `opuscar`, `onetake` always report why they are unavailable. See
     [agent skills](../../how-to/agent-skills.md).
   - `title_card` (moving two-colour gradient) and `test` (ffmpeg `testsrc2`) need no file.
5. Post-condition on every downloaded file: ffprobe must parse it; images need a size;
   videos need a video stream, `check_clip` must pass, and the clip must be at least
   `source_in_s + duration` long. On failure the shot is routed again once (the failed
   stock clip is now marked used); after a second failure it becomes a title card.
6. Every asset's component must be in the registry; the asset records its licence and
   `commercial_use` from there.
7. Check coverage: the first shot starts at 0, the last ends at the narration end, and no
   gap exceeds one frame (`1 / video.fps`).

## Cache-key components

Code version `1`; `03_critique/script.json`, `04_voice/timings.json`,
`04_voice/voice.wav`; `config/components.yaml`; the config keys above plus `commercial`;
tool version of `ffprobe`; upstream `critique` and `voice` keys and output hashes.

Search results, API key presence and the contents of `gameplay_dir` are not in the key.

## External tools and timeouts

| Call | Timeout |
|---|---|
| ffprobe (`media/ffprobe.py`) | 60 s |
| Stock search and download (httpx) | 30 s, 10 s connect; no retry; HTTP 429 falls through |

## Decisions recorded

| Id | decided_by | principle_refs |
|---|---|---|
| `visuals.routes` | `config` | `mm.one_idea_per_beat` |


## Failure modes

| Condition | Result |
|---|---|
| Unknown route name | `StageFailedError`, exit 1 |
| Every route failed for a shot | `StageFailedError` with the reasons, exit 1 (cannot happen while `title_card` is last) |
| Downloaded file but ffprobe missing | `ToolMissingError`, exit 5 |
| Asset component not in the registry | `StageFailedError`, exit 1 |
| Shots do not cover the timeline | `StageFailedError` listing gaps, exit 1 |
| Download over `max_download_mb` | that candidate falls through |

## Tests

- `tests/unit/test_timing.py::test_shots_cover_the_timeline` (property test of
  `plan_shots`).
- `tests/unit/test_licence_gate.py::test_asset_licences`.

The stock adapters have no tests with recorded HTTP responses.

## Acceptance criteria

- `shots.json` covers `[0, total]` with no gap above one frame.
- Every shot with a file has an `asset` with licence and `commercial_use`, and a
  `credits.json` entry.
- With no stock keys set, the run still completes with title cards.
