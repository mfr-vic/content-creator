# Stage 3: critique

Module: `src/storyforge/stages/critique.py`; rule evaluators in
`src/storyforge/principles/checks.py`. Run folder: `03_critique/`.

## Purpose

Check the script against the principles library, cheapest layer first, and revise or
regenerate it until no blocking rule fails or the round limit is reached.

## Inputs

`00_prepare/brief.json`, `01_ideate/chosen.json`, `02_script/beats.json`,
`02_script/script.json`, and every file under `principles/`.

## Outputs

| File | Content |
|---|---|
| `critique.v1.json` | `CritiqueReport`: every round with every rule result (id, label, severity, status, detail, value, spread), `passed`, `final_blocking` |
| `revisions.json` | One entry per revision: round, blocking rule ids, action (`revise` or `regenerate`), title before and after |
| `script.r<N>.json` | The script after revision round N |
| `script.json` | The accepted script; later stages read this file in preference to `02_script/script.json` |

## Configuration keys

`llm.provider`, `llm.max_tokens`, `llm.refusal_fallback`, `llm.critique_model`,
`llm.critique_effort`, `llm.script_model`, `llm.script_effort`, the whole `critique` group
(`max_rounds` 2, `judge_samples` 3, `hook_pass` 7), the whole `script` group,
`verify.hook_window_s`, `tts.voice`, `tts.speed`.

`critique.hook_pass` is only a fallback: `hooks.yaml` sets `params: {pass: 7}` on
`hook.rubric_total`, and the YAML value wins (`checks.py`, line 463).

## Algorithm

Per round:

1. Run the judges on `llm.critique_model` with `llm.critique_effort`, `judge_samples`
   times each (system prompt `system/judge`):
   `critique/hook_judge` on the hook beat text; `critique/payoff_nli` on the hook question
   and payoff sentence; `critique/tension_judge` and `critique/belief_trace` when the
   tension mode is not `none`; `critique/beat_valence` at most twice; and
   `critique/deletion_test` once. With defaults that is 15 calls per round.
2. Evaluate every rule whose `check.kind` is `deterministic`, `descriptor` or `llm_judge`
   and whose `applies_when` matches (rules of kind `ideate` are evaluated in
   [ideate](ideate.md); `manual` and `doc` rules are not evaluated). Deterministic rules cover duration,
   beat coverage and order, payoff verbatim and position, hook timing estimate and
   specificity, banned phrases and words, Chekhov rules, "but/so" links, style hard rules
   and soft targets, signalling, conversational style and negativity. Descriptors cover
   narrative arc slopes and emotional arc match. Judges feed the hook rubric (four judged
   items plus deterministic specificity, 0 to 10, mean over samples with the spread
   stored), payoff entailment, tension mode, belief trace and deletion test.
3. Blocking rules are those with severity `reject` and status `fail`.
4. If nothing blocks, or this was round `max_rounds + 1`, stop. Otherwise:
   - if `payoff.verbatim` or `payoff.answers_question` blocks, regenerate from
     `script/draft` (on the script model) with the failures as feedback;
   - otherwise call `critique/revise` on `llm.script_model` with the script and failures.

Arc checks are descriptive. They are skipped for scripts under 150 words
(`arc.never_gate`) and feed no prediction. Word-list rates use the closed lists in
`principles/lexicons/`, which approximate LIWC; no spaCy, VADER or NRC-VAD model is used.

Judge bias controls in the code: each line shown to a judge is capped at 400 characters,
beat text at 800; criteria are scored by separate prompts; several samples are taken and
their spread stored; the judge model (Haiku 5.5) differs from the script model (Opus 5.5).
Both are Claude models, so the spec's "second model family or a human check" is not met
by default. See [ADR 0005](../../decisions/0005-default-models-per-stage.md).

## Cache-key components

Code version `1`; the four run inputs above; every principles file; prompts
`critique/hook_judge`, `critique/payoff_nli`, `critique/deletion_test`,
`critique/belief_trace`, `critique/beat_valence`, `critique/tension_judge`,
`critique/revise`, `script/draft` and their system prompts; models
`llm.critique_model,llm.script_model`; the config keys above plus `commercial`; upstream
`prepare`, `ideate` and `script` keys and output hashes.

## External tools and timeouts

No subprocesses. 15 judge calls per round with defaults, plus one revision call per
revised round. LLM timeouts as in [prepare](prepare.md).

## Decisions recorded

| Id | decided_by | principle_refs |
|---|---|---|
| `critique.result` | `rule` | every rule id with status pass, warn or fail |

Each warned rule is also added to the stage warnings as `rule <id> warned`.

## Failure modes

| Condition | Result |
|---|---|
| Blocking rules remain after `max_rounds` revisions | `StageFailedError` with the unmet rules and details, exit 1 |
| Regenerated script has structural problems | warning, evaluation continues |
| LLM refusal, cut-off or budget guard | exit 1 |

On failure the stage folder is kept as `03_critique.failed/` (with `critique.v1.json`); the
unmet rules are also in the manifest error.

## Tests

- `tests/unit/test_checks_and_style.py` (payoff verbatim, "and then", beat order, hard
  rules, transform).
- `tests/unit/test_principles.py::test_every_checked_rule_has_an_evaluator`,
  `test_hard_rules_all_have_checkers`, `test_demo_script_passes_blocking_rules`.
- The end-to-end test shows that changing `llm.critique_effort` reruns critique alone.

## Acceptance criteria

- Every checked rule appears once per round in `critique.v1.json` with its label.
- A script with a missing or non-verbatim payoff is regenerated, not patched.
- A passing script with warnings proceeds, and the warnings are in the manifest.
