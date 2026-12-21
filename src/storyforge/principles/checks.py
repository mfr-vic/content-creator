"""Rule evaluators for the critique stage (spec section 8).

Layer 1 (deterministic) and layer 2 (descriptors) are pure functions of the script. Layer 3
reads the LLM judge outputs collected by the critique stage. Every rule whose check kind is
``deterministic``, ``descriptor`` or ``llm_judge`` must have an evaluator here; a test
enforces that.
"""

from __future__ import annotations

import itertools
import statistics
from collections.abc import Callable
from dataclasses import dataclass, field

from storyforge.models.common import BeatSheet, Brief, Script
from storyforge.models.creative import Chosen, RuleResult, RuleStatus
from storyforge.models.llm_io import (
    BeliefTrace,
    DeletionJudgement,
    HookJudgement,
    PayoffJudgement,
    TensionJudgement,
    ValenceJudgement,
)
from storyforge.principles import style as stylemod
from storyforge.principles import text as tx
from storyforge.principles.library import PrincipleLibrary, Rule


@dataclass
class Judges:
    hook: list[HookJudgement] = field(default_factory=list)
    payoff: list[PayoffJudgement] = field(default_factory=list)
    deletion: list[DeletionJudgement] = field(default_factory=list)
    belief: list[BeliefTrace] = field(default_factory=list)
    valence: list[ValenceJudgement] = field(default_factory=list)
    tension: list[TensionJudgement] = field(default_factory=list)


@dataclass
class Subject:
    script: Script
    beats: BeatSheet
    brief: Brief
    chosen: Chosen
    lib: PrincipleLibrary
    wpm: float
    duration_tolerance: float = 0.25
    hook_window_s: float = 3.0
    hook_pass: float = 7.0
    judges: Judges | None = None

    @property
    def narration(self) -> str:
        return self.script.narration

    def tokens(self) -> list[str]:
        return tx.lower_words(self.narration)

    def context(self) -> dict[str, str]:
        return {
            "tension_mode": self.chosen.tension_mode,
            "template": self.chosen.template,
            "arc": self.chosen.arc,
            "operator": "defamiliarize" if self.chosen.banned_words else "none",
        }


Evaluator = Callable[[Subject, Rule], RuleResult]
EVALUATORS: dict[str, Evaluator] = {}


def evaluator(*rule_ids: str) -> Callable[[Evaluator], Evaluator]:
    def deco(fn: Evaluator) -> Evaluator:
        for rid in rule_ids:
            EVALUATORS[rid] = fn
        return fn

    return deco


def result(
    rule: Rule,
    ok: bool | None,
    detail: str = "",
    value: float | None = None,
    spread: float | None = None,
) -> RuleResult:
    status: RuleStatus
    if ok is None:
        status = "not_evaluated"
    elif ok:
        status = "pass"
    else:
        status = "fail" if rule.severity == "reject" else "warn"
    return RuleResult(
        rule_id=rule.id,
        label=rule.label,
        severity=rule.severity,
        status=status,
        detail=detail,
        value=value,
        spread=spread,
    )


def skipped(rule: Rule, detail: str) -> RuleResult:
    return RuleResult(
        rule_id=rule.id, label=rule.label, severity=rule.severity, status="skipped", detail=detail
    )


# --- layer 1: deterministic ----------------------------------------------------------------
@evaluator("script.duration_estimate")
def _duration(s: Subject, rule: Rule) -> RuleResult:
    est = tx.spoken_seconds(s.narration, s.wpm)
    target = s.brief.target_duration_s
    ok = abs(est - target) <= target * s.duration_tolerance
    return result(rule, ok, f"estimated {est:.1f}s at {s.wpm:g} wpm vs target {target:g}s", est)


@evaluator("template.beats_covered")
def _beats_covered(s: Subject, rule: Rule) -> RuleResult:
    beat_ids = [b.id for b in s.beats.beats]
    unknown = sorted({ln.beat_id for ln in s.script.lines} - set(beat_ids))
    order = [beat_ids.index(ln.beat_id) for ln in s.script.lines if ln.beat_id in beat_ids]
    missing = [b for b in beat_ids if b not in {ln.beat_id for ln in s.script.lines}]
    problems = []
    if unknown:
        problems.append(f"lines point at unknown beats {unknown}")
    if order != sorted(order):
        problems.append("lines are out of template order")
    if missing:
        problems.append(f"beats without narration {missing}")
    return result(rule, not problems, "; ".join(problems) or "every beat narrated in order")


