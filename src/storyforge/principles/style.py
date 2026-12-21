"""Style cards: hard rules (boolean, Oulipo-like) and measured soft targets (spec 8)."""

from __future__ import annotations

from collections.abc import Callable

from storyforge.models.common import Script
from storyforge.principles import text as tx
from storyforge.principles.library import PrincipleLibrary, StyleCard

SECOND_PERSON = {"you", "your", "you're", "yours", "you've", "you'll", "you'd"}


def _hook_end(script: Script) -> int:
    return 1 if script.lines else 0


def _second_person_throughout(script: Script, lib: PrincipleLibrary, topic: str) -> bool:
    return all(set(tx.lower_words(ln.text)) & SECOND_PERSON for ln in script.lines)


def _no_second_person(script: Script, lib: PrincipleLibrary, topic: str) -> bool:
    return not any(set(tx.lower_words(ln.text)) & SECOND_PERSON for ln in script.lines)


def _max_syllables(limit: int) -> Callable[[Script, PrincipleLibrary, str], bool]:
    def fn(script: Script, lib: PrincipleLibrary, topic: str) -> bool:
        exempt = set(tx.lower_words(topic))
        return all(
            tx.syllables(w) <= limit for w in tx.lower_words(script.narration) if w not in exempt
        )

    return fn


def _no_exclamations(script: Script, lib: PrincipleLibrary, topic: str) -> bool:
    return "!" not in script.narration


def _no_questions_after_hook(script: Script, lib: PrincipleLibrary, topic: str) -> bool:
    return all("?" not in ln.text for ln in script.lines[_hook_end(script) :])


def _present_tense_markers(script: Script, lib: PrincipleLibrary, topic: str) -> bool:
    past = {"was", "were", "had", "did"}
    toks = tx.lower_words(script.narration)
    return tx.rate(toks, past) <= 0.02


def _max_sentence_words(limit: int) -> Callable[[Script, PrincipleLibrary, str], bool]:
    def fn(script: Script, lib: PrincipleLibrary, topic: str) -> bool:
        return all(len(tx.words(s)) <= limit for s in tx.sentences(script.narration))

    return fn


def _every_line_has_number(script: Script, lib: PrincipleLibrary, topic: str) -> bool:
    return all(any(ch.isdigit() for ch in ln.text) for ln in script.lines)


HARD_RULE_CHECKS: dict[str, Callable[[Script, PrincipleLibrary, str], bool]] = {
    "second_person_throughout": _second_person_throughout,
    "no_second_person": _no_second_person,
    "no_word_over_two_syllables": _max_syllables(2),
    "no_word_over_three_syllables": _max_syllables(3),
    "no_exclamation_marks": _no_exclamations,
    "no_questions_after_hook": _no_questions_after_hook,
    "present_tense": _present_tense_markers,
    "max_sentence_words_14": _max_sentence_words(14),
    "every_line_has_a_number": _every_line_has_number,
}


def effective_hard_rules(card: StyleCard, transformed_rule: str | None) -> list[str]:
    """Transform drops or inverts exactly one hard rule; ``x`` drops, ``!x`` inverts."""
    rules = list(card.hard_rules)
    if not transformed_rule:
        return rules
    target = transformed_rule.removeprefix("drop:").removeprefix("invert:")
    if target in rules:
        rules.remove(target)
        if transformed_rule.startswith("invert:"):
            inverse = INVERSES.get(target)
            if inverse:
                rules.append(inverse)
    return rules


INVERSES = {
    "second_person_throughout": "no_second_person",
    "no_second_person": "second_person_throughout",
}


def check_hard_rule(rule: str, script: Script, lib: PrincipleLibrary, topic: str) -> bool:
    fn = HARD_RULE_CHECKS.get(rule)
    if fn is None:
        raise KeyError(f"no checker for hard rule {rule!r}")
    return fn(script, lib, topic)


def measure(script: Script, lib: PrincipleLibrary, wpm: float) -> dict[str, float]:
    """Soft-target measurements; under 80 words counts would be fairer than rates."""
    nar = script.narration
    sents = tx.sentences(nar) or [nar]
    lens = [len(tx.words(s)) for s in sents]
    toks = tx.lower_words(nar)
    n = len(sents)
    return {
        "mean_sentence_length": sum(lens) / n,
        "sentence_length_sd": (sum((x - sum(lens) / n) ** 2 for x in lens) / n) ** 0.5,
        "short_sentence_share": sum(1 for x in lens if x < 6) / n,
        "question_rate": sum(1 for s in sents if s.endswith("?")) / n,
        "imperative_rate": sum(
            1 for s in sents if (tx.lower_words(s) or [""])[0] in lib.lexicon("imperative_verbs")
        )
        / n,
        "contraction_rate": len(tx.CONTRACTION.findall(nar)) / n,
        "second_person_rate": tx.rate(toks, SECOND_PERSON),
        "first_person_rate": tx.rate(toks, {"i", "me", "my", "we", "us", "our"}),
        "type_token_ratio": len(set(toks)) / len(toks) if toks else 0.0,
        "concreteness_share": tx.rate(toks, lib.lexicon("concrete")),
        "words_per_second": wpm / 60.0,
    }


def style_distance(
    a: dict[str, float], b: dict[str, float], corpus: list[dict[str, float]]
) -> float:
    """Burrows-style Delta: mean absolute z-score difference over shared features."""
    keys = sorted(set(a) & set(b))
    if not keys:
        return 0.0
    total = 0.0
    for k in keys:
        vals = [c[k] for c in corpus if k in c] or [a[k], b[k]]
        m = sum(vals) / len(vals)
        sd = (sum((v - m) ** 2 for v in vals) / len(vals)) ** 0.5 or 1.0
        total += abs((a[k] - m) / sd - (b[k] - m) / sd)
    return total / len(keys)
