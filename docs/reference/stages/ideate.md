# Stage 1: ideate

Module: `src/storyforge/stages/ideate.py`. Run folder: `01_ideate/`.

## Purpose

Generate many candidate angles for the brief, score novelty and usefulness separately,
remove over-used structures, and choose one idea plus the template, arc, tension mode,
style card and ideation mode the script will use (generate-then-select).

## Inputs

| Input | Use |
|---|---|
| `00_prepare/brief.json` | The brief |
| `principles/*.yaml`, `principles/styles/`, `principles/lexicons/` | Templates, arcs, tension modes, style cards, creativity rules, `concrete` lexicon |
| Earlier runs in `runs_dir` | `01_ideate/chosen.json` of up to 50 earlier runs (novelty archive) and of the last `variation.window` runs (variation budget) |

## Outputs

| File | Content |
|---|---|
| `ideas.json` | `Ideas`: directions, the default idea text, every scored idea, dropped ids, pool statistics, embedder name, creativity rule results |
| `chosen.json` | `Chosen`: the idea, `template`, `arc`, `tension_mode`, `style_card`, `mode`, `transformed_rule`, `constraint`, `banned_words` |

## Configuration keys

`llm.provider`, `llm.max_tokens`, `llm.refusal_fallback`, `llm.ideate_model`,
`llm.ideate_effort`, the whole `ideate` group (`n_directions` 8, `ideas_per_direction` 2,
`novelty_min` 0.25, `pool_min_distance` 0.15, `min_pool` 6), the whole `variation` group
(`window` 10, `max_reuse`), `script.words_per_minute`.

`USEFULNESS_MIN = 5.0` is a module constant, not a setting.

## Algorithm

1. `ideate/directions`: one call returns up to `n_directions` directions.
2. For each direction, `ideate/generate` in its own call with no shared context. Operators
   rotate over `explore`, `combine` (second domain from a fixed list of 12, by hash),
   `remote` (bans up to three topic words), `constraint` (one object from a fixed list of
   12) and `transform`; `explore` and `transform` stay inside one style.
3. `ideate/default_idea`: one plain-prompt idea for the topic, the novelty baseline.
4. Embed every idea with `HashingEmbedder` (`hashing-bow-512`, a hashed bag of words and
   bigrams, a placeholder because the spec names no embedding model; its distances are not
   calibrated). Drop near-duplicates closer than `pool_min_distance`.
5. If fewer than `min_pool` ideas remain, warn, generate once more with twice as many
   directions, and fail if the pool is still too small.
6. `ideate/judge`: one call scores usefulness and fit (0 to 10, clamped) with a
   justification. Score is `(usefulness + fit) / 2`. Stored novelty is
   `1 - max cosine` against the default idea and the archive; the drop threshold
   `novelty_min` is applied against the default idea only.
7. Variation budget: count style, arc, template and hook archetype over the window and
   record the state. Ideas whose hook archetype is at its cap are removed.
8. Eligible ideas: not dropped, usefulness at least 5, archetype under its cap. Sort by
   score, then novelty, then id; take the first.
9. Choose the structure: templates whose duration bounds fit the brief, then the least used
   under its cap; the least used arc whose `min_beats` the template can express; a tension
   mode chosen by hash from those the template supports (`suspense`, `curiosity`,
   `surprise` for story templates, `curiosity` or `none` otherwise); the least used style
   card. For a `transform` idea one hard rule of the style card is dropped and recorded as
   `transformed_rule: "drop:<rule>"`.
10. Compute pool counts (fluency, flexibility, originality, elaboration) and creativity
    rule results, write both files, and fail if a `reject` rule failed.

Deviation from the spec: near-duplicates are dropped, not regenerated as the spec says.

Deviation from the spec: for template, arc and style the budget falls back to every option
when all are over cap (`ideate.py` lines 431, 443, 464); `variation.budget` always passes.

## Cache-key components

Code version `1`; `00_prepare/brief.json`; every principles file; prompts
`ideate/directions`, `ideate/generate`, `ideate/default_idea`, `ideate/judge` and their
system prompts; model `llm.ideate_model`; the config keys above plus `commercial`;
upstream `prepare` key and output hashes.

Run history is read but is not in the key: a cached ideate is reused after new runs.

## External tools and timeouts

No subprocesses. About `n_directions + 3` LLM calls (11 with defaults), more when the pool
is widened. LLM timeouts as in [prepare](prepare.md).

## Decisions recorded

| Id | decided_by | principle_refs |
|---|---|---|
| `ideate.variation_window` | `rule` | `variation.budget` |
| `ideate.idea` | `llm` (with `confidence = score / 10`) | `create.two_scores`, `create.novelty_min` |
| `script.template` | `rule` | `variation.budget`, `template.beats_covered` |
| `script.arc` | `rule` | `emo.declared_arc_matches`, `variation.budget` |
| `script.tension_mode` | `rule` | `tension.<mode>` unless the mode is `none` |
| `script.style` | `rule` | `style.hard_rules`, `variation.budget` |
| `ideate.mode` | `rule` | `create.mode_recorded` |

Deviation from the spec: the spec lists the four `script.*` decisions under stage 2; the
code records them in ideate, where they are chosen.

## Failure modes

| Condition | Result |
|---|---|
| Pool fails the diversity check twice | `StageFailedError`, exit 1 |
| No idea passes novelty, usefulness and the budget | `StageFailedError`, exit 1 |
| A creativity rule with severity `reject` fails | `StageFailedError`, exit 1 |
| LLM refusal, cut-off or budget guard | exit 1 |

On failure the stage folder, including `ideas.json`, is kept as `01_ideate.failed/`; the error is in the manifest.

## Tests

`tests/integration/test_e2e.py::test_offline_run_caches_and_invalidates_downstream` asserts
ideate records decisions; `tests/unit/test_principles.py` checks rule evaluators and labels.
There is no unit test for the selection logic or the variation budget.

## Acceptance criteria

- `chosen.json` names a template, arc, tension mode, style card and mode in `principles/`.
- `ideas.json` stores novelty and usefulness as two numbers for every idea, and the window
  state is recorded as `ideate.variation_window`.