@evaluator("payoff.verbatim")
def _payoff_verbatim(s: Subject, rule: Rule) -> RuleResult:
    ok = tx.contains_verbatim(s.narration, s.script.payoff_sentence)
    return result(
        rule, ok, "" if ok else f"payoff not found verbatim: {s.script.payoff_sentence!r}"
    )


@evaluator("payoff.position")
def _payoff_position(s: Subject, rule: Rule) -> RuleResult:
    nar = tx.norm_space(s.narration)
    idx = nar.find(tx.norm_space(s.script.payoff_sentence))
    if idx < 0:
        return result(rule, False, "payoff missing")
    total = tx.spoken_seconds(nar, s.wpm)
    start = tx.spoken_seconds(nar[:idx], s.wpm)
    end = start + tx.spoken_seconds(s.script.payoff_sentence, s.wpm)
    ok = start >= 0.6 * total and end <= total - 2.0 + 1e-9 if total > 4 else True
    return result(
        rule,
        ok,
        f"payoff at {start:.1f}-{end:.1f}s of {total:.1f}s (estimated)",
        start / total if total else None,
    )


@evaluator("hook.first_3_seconds")
def _hook_first(s: Subject, rule: Rule) -> RuleResult:
    first = s.script.lines[0].text if s.script.lines else ""
    first_sentence = (tx.sentences(first) or [""])[0]
    est = tx.spoken_seconds(first_sentence, s.wpm)
    return result(
        rule,
        est <= s.hook_window_s,
        f"first sentence takes ~{est:.1f}s (window {s.hook_window_s:g}s)",
        est,
    )


@evaluator("hook.specificity")
def _hook_specific(s: Subject, rule: Rule) -> RuleResult:
    hook = " ".join(ln.text for ln in s.script.lines if _beat_fn(s, ln.beat_id) == "hook")
    hook = hook or (s.script.lines[0].text if s.script.lines else "")
    concrete = s.lib.lexicon("concrete")
    anchors = tx.proper_nouns(hook) | {w for w in tx.lower_words(hook) if w in concrete}
    anchors |= {w for w in tx.words(hook) if any(c.isdigit() for c in w)}
    return result(rule, bool(anchors), f"anchors: {sorted(anchors)[:6]}", 2.0 if anchors else 0.0)


@evaluator("hook.banned_phrases")
def _banned_phrases(s: Subject, rule: Rule) -> RuleResult:
    low = s.narration.lower()
    hits = sorted(p for p in s.lib.lexicon("banned_phrases") if p in low)
    return result(rule, not hits, f"found {hits}" if hits else "none")


@evaluator("chekhov.setup_before_payoff")
def _setup_before_payoff(s: Subject, rule: Rule) -> RuleResult:
    nar = tx.norm_space(s.narration)
    idx = nar.find(tx.norm_space(s.script.payoff_sentence))
    if idx < 0:
        return result(rule, False, "payoff missing")
    before = set(tx.lower_words(nar[:idx]))
    needed = tx.proper_nouns(s.script.payoff_sentence) - set(tx.lower_words(s.brief.topic))
    missing = sorted(w for w in needed if w not in before)
    return result(rule, not missing, f"introduced only at the payoff: {missing}" if missing else "")


