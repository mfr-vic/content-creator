# 0005. Default models per stage

- Status: accepted
- Date: 2026-12-21

## Context and Problem Statement

Four stages call a language model: prepare, ideate, script and critique. They differ in
what matters: breadth for ideation, quality for the script, many cheap independent samples
for judging. Which model and effort should each use, what happens on a refusal, and how
are judge biases limited?

## Considered Options

1. One model for every stage.
2. A model per stage, following Anthropic's model selection guidance and prices
   ([Choosing a model](https://platform.claude.com/docs/en/about-claude/models/choosing-a-model);
   [Pricing](https://platform.claude.com/docs/en/about-claude/pricing)).
3. A model per stage, with the judges from a different model family.

## Decision Outcome

Chosen: option 2, all values configurable in the `llm` group.

| Stage | Setting | Default | Effort |
|---|---|---|---|
| prepare, ideate | `llm.ideate_model` | `claude-sonnet-5-5` | `llm.ideate_effort` medium |
| script; critique revisions and regenerations | `llm.script_model` | `claude-opus-5-5` | `llm.script_effort` high |
| critique judges | `llm.critique_model` | `claude-haiku-5-5` | `llm.critique_effort` medium |

Prices per million input and output tokens (spec, `src/storyforge/llm/prices.yaml`, as of
2026-12-21): Opus 5.5 $4 / $20, Sonnet 5.5 $2 / $10, Haiku 5.5 $0.10 / $0.50 up to 100,000
prompt tokens. Every cost in the manifest is an estimate from this table.

Call parameters (`src/storyforge/llm/anthropic_provider.py`):

- Adaptive thinking (`thinking={"type": "adaptive"}`).
- Effort is always sent explicitly in `output_config`, because the per-model defaults
  differ (the spec lists medium for Opus 5.5 and Haiku 5.5).
- Structured output through `messages.parse(output_format=Model)`, accepted only when the
  stop reason is `end_turn`; the parsed result is validated again with pydantic because
  constrained decoding may not enforce numeric bounds.
- Refusal fallback: for `claude-opus-5-5` and `claude-sonnet-5-5`, when
  `llm.refusal_fallback` is true (the default), the call goes through
  `client.beta.messages.parse` with `betas=["server-side-fallback-2026-07-01"]` and
  `fallbacks="default"`, so a policy decline is retried server-side on a fallback model
  inside the same call. The model that served the call is recorded as `response_model`, and
  `refusal_fallback` is recorded in the call parameters. Haiku 5.5 calls do not use it.
  This behaviour has not been exercised by a live test in this repository.

Why the critique judges use a different model from the script writer:

- Cost: the default is 15 judge calls per critique round; Haiku 5.5 keeps that cheap.
- Self-preference: Panickssery and colleagues report that models score their own outputs
  higher ([arXiv:2404.13076](https://arxiv.org/abs/2404.13076), cited from memory in the
  spec). A different model reduces, but does not remove, that risk.

Judge bias controls in `stages/critique.py` (spec section 7, stage 3, after Zheng and
colleagues, [arXiv:2306.05685](https://arxiv.org/abs/2306.05685)): one criterion per prompt;
justification before score; several samples with the spread stored; text capped at 400
characters per line and 800 per beat; prompt versions are not shown to the judge.

Option 3 was not chosen as the default because `llm.provider` is global: every stage uses
the same provider, so mixing an Anthropic writer with, for example, an Ollama judge needs
code changes.

## Consequences

- The writer and the judges are the same model family. The spec asks for a second family
  or a human check in that case. The human check is the `approve` step, which shows every
  rule warning; there is no automated second family.
- Commercial runs with `llm.provider: anthropic` are refused until a person reads the
  Anthropic commercial terms and sets `verified_on` for `anthropic-api` in
  `config/components.yaml` ([licence gate](0007-licence-gate-semantics.md)).
- The offline `fake` provider records the configured model ids in the manifest, with zero
  cost.
- `llm.arbitration_model` and `llm.effort` exist in the settings but are not read.
