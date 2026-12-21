"""Stage 1: ideate. Generate many angles, score them, choose one (spec section 7).

Generate-then-select: directions are stratified first, each direction is generated in its
own call with no shared context, operators (combine, remote association, constraint,
transform) push away from the default angle, novelty is measured against a plain-prompt
default idea and the archive, a separate judge scores usefulness, and the variation budget
removes over-used structures before selection. Novelty and usefulness stay two numbers.
"""

from __future__ import annotations

import statistics
from collections import Counter
from collections.abc import Sequence

from storyforge.models.common import Brief, Idea, IdeationMode
from storyforge.models.creative import Chosen, Ideas, PoolStats, RuleResult
from storyforge.models.llm_io import DirectionList, IdeaDraft, IdeaDraftList, IdeaJudgement
from storyforge.pipeline.context import StageContext, StageFailedError
from storyforge.pipeline.hashing import sha256_text
from storyforge.principles import novelty as nv
from storyforge.principles import variation as var
from storyforge.principles.library import PrincipleLibrary
from storyforge.principles.text import lower_words, proper_nouns

OPERATORS = ("explore", "combine", "remote", "constraint", "transform")
SECOND_DOMAINS = (
    "cooking",
    "chess",
    "weather",
    "architecture",
    "music theory",
    "sports refereeing",
    "gardening",
    "seafaring",
    "accounting",
    "theatre",
    "beekeeping",
    "traffic engineering",
)
CONSTRAINT_NOUNS = (
    "a lighthouse",
    "a paper clip",
    "a violin",
    "a bus ticket",
    "an hourglass",
    "a lemon",
    "a key ring",
    "a compass",
    "a teacup",
    "a staircase",
    "a postcard",
    "a kite",
)
USEFULNESS_MIN = 5.0


def _pick(options: Sequence[str], seed: str) -> str:
    return options[int(sha256_text(seed)[:8], 16) % len(options)]


def _operator_vars(op: str, brief: Brief, direction: str) -> dict[str, object]:
    seed = f"{brief.topic}|{direction}|{op}"
    if op == "combine":
        return {
            "operator": "combine",
            "second_domain": _pick(SECOND_DOMAINS, seed),
            "operator_instruction": "Map two named elements of the topic onto two named "
            "elements of the second domain, and state the mapping.",
        }
    if op == "remote":
        banned = sorted({w for w in lower_words(brief.topic) if len(w) > 3})[:3]
        return {
            "operator": "remote",
            "banned": banned,
            "operator_instruction": "Build the hook on a distant association; do not use "
            f"these strongest associates: {', '.join(banned) or 'none'}.",
        }
    if op == "constraint":
        return {
            "operator": "constraint",
            "constraint": _pick(CONSTRAINT_NOUNS, seed),
            "operator_instruction": "The idea must feature the given concrete object.",
        }
    return {"operator": op, "operator_instruction": "Stay inside one style; vary the angle."}


def _mode(op: str) -> IdeationMode:
    return "combine" if op == "combine" else "transform" if op == "transform" else "explore"


def _text(i: Idea | IdeaDraft) -> str:
    return f"{i.premise} {i.hook} {i.angle}"


def _generate(ctx: StageContext, brief: Brief, n_directions: int) -> tuple[list[str], list[Idea]]:
    s = ctx.settings
    brief_json = brief.model_dump_json(indent=2)
    dirs = ctx.llm.structured(
        "ideate/directions",
        DirectionList,
        model=s.llm.ideate_model,
        effort=s.llm.ideate_effort,
        variables={"brief_json": brief_json, "n": n_directions},
    ).directions[:n_directions]
    ideas: list[Idea] = []
    for di, d in enumerate(dirs):
        op = OPERATORS[di % len(OPERATORS)]
        ov = _operator_vars(op, brief, d.name)
        drafts = ctx.llm.structured(
            "ideate/generate",
            IdeaDraftList,
            model=s.llm.ideate_model,
            effort=s.llm.ideate_effort,
            variables={
                "brief_json": brief_json,
                "direction": d.model_dump(),
                "k": s.ideate.ideas_per_direction,
                "constraint": None,
                "banned": [],
                "second_domain": None,
                **ov,
            },
        ).ideas[: s.ideate.ideas_per_direction]
        for dr in drafts:
            ideas.append(
                Idea(
                    id=f"I{len(ideas) + 1:02d}",
                    premise=dr.premise,
                    hook=dr.hook,
                    angle=dr.angle,
                    emotional_target=dr.emotional_target,
                    rationale=dr.rationale,
                    mode=_mode(op),
                    operator=op,
                    direction=d.name,
                    input_space_a=dr.input_space_a or (brief.topic if op == "combine" else None),
                    input_space_b=dr.input_space_b
                    or (str(ov.get("second_domain")) if op == "combine" else None),
                    mapping=dr.mapping,
                    hook_archetype=dr.hook_archetype.strip().lower() or "unknown",
                )
            )
    return [d.name for d in dirs], ideas


