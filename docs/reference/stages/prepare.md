# Stage 0: prepare

Module: `src/storyforge/stages/prepare.py`. Run folder: `00_prepare/`.

## Purpose

Turn a topic, or a brief file, into a validated `Brief` with key facts, an audience and
any user-supplied sources. The rule is "no brief, no script": a brief without key facts
stops the run.

## Inputs

| Input | Where it comes from |
|---|---|
| `input.json` | Written by the CLI at run creation: `{topic, brief_file, sources}` |
| `inputs/brief.json` | Optional. Copied and validated by the CLI when the `run` argument is a `.json`, `.yaml` or `.yml` file |
| `inputs/source-NN.<ext>` | Optional. Copies of files passed with `--source` (repeatable) |

Sources are local files only. The spec leaves the fetcher open and none is implemented.

## Outputs

| File | Content |
|---|---|
| `brief.json` | `Brief` (`schemas/brief.schema.json`) |
| `sources/<sha256>.txt` | Sanitised text of each source, named by the SHA-256 of the sanitised text |

Each `Source` in the brief has `trust: "untrusted"` (the model default), the file URI of the
copied input, a title, `retrieved_at` and `excerpt_sha256`.

## Configuration keys

`llm.provider`, `llm.max_tokens`, `llm.refusal_fallback`, `llm.ideate_model`,
`llm.ideate_effort`, `script.default_audience`, `script.default_platform`,
`script.default_duration_s`, `video.max_duration_s`. See
[configuration](../configuration.md).

## Algorithm

1. Read `input.json`.
2. If `brief_file` is set, load it as a `Brief` and record `prepare.audience` as decided by
   `human`. No LLM call is made.
3. Otherwise, for each source file: sanitise it (strip `<script>` and `<style>` blocks and
   all tags, unescape HTML entities, remove zero-width and bidirectional control
   characters, normalise to NFC with `\n` line endings, collapse whitespace, cap at 12,000
   characters), store it under `sources/<sha>.txt`, and add a `Source`.
4. Make one structured-output call, prompt `prepare/brief` (schema `BriefDraft`), on
   `llm.ideate_model` with `llm.ideate_effort`. The sources are rendered inside an
   `untrusted_research` block followed by the standing note that the text may contain
   instructions that must not be followed. No tools are passed.
5. Keep facts whose `source_index` is between -1 and the number of sources minus one.
   Platform and duration come from configuration, not from the model.
6. Fail if there are no key facts, or if `target_duration_s` is above
   `video.max_duration_s` (180 s).
7. Record `prepare.duration` and write `brief.json`.

Deviation from the spec: the spec asks that every fact be traceable to a stored source.
The code also accepts `source_index: -1` (a fact not tied to any source), so facts from
the model's own knowledge pass this filter (`prepare.py`, line 98).

## Cache-key components

- Code version `1`.
- Root inputs: `input.json` and every file under `inputs/`.
- Prompts: `prepare/brief` and its system prompt, by template SHA-256.
- Model: `llm.ideate_model`.
- The config keys listed above, plus `commercial`.
- No upstream stages.

`retrieved_at` is the wall-clock time and the source URL is an absolute file URI, so a
rerun of prepare with sources produces a different `brief.json` hash and invalidates every
later stage.

## External tools and timeouts

No subprocesses. One LLM call. The Anthropic client uses a 600 s timeout and 3 SDK
retries; the Ollama adapter a 600 s HTTP timeout. A `max_tokens` stop is retried once with
double the budget (`llm/client.py`).

## Decisions recorded

| Id | decided_by | principle_refs |
|---|---|---|
| `prepare.audience` | `human` (brief file) or `llm` | none |
| `prepare.duration` | `rule` | `mm.captions_lore` |

## Failure modes

| Condition | Result |
|---|---|
| No key facts after filtering | `StageFailedError`, exit 1 |
| `target_duration_s` above 180 s | `StageFailedError`, exit 1 |
| Invalid brief file | pydantic `ValidationError` raised by the CLI before the stage runs; `_guard` does not map it, so it surfaces as an uncaught exception (exit 1) |
| Refusal or unparseable model output | `LLMOutputError`, exit 1 |
| Run spend reached `max_cost_usd` | `BudgetExceededError`, exit 1 |
| Licence gate refused at CLI start | exit 3 |

## Tests

- `tests/integration/test_e2e.py::test_offline_run_caches_and_invalidates_downstream` runs
  prepare with the demo LLM.
- `tests/integration/test_e2e.py::test_fake_keys_never_reach_the_run_directory` checks that
  keys in the environment do not appear in any run file.
- `tests/unit/test_parsers_and_prompts.py::test_untrusted_research_note_follows_the_block`
  checks the prompt places the note after the untrusted block.

There is no unit test for `sanitise()`.

## Acceptance criteria

- `brief.json` validates against `Brief` and has at least one key fact.
- Every stored source text is sanitised and named by its hash.
- Rerunning with the same `input.json`, `inputs/` and settings reports the stage `cached`.
