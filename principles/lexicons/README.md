# Lexicons

Project-owned word lists. Version them with the rules that read them.

| File | Used by | Note |
|---|---|---|
| `staging.txt` | `arc.staging_falls` | Articles and prepositions; approximates LIWC staging (DET with PronType=Art plus ADP) |
| `plot_progression.txt` | `arc.plot_rises` | Pronouns, auxiliaries, negations, conjunctions plus the closed adverb list from the spec |
| `cognitive_tension.txt` | `arc.tension_peak` | Seeded from the spec; approximates LIWC cognitive processes |
| `concrete.txt` | `hook.specificity`, style soft targets | Small seed list of physical and sensory nouns; extend it |
| `banned_phrases.txt` | `hook.banned_phrases` | Stock clickbait phrases |
| `negative.txt` | `ethics.negativity` | Small seed list of strongly negative words |
| `imperative_verbs.txt` | style `imperative_rate` | Sentence-initial verbs counted as imperatives |

LIWC2015 lists are proprietary and NRC-VAD is research-only, so neither is bundled.
Every number computed from these lists is indicative.