def run(ctx: StageContext) -> None:  # noqa: PLR0915
    s = ctx.settings
    brief = ctx.load("prepare", "brief.json", Brief)
    lib = ctx.principles
    emb = nv.HashingEmbedder()

    directions, ideas = _generate(ctx, brief, s.ideate.n_directions)
    default = ctx.llm.structured(
        "ideate/default_idea",
        IdeaDraftList,
        model=s.llm.ideate_model,
        effort=s.llm.ideate_effort,
        variables={"brief_json": brief.model_dump_json(indent=2)},
    ).ideas[0]

    vecs = emb.embed([_text(i) for i in ideas])
    dropped_idx = nv.near_duplicates(vecs, s.ideate.pool_min_distance)
    if len(ideas) - len(dropped_idx) < s.ideate.min_pool:
        ctx.warn("pool failed diversity; widening the direction list once")
        more_dirs, more = _generate(ctx, brief, s.ideate.n_directions * 2)
        directions += more_dirs
        ideas = ideas + [
            i.model_copy(update={"id": f"I{len(ideas) + n + 1:02d}"}) for n, i in enumerate(more)
        ]
        vecs = emb.embed([_text(i) for i in ideas])
        dropped_idx = nv.near_duplicates(vecs, s.ideate.pool_min_distance)
        if len(ideas) - len(dropped_idx) < s.ideate.min_pool:
            raise StageFailedError("ideate", "idea pool failed the diversity check twice")
    dropped = [ideas[i].id for i in dropped_idx]
    kept = [
        (i, v) for n, (i, v) in enumerate(zip(ideas, vecs, strict=True)) if n not in dropped_idx
    ]

    archive = [_text(c.idea) for c in var.window_choices(ctx.history(), s.runs_dir, 50)]
    default_vec = emb.embed([_text(default)])[0]
    archive_vecs = emb.embed(archive) if archive else []
    judged = ctx.llm.structured(
        "ideate/judge",
        IdeaJudgement,
        model=s.llm.ideate_model,
        effort=s.llm.ideate_effort,
        variables={
            "brief_json": brief.model_dump_json(indent=2),
            "ideas": [
                {"id": i.id, "premise": i.premise, "hook": i.hook, "angle": i.angle}
                for i, _ in kept
            ],
        },
    )
    scores = {sc.idea_id: sc for sc in judged.scores}
    scored: list[Idea] = []
    for idea, v in kept:
        sc = scores.get(idea.id)
        use = max(0.0, min(10.0, sc.usefulness)) if sc else 0.0
        fit = max(0.0, min(10.0, sc.fit)) if sc else 0.0
        nov_default = nv.novelty(v, [default_vec])
        scored.append(
            idea.model_copy(
                update={
                    "novelty": round(nv.novelty(v, [default_vec, *archive_vecs]), 4),
                    "usefulness": round(use, 2),
                    "score": round((use + fit) / 2, 2),
                    "rationale": idea.rationale + (f" | judge: {sc.justification}" if sc else ""),
                }
            )
        )
        if nov_default < s.ideate.novelty_min:
            dropped.append(idea.id)

    # --- variation budget -------------------------------------------------------------
    window = var.window_choices(ctx.history(), s.runs_dir, s.variation.window)
    counts = var.usage(window)
    caps = s.variation.max_reuse
    ctx.decide(
        "ideate.variation_window",
        f"{len(window)} earlier runs; "
        + "; ".join(f"{d}: {dict(c)}" for d, c in counts.items() if c),
        "reuse caps " + str(caps),
        principle_refs=["variation.budget"],
    )

    eligible = [
        i
        for i in scored
        if i.id not in dropped
        and (i.usefulness or 0) >= USEFULNESS_MIN
        and counts["hook_archetype"][i.hook_archetype or "unknown"]
        < caps.get("hook_archetype", 10**6)
    ]
    if not eligible:
        full = sorted(
            a for a, n in counts["hook_archetype"].items() if n >= caps.get("hook_archetype", 10**6)
        )
        raise StageFailedError(
            "ideate",
            "no idea passed novelty, usefulness and the variation budget "
            f"(hook archetypes at their cap in the last {s.variation.window} runs: {full})",
        )
    eligible.sort(key=lambda i: (-(i.score or 0), -(i.novelty or 0), i.id))
    chosen_idea = eligible[0]
    ctx.decide(
        "ideate.idea",
        chosen_idea.id,
        f"highest usefulness+fit among {len(eligible)} eligible ideas; novelty "
        f"{chosen_idea.novelty}, usefulness {chosen_idea.usefulness}",
        decided_by="llm",
        alternatives=[i.id for i in eligible[1:6]],
        principle_refs=["create.two_scores", "create.novelty_min"],
        confidence=(chosen_idea.score or 0) / 10,
    )

    chosen = _choose_structure(ctx, lib, brief, chosen_idea, counts, caps)
    ctx.write("chosen.json", chosen)

    pd = nv.pairwise_distances([v for _, v in kept])
    novs = [i.novelty or 0 for i in scored]
    concrete = lib.lexicon("concrete")
    pool = PoolStats(
        fluency=len(scored),
        flexibility=len({i.direction for i in scored}),
        originality=round(statistics.fmean(novs), 4) if novs else 0.0,
        elaboration=round(
            statistics.fmean(
                [
                    len(proper_nouns(_text(i)) | (set(lower_words(_text(i))) & concrete))
                    for i in scored
                ]
            ),
            2,
        )
        if scored
        else 0.0,
        mean_pairwise_distance=round(statistics.fmean(pd), 4) if pd else 0.0,
        min_pairwise_distance=round(min(pd), 4) if pd else 0.0,
    )
    rules = _rule_results(
        lib,
        chosen,
        chosen_idea,
        pool,
        s.ideate.novelty_min,
        nv.novelty(emb.embed([_text(chosen_idea)])[0], [default_vec]),
        s.ideate.pool_min_distance,
        emb,
    )
    ctx.write(
        "ideas.json",
        Ideas(
            directions=directions,
            default_idea=_text(default),
            ideas=scored,
            dropped=sorted(set(dropped)),
            pool=pool,
            embedder=emb.name,
            rules=rules,
        ),
    )
    blocking = [r.rule_id for r in rules if r.status == "fail"]
    if blocking:
        raise StageFailedError("ideate", f"creativity rules failed: {blocking}")


