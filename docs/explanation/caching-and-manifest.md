# Caching and the manifest

This page explains how Storyforge decides whether a stage must run, and what the manifest
records. The decisions behind it are [ADR 0002](../decisions/0002-hand-written-stage-dag.md),
[ADR 0003](../decisions/0003-manifest-as-single-source-of-truth.md) and
[ADR 0004](../decisions/0004-replay-based-reproducibility.md).

## The run directory

```text
runs/<run_id>/
  manifest.json          the run record, rewritten atomically after every stage
  .lock                  held by the process running the run
  config.snapshot.yaml   resolved settings without secrets
  input.json, inputs/    topic, brief file and source copies from the CLI
  00_prepare/ ... 08_publish/
  logs/<stage>.jsonl, logs/<stage>.<tool>.<label>.<n>.stderr.log
  llm/<call_id>.request.json, llm/<call_id>.response.json
  publish.state.json     after a real upload
  metrics.jsonl          after `storyforge metrics`
```

## The cache key

`Pipeline.cache_key` (`src/storyforge/pipeline/dag.py`) hashes a canonical JSON object with:

| Field | Content |
|---|---|
| `stage` | Name |
| `code_version` | `StageSpec.version`, bumped by hand when code changes output |
| `inputs` | SHA-256 of each declared file: repo inputs (principles, registry, font), upstream run files, root inputs (`input.json`, `inputs/`) |
| `config` | Only the config keys the stage declares, plus `commercial`, plus the approval hash for publish |
| `prompts` | Template SHA-256 of each declared prompt and its system prompt |
| `model` | The configured model ids for the stage, comma-joined |
| `tools` | First line of `<tool> -version` for each declared tool, or `missing` |
| `upstream` | For each dependency: its cache key and its output hashes |

Determinism rules: hash contents, never paths or modification times; JSON with sorted keys
and no spaces; floats rounded to 6 places; text normalised to NFC with `\n`; no timestamps,
hostnames or secrets.

Including upstream output hashes is an extension of the spec's key, which lists only
upstream keys. It means a `--force` rerun that produces different output invalidates later
stages, and one that produces identical output does not.

## The stage contract

1. Every dependency must be `succeeded` or `cached`, or the stage fails.
2. Before `assemble` and `publish`, the licence gate runs again, over the assets too.
3. Compute the key. If the record says `succeeded` or `cached` with the same key, and every
   recorded output exists with its recorded hash, mark the stage `cached` and stop.
4. Otherwise mark it `running`, write into `NN_stage.tmp-<pid>/`, and on success replace the
   old folder with `os.replace`, hash every output file, and save the manifest.
5. On failure, move the temporary folder to `NN_stage.failed/` for inspection (never cached)
   and record `failed` with the error.

A crash therefore leaves either the old complete stage folder or none. `os.replace` is
atomic only within one filesystem; keep `runs_dir` on one mount.

## What is not in a key

Some inputs are read but deliberately or currently not hashed:

| Stage | Not in the key |
|---|---|
| ideate | earlier runs (variation window, novelty archive) |
| voice | the TTS package version (it is in the per-line cache key) |
| visuals | stock search results, API key presence, `gameplay_dir` contents |
| verify | earlier runs used for `similarity.recent` |
| assemble | music file contents |

Use `--force <stage>` when one of these changes and you want the stage to run again.

## The cross-run cache

Expensive pure results are shared across runs under `cas_dir` or the platform user cache
directory:

| Folder | Content | Key |
|---|---|---|
| `tts/` | Line audio and word times | text, voice, speed, engine name and version, language |
| `stock-search/` | Search responses, for `search_cache_hours` | URL and public parameters |
| `stock-files/` | Downloaded files | download URL |

Files are copied into the run, so a run folder is self-contained. Deviation from the spec:
the spec proposes `~/.cache/storyforge/cas/<sha256[:2]>/<sha256>` with copies or hard
links; the code uses the three flat folders above and always copies.

## What the manifest records

- Run metadata: schema version (1), run id, creation time, storyforge version, git commit,
  `commercial`, `config_sha256`, `prices_as_of`, topic.
- `components`: every component id the licence gate judged, with its licence.
- `environment`: Python version, platform, storyforge version, ffmpeg version line,
  `uv.lock` SHA-256.
- Per stage: status, cache key, start and finish time, duration, attempts, input and output
  hashes, decisions, LLM call records, tool runs (argv, cwd, exit code, timeout flag,
  duration, log path, tool version), warnings, error.
- `approval`: approver, time, SHA-256 of `final.mp4`, note.
- `totals`: wall time of stages actually run, LLM cost, agent cost, input and output tokens,
  time in external tools, output duration.

Every dollar figure is an estimate from `src/storyforge/llm/prices.yaml` (dated
2026-12-21); the invoice is authoritative.

## Decisions

A `Decision` has `id` (such as `script.template`), `stage`, `choice`, `alternatives`,
`rationale`, `principle_refs`, `decided_by` (`llm`, `rule`, `config` or `human`) and an optional
`confidence`. `storyforge approve` prints every decision before asking for approval.
