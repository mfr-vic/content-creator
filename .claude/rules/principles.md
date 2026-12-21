---
paths:
  - "principles/**"
  - "src/storyforge/principles/**"
---
# Principles library

- Every rule has a label: F (study finding), P (proposed default) or L (practitioner lore).
  Never describe a P or L rule as proven, in code comments, prompts or generated text.
- A rule with `check.kind` deterministic, descriptor or llm_judge needs an evaluator in
  `principles/checks.py`; `tests/unit/test_principles.py` fails otherwise.
- Arc checks never gate scripts under 150 words and never feed a popularity prediction.
- Editing a principles YAML file invalidates the cached ideate, script and critique stages;
  that is intended.