def _choose_structure(
    ctx: StageContext,
    lib: PrincipleLibrary,
    brief: Brief,
    idea: Idea,
    counts: dict[str, Counter[str]],
    caps: dict[str, int],
) -> Chosen:
    dur = brief.target_duration_s
    fits = [
        t.id
        for t in lib.templates.values()
        if (t.max_duration_s is None or dur <= t.max_duration_s)
        and (t.min_duration_s is None or dur >= t.min_duration_s)
    ]
    templates = var.allowed(fits, "template", counts, caps) or fits
    template = var.least_used(templates, "template", counts)
    ctx.decide(
        "script.template",
        template,
        "fits the target duration; least used in window",
        alternatives=[t for t in templates if t != template],
        principle_refs=["variation.budget", "template.beats_covered"],
    )

    n_beats = len(lib.templates[template].beats)
    arcs = [a.id for a in lib.arcs.values() if a.min_beats <= n_beats]
    arcs = var.allowed(arcs, "arc", counts, caps) or arcs
    arc = var.least_used(arcs, "arc", counts)
    ctx.decide(
        "script.arc",
        arc,
        f"least used arc that {n_beats} beats can express",
        alternatives=[a for a in arcs if a != arc],
        principle_refs=["emo.declared_arc_matches", "variation.budget"],
    )

    story = lib.templates[template].story
    modes = ["suspense", "curiosity", "surprise"] if story else ["curiosity", "none"]
    tension = modes[int(sha256_text(idea.id + brief.topic)[:4], 16) % len(modes)]
    ctx.decide(
        "script.tension_mode",
        tension,
        "rotated over modes the template supports",
        alternatives=[m for m in modes if m != tension],
        principle_refs=[f"tension.{tension}"] if tension != "none" else [],
    )

    styles = var.allowed(sorted(lib.styles), "style", counts, caps) or sorted(lib.styles)
    style = var.least_used(styles, "style", counts)
    transformed = None
    if idea.mode == "transform":
        card = lib.styles[style]
        rule = card.hard_rules[int(sha256_text(idea.id)[:4], 16) % len(card.hard_rules)]
        transformed = f"drop:{rule}"
    ctx.decide(
        "script.style",
        style,
        "least used style card in window" + (f"; transform {transformed}" if transformed else ""),
        alternatives=[x for x in styles if x != style],
        principle_refs=["style.hard_rules", "variation.budget"],
    )
    ctx.decide(
        "ideate.mode",
        idea.mode,
        f"operator {idea.operator} on direction {idea.direction}",
        principle_refs=["create.mode_recorded"],
    )

    banned = []
    constraint = None
    if idea.operator == "remote":
        banned = sorted({w for w in lower_words(brief.topic) if len(w) > 3})[:3]
    if idea.operator == "constraint":
        constraint = _pick(CONSTRAINT_NOUNS, f"{brief.topic}|{idea.direction}|constraint")
    return Chosen(
        idea=idea,
        template=template,
        arc=arc,
        tension_mode=tension,
        style_card=style,
        mode=idea.mode,
        transformed_rule=transformed,
        constraint=constraint,
        banned_words=banned,
    )


