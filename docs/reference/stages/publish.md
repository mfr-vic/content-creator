# Stage 8: publish

Module: `src/storyforge/stages/publish.py`; platform code in `src/storyforge/publish/`.
Run folder: `08_publish/`.

## Purpose

Send an approved `final.mp4` to the configured platforms with the right AI disclosure, or,
in dry-run mode (the default), write exactly what would be sent. Record the result so a
rerun never posts twice.

## Inputs

| Input | Use |
|---|---|
| `07_assemble/final.mp4` | The file; its SHA-256 must equal the approval |
| `manifest.approval` | Written by `storyforge approve` |
| `03_critique/script.json`, `00_prepare/brief.json`, `01_ideate/chosen.json` | Title, description, tags |
| `05_visuals/shots.json`, `05_visuals/credits.json` | Disclosure and description credits |
| `publish.state.json` (run root) | Platform ids from earlier real uploads |
| `publish.state.json` of other runs | Upload count over the last 24 hours |

## Outputs

| File | Content |
|---|---|
| `approval.json` | Copy of the approval |
| `upload.json` | Run id, file, SHA-256, approver, disclosure object, metadata, per-platform results (mode `dry_run`, `api` or `manual`, and the request body sent or that would be sent) |
| `tiktok_checklist.md`, `instagram_checklist.md` | Manual posting steps, when those platforms are configured |
| `../publish.state.json` | Written at the run root after a real upload, outside the stage folder |

Deviation from the spec: the spec puts `metrics.jsonl` in `08_publish/`. The code writes
`metrics.jsonl` and `publish.state.json` at the run root (`cli.py` line 487,
`stages/publish.py` line 583), so they survive a rerun of this stage.

## Configuration keys

The whole `publish` group (`platforms` `[youtube]`, `privacy` private, `dry_run` true,
`disclosure_default` true, `category_id` "22", `max_uploads_per_day` 3,
`oauth_client_file`), and the whole `tts` group (for the disclosure record).

## Algorithm

1. Refuse with exit 4 if there is no approval, or if its `output_sha256` differs from the
   SHA-256 of `final.mp4`. Write `approval.json`.
2. Build the disclosure object: `ai_voice` is always true (every engine is synthetic),
   `voice_source`, `cloned_from` and `consent_ref` for VoiceStudio clones,
   `generative_visuals` (collage and agent-render shots), and
   `contains_synthetic_media`, true when `disclosure_default` is true, a synthetic voice is
   used, or a generative visual exists. YouTube takes it by API; TikTok and Instagram need
   a manual step.
3. Metadata: title from the script; description from the hook question, the footage
   credits and "Narration: synthetic voice."; tags from topic, angle and template,
   trimmed to YouTube's 500-character total. Title over 100 or description over 5,000
   characters is a blocking problem. When TikTok is configured, burned-in text that looks
   like a URL is a blocking problem.
4. For each platform, skip it with a warning if `publish.state.json` already has a
   platform video id.
5. YouTube: privacy must be `private`. With `dry_run`, record the `videos.insert` body
   (`privacyStatus` always set, `containsSyntheticMedia` from the disclosure). Otherwise
   check the 24-hour upload cap across runs, upload with the resumable protocol
   (`part=snippet,status`, 8 MiB chunks, up to 5 attempts with exponential backoff on
   network and 5xx errors), and write `publish.state.json` at once.
6. TikTok and Instagram: check caption limits (2,200 UTF-16 units; Instagram 30
   hashtags) and write the checklist.
7. Write `upload.json` and record `publish.mode`.

The orchestrator reruns the licence gate, including the assets, before this stage.

## Cache-key components

Code version `1`; `07_assemble/final.mp4` and `05_visuals/credits.json`; every principles
file and `config/components.yaml`; the config keys above plus `commercial` and the
approval's `output_sha256`, so a new approval reruns publish; upstream `prepare`, `ideate`,
`critique`, `visuals` and `assemble` keys and output hashes.

## External tools and timeouts

No subprocesses. YouTube calls use `google-api-python-client` (extra `upload`) with OAuth
credentials from the OS keyring; no explicit HTTP timeout is set. The upload code has not
been run against the live API.

## Decisions recorded

| Id | decided_by | principle_refs |
|---|---|---|
| `publish.mode` | `config` | none |

If the stage fails after an upload, `publish.state.json` in the run root already records
it, so a rerun does not post again.

## Failure modes

| Condition | Result |
|---|---|
| No approval, or approval for a different file | `ApprovalMissingError`, exit 4 |
| Licence gate refuses before the stage | exit 3 |
| Metadata over limits, privacy not private, URL in burned text (TikTok) | `StageFailedError`, exit 1 |
| Upload cap reached | `StageFailedError`, exit 1 |
| OAuth client file missing, `upload` extra not installed | `RuntimeError`, exit 1 |

## Tests

- `tests/unit/test_publish.py::test_disclosure_defaults_to_true_for_synthetic_voice`,
  `test_youtube_body_always_sets_privacy`, `test_metadata_limits`.
- `tests/integration/test_e2e.py::test_full_run_to_publish_dry_run`: exit 4 before
  approval, dry-run modes per platform, checklist present, exit 4 after the file changes
  (slow, needs ffmpeg).

## Acceptance criteria

- Publish never runs without an approval bound to the exact file.
- `upload.json` records the disclosure value sent or to be sent.
- A rerun after a real upload does not post again.
