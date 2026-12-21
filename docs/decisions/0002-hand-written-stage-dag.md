# 0002. Hand-written stage DAG

- Status: accepted
- Date: 2026-12-21

## Context and Problem Statement

The pipeline has nine stages in a fixed order on one machine. Each stage must be cached by
its inputs, resumable after a crash, and recorded in a run manifest. How should stages be
scheduled and cached?

## Considered Options

1. A workflow framework: Prefect, Dagster, Hamilton, doit, Snakemake or DVC.
2. A hand-written orchestrator over an ordered list of stage specifications.

## Decision Outcome

Chosen: option 2. `src/storyforge/stages/__init__.py` declares a `StageSpec` per stage
(name, version, function, dependencies, config keys, prompts, model keys, tools, repo,
run and root inputs). `src/storyforge/pipeline/dag.py` runs them in order.

Each stage follows one contract:

1. Check that every dependency is `succeeded` or `cached`.
2. Rerun the licence gate before `assemble` and `publish`.
3. Compute the cache key. If the manifest records the same key and every recorded output
   exists with its recorded hash, mark the stage `cached`.
4. Otherwise run the stage into `NN_stage.tmp-<pid>/`, move it into place with
   `os.replace`, hash the outputs, and rewrite `manifest.json` atomically.
5. On any exception, move the temporary folder to `NN_stage.failed/` and record `failed` with the error,
   decisions, LLM calls, tool runs and warnings collected so far.

A `FileLock` on `runs/<id>/.lock` with timeout 0 keeps one process per run.

The spec's reasons: the frameworks add a daemon, a DSL or a second state store, and the
manifest already holds status and hashes, so two stores would drift. The spec verified
only the frameworks' versions; its feature comparison is from memory.

## Consequences

- About 400 lines of orchestrator code that the project owns and tests.
- Stages run sequentially. `proc/arun.py` provides bounded parallel execution, but no stage
  uses it in this version and `max_parallel` is not read.
- A failed stage leaves no partial folder. Diagnostic files written by the failed stage,
  such as `06_verify/report.json`, are lost with it; only the manifest record remains.
- Adding a stage means editing `STAGE_DIRS`, the `STAGES` list and the CLI enum.