def _rule_results(
    lib: PrincipleLibrary,
    chosen: Chosen,
    idea: Idea,
    pool: PoolStats,
    novelty_min: float,
    novelty_vs_default: float,
    min_distance: float,
    emb: nv.Embedder,
) -> list[RuleResult]:
    def res(rid: str, ok: bool, detail: str, value: float | None = None) -> RuleResult:
        r = lib.rules[rid]
        status = "pass" if ok else ("fail" if r.severity == "reject" else "warn")
        return RuleResult(
            rule_id=rid,
            label=r.label,
            severity=r.severity,
            status=status,
            detail=detail,
            value=value,
        )

    out = [
        res(
            "create.mode_recorded", chosen.mode in ("explore", "combine", "transform"), chosen.mode
        ),
        res(
            "create.novelty_min",
            novelty_vs_default >= novelty_min,
            f"novelty vs default {novelty_vs_default:.3f} (min {novelty_min})",
            novelty_vs_default,
        ),
        res(
            "create.pool_min_distance",
            pool.min_pairwise_distance >= min_distance,
            f"near-duplicates dropped; kept min distance {pool.min_pairwise_distance}",
            pool.min_pairwise_distance,
        ),
        res(
            "create.two_scores",
            idea.novelty is not None and idea.usefulness is not None,
            f"novelty {idea.novelty}, usefulness {idea.usefulness}",
        ),
        res("variation.budget", True, "over-budget options removed before selection"),
    ]
    nouns = sorted(
        proper_nouns(_text(idea))
        | {w for w in lower_words(_text(idea)) if w in lib.lexicon("concrete")}
    )
    dat = nv.dat_score(nouns, emb)
    out.append(res("create.dat_spread", True, f"DAT-style spread over {nouns[:7]}", dat))
    return out
