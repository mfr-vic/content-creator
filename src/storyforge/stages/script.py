"""Stage 2: script. Beat sheet from the template, then narration lines (spec section 7).

Checks here are structural only: schema valid, every line belongs to a beat, estimated
spoken duration within tolerance, payoff sentence present verbatim. One redraft with the
failures as feedback, then the stage fails. Rule checks belong to critique.
"""

from __future__ import annotations

from typing import Any

from storyforge.models.common import Beat, BeatSheet, Brief, Script, ScriptLine
from storyforge.models.creative import Chosen
from storyforge.models.llm_io import ScriptDraft
from storyforge.pipeline.context import StageContext, StageFailedError
from storyforge.principles import style as stylemod
from storyforge.principles import text as tx
from storyforge.principles.library import PrincipleLibrary

HOOK_RUBRIC = (
    "Hook rubric (0-2 each): implies exactly one question; gives enough for a guess but not "
    "the answer; carries a concrete anchor (number, named thing, object); at most one "
    "unresolved reference that the script resolves later; the question has a one-sentence "
    "answer the script delivers."
)


def build_beats(lib: PrincipleLibrary, chosen: Chosen, duration: float) -> BeatSheet:
    tpl = lib.templates[chosen.template]
    beats, t = [], 0.0
    for i, b in enumerate(tpl.beats):
        end = duration if i == len(tpl.beats) - 1 else round(t + b.share * duration, 3)
        beats.append(
            Beat(
                id=f"B{i + 1}",
                function=b.function,
                name=b.name,
                summary=f"{b.name.replace('_', ' ')} ({b.function})",
                target_start_s=round(t, 3),
                target_end_s=end,
            )
        )
        t = end
    return BeatSheet(
        idea_id=chosen.idea.id,
        structure=tpl.id,
        arc=chosen.arc,
        tension_mode=chosen.tension_mode,
        beats=beats,
    )


def prompt_vars(
    ctx: StageContext, brief: Brief, chosen: Chosen, sheet: BeatSheet
) -> dict[str, Any]:
    lib = ctx.principles
    card = lib.styles[chosen.style_card]
    hard = stylemod.effective_hard_rules(card, chosen.transformed_rule)
    sources = "\n\n".join(
        (ctx.run.file("prepare", f"sources/{src.excerpt_sha256}.txt").read_text("utf-8"))
        for src in brief.sources
        if ctx.run.file("prepare", f"sources/{src.excerpt_sha256}.txt").exists()
    )
    tpl = lib.templates[chosen.template]
    return {
        "brief_json": brief.model_dump_json(indent=2),
        "brief": brief.model_dump(mode="json"),
        "idea": chosen.idea.model_dump(mode="json"),
        "beats": [
            {**b.model_dump(mode="json"), "share": tb.share}
            for b, tb in zip(sheet.beats, tpl.beats, strict=True)
        ],
        "arc": lib.arcs[chosen.arc].model_dump(mode="json"),
        "tension": lib.tension_modes[chosen.tension_mode].model_dump(mode="json"),
        "style": {
            "id": card.id,
            "description": card.description,
            "hard_rules": hard,
            "soft_targets": {k: v.model_dump() for k, v in card.soft_targets.items()},
        },
        "constraint": chosen.constraint,
        "banned_words": chosen.banned_words,
        "hook_rubric": HOOK_RUBRIC,
        "research_text": sources,
        "target_words": round(brief.target_duration_s * ctx.settings.script.words_per_minute / 60),
    }


def to_script(draft: ScriptDraft, ctx: StageContext, chosen: Chosen) -> Script:
    s = ctx.settings
    lines = [
        ScriptLine(
            id=f"L{i + 1:03d}",
            beat_id=dl.beat_id.strip(),
            text=dl.text.strip(),
            voice=s.tts.voice,
            speed=s.tts.speed,
            visual_intent=dl.visual_intent.strip(),
            on_screen_text=(dl.on_screen_text or "").strip() or None,
        )
        for i, dl in enumerate(draft.lines)
        if dl.text.strip()
    ]
    return Script(
        title=draft.title.strip(),
        lines=lines,
        hook_question=draft.hook_question.strip(),
        payoff_sentence=draft.payoff_sentence.strip(),
        style_card_id=chosen.style_card,
        transformed_rule=chosen.transformed_rule,
    )


def structural_problems(
    script: Script, sheet: BeatSheet, brief: Brief, wpm: float, tolerance: float
) -> list[str]:
    problems = []
    ids = {b.id for b in sheet.beats}
    if not script.lines:
        problems.append("no narration lines")
    stray = sorted({ln.beat_id for ln in script.lines} - ids)
    if stray:
        problems.append(f"lines reference unknown beats {stray}; use only {sorted(ids)}")
    est = tx.spoken_seconds(script.narration, wpm)
    if abs(est - brief.target_duration_s) > brief.target_duration_s * tolerance:
        target_words = round(brief.target_duration_s * wpm / 60)
        problems.append(
            f"narration is {len(tx.words(script.narration))} words (~{est:.0f}s); "
            f"aim for about {target_words} words"
        )
    if not tx.contains_verbatim(script.narration, script.payoff_sentence):
        problems.append("payoff_sentence must appear verbatim in one narration line")
    return problems


def draft_script(
    ctx: StageContext,
    brief: Brief,
    chosen: Chosen,
    sheet: BeatSheet,
    feedback: list[str] | None = None,
) -> tuple[Script, list[str]]:
    s = ctx.settings
    variables = {**prompt_vars(ctx, brief, chosen, sheet), "feedback": feedback or []}
    draft = ctx.llm.structured(
        "script/draft",
        ScriptDraft,
        model=s.llm.script_model,
        effort=s.llm.script_effort,
        variables=variables,
    )
    script = to_script(draft, ctx, chosen)
    return script, structural_problems(
        script, sheet, brief, s.script.words_per_minute, s.script.duration_tolerance
    )


def run(ctx: StageContext) -> None:
    brief = ctx.load("prepare", "brief.json", Brief)
    chosen = ctx.load("ideate", "chosen.json", Chosen)
    sheet = build_beats(ctx.principles, chosen, brief.target_duration_s)
    ctx.write("beats.json", sheet)

    script, problems = draft_script(ctx, brief, chosen, sheet)
    ctx.write("script.v1.json", script)
    if problems:
        ctx.warn("draft 1 failed structural checks: " + "; ".join(problems))
        script, problems = draft_script(ctx, brief, chosen, sheet, feedback=problems)
        ctx.write("script.v2.json", script)
    if problems:
        raise StageFailedError("script", "; ".join(problems))
    ctx.write("script.json", script)
    hook = script.lines[0].text
    ctx.decide(
        "script.hook.choice",
        hook,
        f"opening line; question: {script.hook_question}",
        decided_by="llm",
        principle_refs=["hook.rubric_total", "hook.first_3_seconds"],
    )
    ctx.decide(
        "script.payoff",
        script.payoff_sentence,
        "answers the hook question verbatim",
        decided_by="llm",
        principle_refs=["payoff.verbatim", "payoff.answers_question"],
    )
