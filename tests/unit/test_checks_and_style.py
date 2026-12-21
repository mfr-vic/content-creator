from storyforge.models.common import Brief, Idea, Script, ScriptLine
from storyforge.models.creative import Chosen
from storyforge.principles import style as stylemod
from storyforge.principles.checks import Subject, evaluate
from storyforge.principles.library import PrincipleLibrary
from storyforge.stages.script import build_beats

BRIEF = Brief(
    topic="paperclips",
    audience="a",
    platform="youtube_shorts",
    target_duration_s=20,
    key_facts=["x"],
)
IDEA = Idea(id="I01", premise="p", hook="h", angle="a", emotional_target="awe", rationale="r")


def _script(*texts: str, payoff: str = "The answer is 3 bends.") -> Script:
    return Script(
        title="t",
        hook_question="Why?",
        payoff_sentence=payoff,
        lines=[
            ScriptLine(id=f"L{i + 1:03d}", beat_id=f"B{min(i + 1, 3)}", text=t)
            for i, t in enumerate(texts)
        ],
    )


def _results(lib: PrincipleLibrary, script: Script, style: str = "plainspoken") -> dict[str, str]:
    chosen = Chosen(
        idea=IDEA,
        template="hook_turn_payoff",
        arc="rags_to_riches",
        tension_mode="none",
        style_card=style,
        mode="explore",
    )
    sheet = build_beats(lib, chosen, 20)
    s = Subject(script=script, beats=sheet, brief=BRIEF, chosen=chosen, lib=lib, wpm=155)
    return {r.rule_id: r.status for r in evaluate(s)}


def test_payoff_must_be_verbatim(lib: PrincipleLibrary) -> None:
    ok = _results(lib, _script("You see 1 clip?", "You bend it twice.", "The answer is 3 bends."))
    assert ok["payoff.verbatim"] == "pass"
    bad = _results(lib, _script("You see 1 clip?", "You bend it.", "It is about bends."))
    assert bad["payoff.verbatim"] == "fail"


def test_and_then_is_flagged(lib: PrincipleLibrary) -> None:
    r = _results(
        lib, _script("You see 1 clip?", "You bend it and then it snaps.", "The answer is 3 bends.")
    )
    assert r["causal.but_so"] == "warn"


def test_beats_out_of_order_fail(lib: PrincipleLibrary) -> None:
    s = Script(
        title="t",
        hook_question="q",
        payoff_sentence="The answer is 3 bends.",
        lines=[
            ScriptLine(id="L001", beat_id="B2", text="You see 1."),
            ScriptLine(id="L002", beat_id="B1", text="You see 2."),
            ScriptLine(id="L003", beat_id="B3", text="The answer is 3 bends."),
        ],
    )
    assert _results(lib, s)["template.beats_covered"] == "fail"


def test_hard_rules(lib: PrincipleLibrary) -> None:
    s = _script("You see 1 clip?", "Wow, look at this!", "The answer is 3 bends.")
    assert not stylemod.check_hard_rule("no_exclamation_marks", s, lib, "x")
    assert not stylemod.check_hard_rule("second_person_throughout", s, lib, "x")
    assert not stylemod.check_hard_rule("every_line_has_a_number", s, lib, "x")
    q = _script("You see 1 clip?", "Why 2?", "The answer is 3 bends.")
    assert not stylemod.check_hard_rule("no_questions_after_hook", q, lib, "x")


def test_transform_drops_or_inverts_one_rule(lib: PrincipleLibrary) -> None:
    card = lib.styles["plainspoken"]
    assert "second_person_throughout" not in stylemod.effective_hard_rules(
        card, "drop:second_person_throughout"
    )
    inv = stylemod.effective_hard_rules(card, "invert:second_person_throughout")
    assert "no_second_person" in inv and "second_person_throughout" not in inv
