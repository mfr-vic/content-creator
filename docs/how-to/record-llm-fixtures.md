# How to record and replay LLM fixtures

Tests never call a paid API. They use one of two offline providers:

| Provider | Select with | Behaviour |
|---|---|---|
| `fake` (demo) | `--llm fake` or `llm.provider: fake` | Writes deterministic, rule-abiding output from the prompt variables alone. Exercises the plumbing; its prose is deliberately plain. |
| `fixture` | `--llm fixture` or `llm.provider: fixture` | Replays recorded replies and fails on any prompt it has not seen. |

Use fixtures when you want a test to run on real model output and to fail when a prompt
changes without re-recording. The repository has no recorded fixtures yet
(`tests/fixtures/llm/` does not exist).

## How the key works

A fixture file is

```text
<llm.fixtures_dir>/<prompt id with "/" replaced by "__">/<first 16 hex of the rendered prompt SHA-256>.json
```

for example `tests/fixtures/llm/script__draft/3f2a9c1d0b7e4a56.json`. It holds the parsed
reply as JSON. The hash is over the rendered user prompt after NFC and newline
normalisation; the system prompt and the model id are not part of it.

Because each rendered prompt contains upstream outputs, a set of fixtures is one chain for
one topic, one configuration and one run history.

## Record

Recording calls the real provider and costs money. Do it by hand, never from a test.

1. Use an empty runs directory, so the variation budget sees no history. Earlier runs
   change the chosen template, arc and style, and with them the script prompt.
2. Run with recording on:

   ```bash
   export ANTHROPIC_API_KEY=...            # or set it in .env
   STORYFORGE_RUNS_DIR=/tmp/sf-record \
   STORYFORGE_LLM__RECORD=1 \
   uv run storyforge run "Why octopuses have three hearts" --until critique --run rec1
   ```

   Every successful structured call also writes its fixture under `llm.fixtures_dir`
   (default `tests/fixtures/llm`). Change it with `STORYFORGE_LLM__FIXTURES_DIR`.
3. Review the files before committing. They contain model output only, no keys, but check
   that the content is something you want in the repository.

`STORYFORGE_LLM__RECORD=1` works with any provider, including `ollama` and `fake`.

## Replay

Use a second empty runs directory and the same configuration and topic:

```bash
STORYFORGE_RUNS_DIR=/tmp/sf-replay \
uv run storyforge --llm fixture run "Why octopuses have three hearts" --until critique
```

In a test, pass the same settings through a config file or environment variables, as
`tests/integration/test_e2e.py` does with `STORYFORGE_RUNS_DIR`.

## When replay fails

A missing fixture raises `LLMOutputError` with stop reason `fixture_missing`, the prompt id
and the expected path; the CLI exits 1. Common causes:

- a prompt template changed (a change must be a new `.vN.j2` file, which changes the
  rendered text);
- a setting that reaches a prompt changed, such as `script.words_per_minute` or the
  duration;
- the runs directory had other runs, so ideate chose a different structure;
- a principles file changed (style card rules and template beats are rendered into the
  script prompt).

Re-record the chain after any of these. Replayed calls report zero tokens and zero cost,
and the manifest shows the model as `fixture-<model>` in `response_model`.
