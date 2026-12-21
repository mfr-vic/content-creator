# 0004. Replay-based reproducibility

- Status: accepted
- Date: 2026-12-21

## Context and Problem Statement

Hosted language models are not deterministic, and the Anthropic SDK path used here
exposes no `temperature` or `seed` (spec section 5 leaves sampling parameters on Claude 5.5
models unconfirmed). What can Storyforge promise about running the same topic twice?

## Considered Options

1. Identical regeneration: send fixed sampling parameters and a seed, and expect the same
   text.
2. Replay and audit: never resample a succeeded LLM stage; return stored outputs through
   the cache, and store enough to audit each call.

## Decision Outcome

Chosen: option 2.

- Replay. A succeeded stage whose cache key and output hashes match is marked `cached` and
  not run again. `--force <stage>` is the only way to resample.
- Audit. For every call, `runs/<id>/llm/<call_id>.request.json` holds provider, model,
  prompt id and version, effort, `max_tokens`, schema name, and the full system and user
  text; `.response.json` holds the parsed output and usage. The manifest's `LLMCallRecord`
  holds the template hash, rendered prompt hash, system prompt hash, output schema hash,
  requested `model`, the `response_model` the API reported, parameters, request id, stop
  reason, tokens and estimated cost. `temperature` and `seed` are recorded as null.
- Tests use the offline demo provider (`fake`) or recorded fixtures (`fixture`), which are
  deterministic by construction.

## Consequences

- The project does not promise identical regeneration. Rerunning a forced LLM stage
  produces different text, and every later stage whose inputs change reruns.
- Downstream invalidation follows output hashes as well as upstream keys: if a forced stage
  happens to produce identical outputs (as the demo provider does), later stages stay
  cached.
- Deviation from the spec: the spec says `--force script` invalidates script and everything
  downstream. In the code, downstream stages rerun only if the forced stage's outputs
  change (`pipeline/dag.py`, `cache_key`, upstream `outputs`).
- Stored requests contain the full prompt text, including research excerpts. Treat run
  folders as data you may not want to share.
