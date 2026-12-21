"""Stage 3: critique. Check the script against the principles library and revise it.

Cheapest layer first: deterministic rules, measured descriptors, then LLM judges (several
samples each, justification before score, spread stored). A script that fails the payoff
verbatim or entailment checks is regenerated from the script prompt instead of patched;
other blocking failures get one revision call per round. After the configured number of
rounds the stage fails with the unmet rules.
"""

from __future__ import annotations

from typing import Literal

from storyforge.models.common import BeatSheet, Brief, Script
from storyforge.models.creative import Chosen, CritiqueReport, CritiqueRound, Revision, RuleResult
from storyforge.models.llm_io import (
    BeliefTrace,
    DeletionJudgement,
    HookJudgement,
    PayoffJudgement,
    ScriptDraft,
    TensionJudgement,
    ValenceJudgement,
)
from storyforge.pipeline.context import StageContext, StageFailedError
from storyforge.principles.checks import Judges, Subject, blocking, evaluate
from storyforge.stages.script import draft_script, prompt_vars, to_script

REGENERATE_ON = {"payoff.verbatim", "payoff.answers_question"}
MAX_LINE_CHARS = 400  # judges see capped text (verbosity bias control)


def _lines(script: Script) -> list[dict[str, str]]:
    return [
        {"id": ln.id, "beat_id": ln.beat_id, "text": ln.text[:MAX_LINE_CHARS]}
        for ln in script.lines
    ]


def _beats_with_text(script: Script, sheet: BeatSheet) -> list[dict[str, str]]:
    return [
        {
            "id": b.id,
            "function": b.function,
            "text": " ".join(ln.text for ln in script.lines if ln.beat_id == b.id)[:800],
        }
        for b in sheet.beats
    ]


def run_judges(ctx: StageContext, script: Script, sheet: BeatSheet, chosen: Chosen) -> Judges:
    s = ctx.settings
    n = max(1, s.critique.judge_samples)
    model, effort = s.llm.critique_model, s.llm.critique_effort
    hook_beats = [b.id for b in sheet.beats if b.function == "hook"]
    hook_text = " ".join(ln.text for ln in script.lines if ln.beat_id in hook_beats)
    j = Judges()
    for k in range(n):
        common = {"sample": k + 1}
        j.hook.append(
            ctx.llm.structured(
                "critique/hook_judge",
                HookJudgement,
                model=model,
                effort=effort,
                variables={**common, "hook_text": hook_text or script.lines[0].text},
            )
        )
        j.payoff.append(
            ctx.llm.structured(
                "critique/payoff_nli",
                PayoffJudgement,
                model=model,
                effort=effort,
                variables={
                    **common,
                    "hook_question": script.hook_question,
                    "payoff_sentence": script.payoff_sentence,
                },
            )
        )
        if chosen.tension_mode != "none":
            mode = ctx.principles.tension_modes[chosen.tension_mode]
            j.tension.append(
                ctx.llm.structured(
                    "critique/tension_judge",
                    TensionJudgement,
                    model=model,
                    effort=effort,
                    variables={
                        **common,
                        "mode": mode.id,
                        "definition": mode.definition,
                        "lines": _lines(script),
                    },
                )
            )
            j.belief.append(
                ctx.llm.structured(
                    "critique/belief_trace",
                    BeliefTrace,
                    model=model,
                    effort=effort,
                    variables={
                        **common,
                        "beats": _beats_with_text(script, sheet),
                        "outcome": script.payoff_sentence,
                    },
                )
            )
        if k < 2:
            j.valence.append(
                ctx.llm.structured(
                    "critique/beat_valence",
                    ValenceJudgement,
                    model=model,
                    effort=effort,
                    variables={**common, "beats": _beats_with_text(script, sheet)},
                )
            )
    j.deletion.append(
        ctx.llm.structured(
            "critique/deletion_test",
            DeletionJudgement,
            model=model,
            effort=effort,
            variables={"lines": _lines(script), "payoff_sentence": script.payoff_sentence},
        )
    )
    return j


def _details(results: list[RuleResult], ids: list[str]) -> list[str]:
    return [f"{r.rule_id}: {r.detail}" for r in results if r.rule_id in ids]


def run(ctx: StageContext) -> None:
    s = ctx.settings
    brief = ctx.load("prepare", "brief.json", Brief)
    chosen = ctx.load("ideate", "chosen.json", Chosen)
    sheet = ctx.load("script", "beats.json", BeatSheet)
    script = ctx.load("script", "script.json", Script)
    lib = ctx.principles

    rounds: list[CritiqueRound] = []
    revisions: list[Revision] = []
    max_rounds = max(0, s.critique.max_rounds)
    results: list[RuleResult] = []
    block: list[str] = []
    for rnd in range(1, max_rounds + 2):
        judges = run_judges(ctx, script, sheet, chosen)
        subject = Subject(
            script=script,
            beats=sheet,
            brief=brief,
            chosen=chosen,
            lib=lib,
            wpm=s.script.words_per_minute,
            duration_tolerance=s.script.duration_tolerance,
            hook_window_s=s.verify.hook_window_s,
            hook_pass=s.critique.hook_pass,
            judges=judges,
        )
        results = evaluate(subject)
        block = blocking(results)
        rounds.append(CritiqueRound(round=rnd, results=results, blocking=block))
        ctx.log.info("critique.round.finished", round=rnd, blocking=block)
        if not block or rnd > max_rounds:
            break
        feedback = _details(results, block)
        before = script.title
        action: Literal["revise", "regenerate"]
        if set(block) & REGENERATE_ON:
            script, problems = draft_script(ctx, brief, chosen, sheet, feedback=feedback)
            if problems:
                ctx.warn("regenerated script has structural problems: " + "; ".join(problems))
            action = "regenerate"
        else:
            draft = ctx.llm.structured(
                "critique/revise",
                ScriptDraft,
                model=s.llm.script_model,
                effort=s.llm.script_effort,
                variables={
                    **prompt_vars(ctx, brief, chosen, sheet),
                    "script_json": script.model_dump_json(indent=2),
                    "failed": feedback,
                },
            )
            script = to_script(draft, ctx, chosen)
            action = "revise"
        revisions.append(
            Revision(
                round=rnd,
                reason=block,
                action=action,
                title_before=before,
                title_after=script.title,
            )
        )
        ctx.write(f"script.r{rnd}.json", script)

    report = CritiqueReport(rounds=rounds, passed=not block, final_blocking=block)
    ctx.write("critique.v1.json", report)
    ctx.write_obj("revisions.json", [r.model_dump(mode="json") for r in revisions])
    warns = [r.rule_id for r in results if r.status == "warn"]
    for w in warns:
        ctx.warn(f"rule {w} warned")
    ctx.decide(
        "critique.result",
        "passed" if not block else "failed",
        f"{len(rounds)} round(s); {len(warns)} warning(s)",
        principle_refs=sorted({r.rule_id for r in results if r.status in ("pass", "warn", "fail")}),
    )
    if block:
        raise StageFailedError(
            "critique",
            f"unmet rules after {len(rounds)} round(s): " + "; ".join(_details(results, block)),
        )
    ctx.write("script.json", script)