@evaluator("chekhov.loose_element")
def _loose(s: Subject, rule: Rule) -> RuleResult:
    lines = s.script.lines
    half = max(1, len(lines) // 2)
    first = tx.proper_nouns(" ".join(ln.text for ln in lines[:half]))
    later_text = " ".join(
        (ln.text + " " + (ln.visual_intent or "") + " " + (ln.on_screen_text or ""))
        for ln in lines[half:]
    )
    later = set(tx.lower_words(later_text))
    loose = sorted(e for e in first if e not in later)
    return result(rule, not loose, f"set up and never paid off: {loose}" if loose else "")


@evaluator("causal.but_so")
def _but_so(s: Subject, rule: Rule) -> RuleResult:
    n = tx.norm_space(s.narration).lower().count("and then")
    return result(rule, n == 0, f"'and then' appears {n} time(s)", float(n))


@evaluator("style.hard_rules")
def _style_hard(s: Subject, rule: Rule) -> RuleResult:
    card = s.lib.styles.get(s.chosen.style_card)
    if card is None:
        return result(rule, False, f"unknown style card {s.chosen.style_card}")
    rules = stylemod.effective_hard_rules(card, s.chosen.transformed_rule)
    fails = [r for r in rules if not stylemod.check_hard_rule(r, s.script, s.lib, s.brief.topic)]
    conformance = 1 - len(fails) / len(rules) if rules else 1.0
    return result(
        rule, not fails, f"failed: {fails}" if fails else f"{len(rules)} rules held", conformance
    )


@evaluator("style.soft_targets")
def _style_soft(s: Subject, rule: Rule) -> RuleResult:
    card = s.lib.styles.get(s.chosen.style_card)
    if card is None:
        return result(rule, None, "unknown style card")
    measured = stylemod.measure(s.script, s.lib, s.wpm)
    inside, details = 0, []
    for name, tgt in card.soft_targets.items():
        v = measured.get(name)
        if v is None:
            continue
        ok = abs(v - tgt.target) <= tgt.tolerance
        inside += ok
        if not ok:
            details.append(f"{name}={v:.2f} (target {tgt.target}±{tgt.tolerance})")
    share = inside / len(card.soft_targets) if card.soft_targets else 1.0
    return result(rule, share >= 0.5, "; ".join(details) or "all inside band", share)


@evaluator("defamiliarize.banned_words")
def _banned_words(s: Subject, rule: Rule) -> RuleResult:
    banned = {w.lower() for w in s.chosen.banned_words}
    if not banned:
        return skipped(rule, "operator off")
    hits = sorted({w for w in s.tokens() if w in banned})
    return result(rule, not hits, f"used banned words {hits}" if hits else "")


@evaluator("mm.signal_sparse")
def _signal(s: Subject, rule: Rule) -> RuleResult:
    heavy = [
        ln.id for ln in s.script.lines if ln.on_screen_text and len(tx.words(ln.on_screen_text)) > 4
    ]
    return result(rule, not heavy, f"on-screen emphasis too long in {heavy}" if heavy else "")


@evaluator("mm.one_idea_per_beat")
def _one_idea(s: Subject, rule: Rule) -> RuleResult:
    crowded = [ln.id for ln in s.script.lines if len(tx.sentences(ln.text)) > 2]
    return result(
        rule, not crowded, f"lines with more than two sentences: {crowded}" if crowded else ""
    )


@evaluator("mm.conversational")
def _conversational(s: Subject, rule: Rule) -> RuleResult:
    toks = s.tokens()
    personal = tx.rate(toks, {"i", "we", "you", "your", "our", "my", "us", "you're", "we're"})
    contractions = len(tx.CONTRACTION.findall(s.narration)) / max(1, len(tx.sentences(s.narration)))
    return result(
        rule,
        personal > 0.01,
        f"personal-pronoun rate {personal:.3f}, contractions per sentence {contractions:.2f}",
        personal,
    )


@evaluator("ethics.negativity")
def _negativity(s: Subject, rule: Rule) -> RuleResult:
    neg = s.lib.lexicon("negative")
    r = tx.rate(s.tokens(), neg)
    return result(
        rule, r <= float(rule.check.params.get("max_rate", 0.04)), f"negative-word rate {r:.3f}", r
    )


@evaluator("template.in_medias_res")
def _imr(s: Subject, rule: Rule) -> RuleResult:
    idx = [b.story_time_index for b in s.beats.beats]
    if any(i is None for i in idx):
        return skipped(rule, "beats carry no story_time_index")
    ints = [i for i in idx if i is not None]
    return result(rule, ints[0] != min(ints), f"story order {ints}")


# --- layer 2: descriptors ------------------------------------------------------------------
def _segments_rates(s: Subject, vocab: set[str], n: int) -> list[float]:
    return [tx.rate(seg, vocab) for seg in tx.segments(s.tokens(), n)]


def _arc_gate(s: Subject, rule: Rule) -> RuleResult | None:
    min_words = int(rule.check.params.get("min_words", 150))
    if len(s.tokens()) < min_words:
        return skipped(rule, f"script under {min_words} words (arc.never_gate)")
    return None


@evaluator("arc.staging_falls")
def _staging(s: Subject, rule: Rule) -> RuleResult:
    if (g := _arc_gate(s, rule)) is not None:
        return g
    rates = _segments_rates(s, s.lib.lexicon("staging"), int(rule.check.params.get("segments", 3)))
    sl = tx.slope(tx.zscore(rates))
    return result(rule, sl < 0, f"staging rates {[round(r, 3) for r in rates]}", sl)


@evaluator("arc.plot_rises")
def _plot(s: Subject, rule: Rule) -> RuleResult:
    if (g := _arc_gate(s, rule)) is not None:
        return g
    rates = _segments_rates(
        s, s.lib.lexicon("plot_progression"), int(rule.check.params.get("segments", 3))
    )
    sl = tx.slope(tx.zscore(rates))
    return result(rule, sl > 0, f"plot-progression rates {[round(r, 3) for r in rates]}", sl)


@evaluator("arc.tension_peak")
def _tension_peak(s: Subject, rule: Rule) -> RuleResult:
    if (g := _arc_gate(s, rule)) is not None:
        return g
    n = int(rule.check.params.get("segments", 3))
    rates = _segments_rates(s, s.lib.lexicon("cognitive_tension"), n)
    peak = rates.index(max(rates))
    tpl = s.lib.templates.get(s.chosen.template)
    story = tpl.story if tpl else True
    ok = 0 < peak < n - 1 if story else peak == n - 1
    want = "a middle segment" if story else "the last segment"
    return result(rule, ok, f"peak in segment {peak + 1} of {n}; want {want}", float(peak))


@evaluator("emo.declared_arc_matches")
def _arc_match(s: Subject, rule: Rule) -> RuleResult:
    from storyforge.principles.arcs import classify_arc  # noqa: PLC0415

    if not s.judges or not s.judges.valence:
        return result(rule, None, "no valence ratings")
    by_beat = _mean_valence(s.judges.valence, [b.id for b in s.beats.beats])
    if len(by_beat) < 3:
        return skipped(rule, "fewer than 3 rated beats")
    label, best, margin = classify_arc(by_beat, s.lib.arcs)
    ambiguous = best < 0.6 or margin < 0.15
    arc_def = s.lib.arcs.get(s.chosen.arc)
    if arc_def and len(by_beat) < arc_def.min_beats:
        return skipped(rule, f"{s.chosen.arc} needs at least {arc_def.min_beats} beats")
    ok = label == s.chosen.arc and not ambiguous
    return result(
        rule,
        ok,
        f"measured {label} (r={best:.2f}, margin {margin:.2f})"
        + ("; ambiguous" if ambiguous else ""),
        best,
    )


@evaluator("emo.raters_agree")
def _raters(s: Subject, rule: Rule) -> RuleResult:
    if not s.judges or len(s.judges.valence) < 2:
        return result(rule, None, "single rater only; arc marked unverified")
    ids = [b.id for b in s.beats.beats]
    signs = []
    for v in s.judges.valence:
        series = _mean_valence([v], ids)
        if len(series) >= 2:
            signs.append((series[-1] - series[0]) >= 0)
    ok = len(set(signs)) <= 1
    return result(rule, ok, f"first-to-last change signs across samples: {signs}")


def _mean_valence(samples: list[ValenceJudgement], beat_ids: list[str]) -> list[float]:
    per: dict[str, list[float]] = {}
    for sample in samples:
        for b in sample.beats:
            per.setdefault(b.beat_id, []).append(min(9.0, max(1.0, b.valence)))
    return [statistics.fmean(per[b]) for b in beat_ids if b in per]


# --- layer 3: LLM judges -------------------------------------------------------------------
def _spread(values: list[float]) -> float:
    return round(max(values) - min(values), 3) if values else 0.0


def _hook_item(attr: str) -> Evaluator:
    def fn(s: Subject, rule: Rule) -> RuleResult:
        if not s.judges or not s.judges.hook:
            return result(rule, None, "no hook judgements")
        vals = [min(2.0, max(0.0, float(getattr(h, attr)))) for h in s.judges.hook]
        mean = statistics.fmean(vals)
        return result(rule, mean >= 1.0, f"mean {mean:.2f} of 2", mean, _spread(vals))

    return fn


EVALUATORS["hook.single_question"] = _hook_item("single_question")
EVALUATORS["hook.forward_reference"] = _hook_item("forward_reference")
EVALUATORS["hook.resolvable"] = _hook_item("resolvable")


@evaluator("hook.partial_knowledge")
def _partial(s: Subject, rule: Rule) -> RuleResult:
    if not s.judges or not s.judges.hook:
        return result(rule, None, "no hook judgements")
    probs = [min(1.0, max(0.0, h.guess_probability)) for h in s.judges.hook]
    p = statistics.fmean(probs)
    lo, hi = rule.check.params.get("band", [0.2, 0.7])
    return result(
        rule, lo <= p <= hi, f"judge guess probability {p:.2f} (band {lo}-{hi})", p, _spread(probs)
    )


def hook_total(s: Subject) -> tuple[float, float]:
    """Rubric total 0..10: four judged items plus the deterministic specificity item."""
    if s.judges is None or not s.judges.hook:
        raise ValueError("hook_total needs hook judgements")
    spec_rule = s.lib.rules.get("hook.specificity")
    spec = _hook_specific(s, spec_rule).value if spec_rule else 0.0
    totals = []
    for h in s.judges.hook:
        items = [
            h.single_question,
            h.forward_reference,
            h.resolvable,
            2.0 if 0.2 <= h.guess_probability <= 0.7 else max(0.0, min(2.0, h.partial_knowledge)),
        ]
        totals.append(sum(min(2.0, max(0.0, float(v))) for v in items) + (spec or 0.0))
    return statistics.fmean(totals), _spread(totals)


@evaluator("hook.rubric_total")
def _rubric(s: Subject, rule: Rule) -> RuleResult:
    if not s.judges or not s.judges.hook:
        return result(rule, None, "no hook judgements")
    total, spread = hook_total(s)
    pass_at = float(rule.check.params.get("pass", s.hook_pass))
    return result(
        rule, total >= pass_at, f"hook rubric {total:.1f}/10 (pass {pass_at:g})", total, spread
    )


@evaluator("payoff.answers_question")
def _answers(s: Subject, rule: Rule) -> RuleResult:
    if not s.judges or not s.judges.payoff:
        return result(rule, None, "no payoff judgements")
    votes = [p.answers_question for p in s.judges.payoff]
    ok = sum(votes) > len(votes) / 2
    return result(
        rule,
        ok,
        f"{sum(votes)}/{len(votes)} judges say the payoff answers the hook",
        sum(votes) / len(votes),
    )


@evaluator("mm.coherence_deletion")
def _deletion(s: Subject, rule: Rule) -> RuleResult:
    if not s.judges or not s.judges.deletion:
        return result(rule, None, "no deletion test")
    removable = sorted({i for d in s.judges.deletion for i in d.removable_line_ids})
    return result(rule, not removable, f"removable lines: {removable}" if removable else "")


def _tension_vote(s: Subject, rule: Rule) -> RuleResult:
    if not s.judges or not s.judges.tension:
        return result(rule, None, "no tension judgements")
    votes = [t.passes for t in s.judges.tension]
    return result(rule, sum(votes) > len(votes) / 2, s.judges.tension[0].justification[:200])


for _rid in ("tension.suspense", "tension.curiosity", "tension.surprise"):
    EVALUATORS[_rid] = _tension_vote


@evaluator("tension.belief_trace")
def _belief(s: Subject, rule: Rule) -> RuleResult:
    if s.chosen.tension_mode == "none":
        return skipped(rule, "tension mode none: a flat trace is expected")
    if not s.judges or not s.judges.belief:
        return result(rule, None, "no belief trace")
    ids = [b.id for b in s.beats.beats]
    per: dict[str, list[float]] = {}
    for t in s.judges.belief:
        for bp in t.trace:
            per.setdefault(bp.beat_id, []).append(min(1.0, max(0.0, bp.probability)))
    series = [statistics.fmean(per[b]) for b in ids if b in per]
    if len(series) < 2:
        return result(rule, None, "trace too short")
    if s.chosen.tension_mode == "surprise":
        jump = max(abs(b - a) for a, b in itertools.pairwise(series))
        return result(rule, jump >= 0.4, f"largest belief change {jump:.2f}", jump)
    if s.chosen.tension_mode == "suspense":
        mid = series[:-1]
        ok = all(0.25 <= p <= 0.75 for p in mid)
        return result(rule, ok, f"trace {[round(p, 2) for p in series]}")
    return result(rule, True, f"trace {[round(p, 2) for p in series]}")


def _beat_fn(s: Subject, beat_id: str) -> str | None:
    for b in s.beats.beats:
        if b.id == beat_id:
            return b.function
    return None


CHECKED_KINDS = ("deterministic", "descriptor", "llm_judge")


def evaluate(s: Subject) -> list[RuleResult]:
    out = []
    ctx = s.context()
    for rule in s.lib.rules.values():
        if rule.check.kind not in CHECKED_KINDS:
            continue
        if not rule.applies(ctx):
            out.append(skipped(rule, f"applies only when {rule.applies_when}"))
            continue
        fn = EVALUATORS.get(rule.id)
        out.append(fn(s, rule) if fn else result(rule, None, "no evaluator"))
    return out


def blocking(results: list[RuleResult]) -> list[str]:
    return [r.rule_id for r in results if r.severity == "reject" and r.status == "fail"]
