# Stage 2: script

Module: `src/storyforge/stages/script.py`. Run folder: `02_script/`.

## Purpose

Build the beat sheet from the chosen template and write the narration lines on the chosen
arc, tension mode and style card. Checks here are structural only; rule checks belong to
[critique](critique.md).

## Inputs

| Input | Use |
|---|---|
| `00_prepare/brief.json` | Topic, duration, facts, source hashes |
| `00_prepare/sources/<sha>.txt` | Research text, read by hash from the brief |
| `01_ideate/chosen.json` | Idea, template, arc, tension mode, style card, constraint, banned words |
| `principles/` | Template beats and shares, arc, tension mode definition, style card rules and soft targets |

## Outputs

| File | Content |
|---|---|
| `beats.json` | `BeatSheet`: `idea_id`, `structure`, `arc`, `tension_mode`, beats `B1..Bn` with `function`, `name`, `target_start_s`, `target_end_s` |
| `script.v1.json` | First draft (`Script`) |
| `script.v2.json` | Second draft, only when draft 1 failed the structural checks |
| `script.json` | The accepted draft |

`Script` has `title`, `lines` (`L001`...; each with `beat_id`, `text`, `voice`, `speed`,
`visual_intent`, optional `on_screen_text`), `hook_question`, `payoff_sentence`,
`style_card_id` and `transformed_rule`.

## Configuration keys

`llm.provider`, `llm.max_tokens`, `llm.refusal_fallback`, `llm.script_model`,
`llm.script_effort`, the whole `script` group, `tts.voice`, `tts.speed` (copied onto each
line).

## Algorithm

1. Build the beat sheet: each template beat gets `share * target_duration_s`; the last beat
   ends exactly at the target duration.
2. Render `script/draft` (system prompt `system/storyteller`) with: the brief, the idea,
   the beats with their shares, the arc, the tension mode definition, the style card's
   effective hard rules (with `transformed_rule` applied) and soft targets, the constraint
   and banned words, a fixed hook rubric text, the research text inside the untrusted
   block, and `target_words = target_duration_s * words_per_minute / 60`.
3. Call `llm.script_model` for a `ScriptDraft` and convert it to `Script`, dropping empty
   lines.
4. Structural checks: at least one line; every `beat_id` exists in the beat sheet;
   estimated spoken duration (word count over `script.words_per_minute`) within
   `script.duration_tolerance` of the target; `payoff_sentence` appears verbatim in the
   narration.
5. On failure, warn and redraft once with the problems passed as `feedback`. If the second
   draft also fails, the stage fails.
6. Write `script.json` and record the hook and payoff decisions.

## Cache-key components

Code version `1`; `00_prepare/brief.json` and `01_ideate/chosen.json`; every principles
file; prompt `script/draft` and `system/storyteller`; model `llm.script_model`; the config
keys above plus `commercial`; upstream `prepare` and `ideate` keys and output hashes.

The source texts under `00_prepare/sources/` are not listed directly; they are covered
because `brief.json` carries their hashes.

## External tools and timeouts

No subprocesses. One or two LLM calls. A `max_tokens` stop is retried once with double the
budget; any other stop reason other than `end_turn` fails the call.

Deviation from the spec: the spec says to retry once with a higher `max_tokens` on any stop
reason other than `end_turn`. The client retries only on `max_tokens`; a refusal fails at
once (`llm/client.py`, line 300). For Opus 5.5 and Sonnet 5.5 the server-side refusal
fallback may already have retried a refusal on another model inside the same call.

## Decisions recorded

| Id | decided_by | principle_refs |
|---|---|---|
| `script.hook.choice` | `llm` (the first line) | `hook.rubric_total`, `hook.first_3_seconds` |
| `script.payoff` | `llm` | `payoff.verbatim`, `payoff.answers_question` |

`script.template`, `script.arc`, `script.tension_mode` and `script.style` are recorded by
[ideate](ideate.md).

## Failure modes

| Condition | Result |
|---|---|
| Both drafts fail the structural checks | `StageFailedError` listing the problems, exit 1 |
| LLM refusal, cut-off after one retry, budget guard | exit 1 |
| Upstream stage not succeeded or cached | `StageFailedError`, exit 1 |

## Tests

- `tests/unit/test_checks_and_style.py::test_payoff_must_be_verbatim`,
  `test_beats_out_of_order_fail`, `test_hard_rules`,
  `test_transform_drops_or_inverts_one_rule`.
- `tests/unit/test_principles.py::test_template_shares_sum_to_one_and_open_on_a_hook`.
- `tests/unit/test_principles.py::test_demo_script_passes_blocking_rules`, parametrised
  over every template and style card.
- The end-to-end test reruns script and critique alone when `llm.script_effort` changes.

## Acceptance criteria

- `beats.json` covers `[0, target_duration_s]` with the template's beats in order.
- `script.json` passes all four structural checks.
- A change to any key in the `script` group or to `llm.script_model` reruns this stage and
  the later stages that read its outputs.
