# Prompt evaluation

Fixed briefs and rubrics for comparing prompt versions (spec section 12).

| Layer | What | Where it runs |
|---|---|---|
| 1. Deterministic | the critique rules in `principles/` (verbatim payoff, beats covered, duration, style hard rules) | `evals/run.py`, any provider; CI with the demo or fixture provider |
| 2. Rubric judges | anchored 1-5 rubrics in `evals/rubrics/`, scored by an LLM judge | manually, with a spend cap |
| 3. Pairwise | the same case under two prompt versions, judged side by side in random order | manually |
| 4. Human spot check | 20 to 30 items rated by a person, used to calibrate layers 2 and 3 | manually |

Run layer 1 over every case:

```bash
uv run python evals/run.py --llm fake            # offline
uv run python evals/run.py --llm anthropic       # real calls: costs money
```

Results go to `evals/runs/<timestamp>/summary.json` (gitignored). The judge layers are not
automated here; when they are, run them through the Message Batches API with a budget.
