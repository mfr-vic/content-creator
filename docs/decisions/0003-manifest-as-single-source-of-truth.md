# 0003. The manifest is the single source of truth

- Status: accepted
- Date: 2026-12-21

## Context and Problem Statement

A run produces many files across nine stages. Something must record which stages
succeeded, with which inputs, what each creative decision was and why, what it cost, and
who approved the result. Where should that state live?

## Considered Options

1. A database (SQLite or a framework's store) beside the run files.
2. One JSON manifest per run, rewritten after every stage.
3. No central record; infer state from the files present.

## Decision Outcome

Chosen: option 2, `runs/<id>/manifest.json`, model `storyforge.models.manifest.Manifest`.

It holds: schema version, run id, creation time, storyforge version, git commit,
`commercial`, `config_sha256`, `prices_as_of`, the component-to-licence map from the
licence gate, the environment (Python, platform, ffmpeg version line, `uv.lock` hash),
the topic, one `StageRecord` per stage (status, cache key, times, attempts, input and output
hashes, decisions, LLM call records, tool runs, warnings, error), the approval, and totals.

Rules:

- Only the orchestrator process writes it, always through `atomic_write_json`.
- The `approve` command is the one other writer, and it takes the run lock first.
- Every creative choice goes in as a `Decision` with `principle_refs`.
- Cache checks read only the manifest and the files' hashes.

## Consequences

- A run can be audited and resumed from its folder alone.
- There is no cross-run index. Features that need history (variation budget, novelty
  archive, similarity, upload cap) scan `runs_dir` and load each manifest.
- The manifest grows with every LLM call record; this has not been a problem at the
  current scale and was not measured.
- Two small state files live beside it at the run root: `publish.state.json` (platform ids
  after a real upload) and `metrics.jsonl`. They are outside stage folders so a stage
  rerun cannot delete them.
- See [caching and the manifest](../explanation/caching-and-manifest.md).
