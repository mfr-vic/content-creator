"""Library integrity plus the demo LLM against every template x style combination."""

from __future__ import annotations

import itertools

import pytest

from storyforge.llm.base import CallMeta
from storyforge.llm.fake import DemoLLM, demo_script
from storyforge.models.common import Brief, Idea, Script, ScriptLine
from storyforge.models.creative import Chosen
from storyforge.models.llm_io import HookJudgement, PayoffJudgement
from storyforge.principles import style as stylemod
from storyforge.principles.checks import (
    CHECKED_KINDS,
    EVALUATORS,
    Judges,
    Subject,
    blocking,
    evaluate,
)
from storyforge.principles.library import PrincipleLibrary
from storyforge.stages.script import build_beats

BRIEF = Brief(
    topic="Why octopuses have three hearts",
    audience="curious adults",
    platform="youtube_shorts",
    target_duration_s=45,
    key_facts=["Octopuses have three hearts."],
)
IDEA = Idea(id="I01", premise="p", hook="h", angle="a", emotional_target="awe", rationale="r")


def test_every_checked_rule_has_an_evaluator(lib: PrincipleLibrary) -> None:
    missing = [
        r.id for r in lib.rules.values() if r.check.kind in CHECKED_KINDS and r.id not in EVALUATORS
    ]
    assert missing == []


def test_template_shares_sum_to_one_and_open_on_a_hook(lib: PrincipleLibrary) -> None:
    for t in lib.templates.values():
        assert abs(sum(b.share for b in t.beats) - 1) < 1e-6, t.id
        assert t.beats[0].function == "hook", t.id


def test_labels_are_f_p_or_l(lib: PrincipleLibrary) -> None:
    for r in lib.rules.values():
        assert r.label.split("/")[0] in {"F", "P", "L"}, r.id


def test_hard_rules_all_have_checkers(lib: PrincipleLibrary) -> None:
    for card in lib.styles.values():
        for h in card.hard_rules:
            assert h in stylemod.HARD_RULE_CHECKS, (card.id, h)


def _judges(script: Script) -> Judges:
    demo = DemoLLM()
    hook = HookJudgement.model_validate(demo._critique_hook_judge({}))
    pay = PayoffJudgement.model_validate(demo._critique_payoff_nli({}))
    return Judges(hook=[hook], payoff=[pay])


@pytest.mark.parametrize(
    "template,style",
    list(
        itertools.product(
            [
                "hook_turn_payoff",
                "aristotle",
                "freytag",
                "todorov",
                "labov",
                "kishotenketsu",
                "propp_lite",
                "monomyth_lite",
                "in_medias_res",
                "explainer",
            ],
            ["plainspoken", "field_notes", "deadpan", "ledger"],
        )
    ),
)
def test_demo_script_passes_blocking_rules(
    lib: PrincipleLibrary, template: str, style: str
) -> None:
    tpl = lib.templates[template]
    arc = next(a for a in lib.arcs.values() if a.min_beats <= len(tpl.beats))
    chosen = Chosen(
        idea=IDEA,
        template=template,
        arc=arc.id,
        tension_mode="none",
        style_card=style,
        mode="explore",
    )
    sheet = build_beats(lib, chosen, BRIEF.target_duration_s)
    card = lib.styles[style]
    v = {
        "brief": BRIEF.model_dump(mode="json"),
        "beats": [
            {**b.model_dump(mode="json"), "share": tb.share}
            for b, tb in zip(sheet.beats, tpl.beats, strict=True)
        ],
        "style": {"hard_rules": stylemod.effective_hard_rules(card, None)},
        "banned_words": [],
        "target_words": round(45 * 155 / 60),
    }
    draft = demo_script(v)
    script = Script(
        title=draft["title"],
        hook_question=draft["hook_question"],
        payoff_sentence=draft["payoff_sentence"],
        lines=[
            ScriptLine(id=f"L{i + 1:03d}", beat_id=ln["beat_id"], text=ln["text"])
            for i, ln in enumerate(draft["lines"])
        ],
    )
    subject = Subject(
        script=script,
        beats=sheet,
        brief=BRIEF,
        chosen=chosen,
        lib=lib,
        wpm=155,
        judges=_judges(script),
    )
    results = evaluate(subject)
    assert blocking(results) == [], [r for r in results if r.status == "fail"]


def test_demo_llm_refuses_unknown_prompt() -> None:
    from storyforge.llm.base import LLMOutputError
    from storyforge.models.llm_io import BriefDraft

    with pytest.raises(LLMOutputError):
        DemoLLM().structured(
            model="m",
            system="",
            user="",
            schema=BriefDraft,
            effort="low",
            max_tokens=10,
            meta=CallMeta("nope/nothing", "0" * 64, {}),
        )
