"""Offline providers: ``DemoLLM`` (provider ``fake``) and ``FixtureLLM`` (provider ``fixture``).

DemoLLM writes deterministic, rule-abiding output from the prompt variables alone, so the
whole pipeline can run with no network and no key: it reads the beat sheet, the style card's
hard rules, the target word count and the banned words, and writes a script that satisfies
them. It exists to exercise the plumbing; its prose is deliberately plain.

FixtureLLM replays recorded responses keyed by ``(prompt_id, rendered prompt SHA-256)`` and
fails on an unknown key, so a prompt change without re-recording is caught in CI.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from storyforge.llm.base import CallMeta, LLMOutputError, T, Usage

BANKS = [
    ["lantern", "harbor", "copper", "orchard", "glacier", "satchel"],
    ["signal", "ledger", "pigeon", "furnace", "compass", "meadow"],
    ["violin", "quarry", "ribbon", "tunnel", "beacon", "pebble"],
    ["market", "anchor", "candle", "falcon", "garden", "kettle"],
    ["rocket", "saddle", "thimble", "window", "basket", "marble"],
    ["mirror", "cactus", "pepper", "button", "hammer", "island"],
    ["wagon", "trumpet", "spider", "pocket", "silver", "tomato"],
    ["bridge", "turtle", "carpet", "helmet", "pillow", "lemon"],
]
ARCHETYPES = ["question", "number", "contrast", "secret", "claim", "mistake", "list", "challenge"]
AXES = ["audience", "emotion", "scale", "time frame", "antagonist", "medium metaphor"]
SECOND = ["you", "your"]
VISUALS = [
    "ocean waves close up",
    "city street at night",
    "hands writing notes",
    "forest light through trees",
    "clock gears turning",
    "crowd walking past",
]


def _h(*parts: Any) -> int:
    return int(
        hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest(), 16
    )


def _topic(v: dict[str, Any]) -> str:
    brief = v.get("brief")
    if isinstance(brief, dict):
        return str(brief.get("topic", "this"))
    bj = v.get("brief_json")
    if isinstance(bj, str):
        try:
            return str(json.loads(bj).get("topic", "this"))
        except json.JSONDecodeError:
            pass
    return str(v.get("topic", "this"))


def _short(topic: str, n: int = 3) -> str:
    words = [w for w in topic.replace("?", "").split() if w.isalpha() or w.isalnum()]
    return " ".join(words[:n]).lower() or "this"


class DemoLLM:
    name = "fake"

    def structured(
        self,
        *,
        model: str,
        system: str,
        user: str,
        schema: type[T],
        effort: str,
        max_tokens: int,
        meta: CallMeta,
    ) -> tuple[T, Usage]:
        fn = getattr(self, "_" + meta.prompt_id.replace("/", "_"), None)
        if fn is None:
            raise LLMOutputError("demo", f"DemoLLM has no response for {meta.prompt_id}")
        data = fn(meta.variables)
        usage = Usage(
            model=f"demo-{model}",
            stop_reason="end_turn",
            input_tokens=len(user) // 4,
            output_tokens=len(json.dumps(data)) // 4,
            params={"effort": effort, "max_tokens": max_tokens},
        )
        return schema.model_validate(data), usage

    def text(
        self, *, model: str, system: str, user: str, effort: str, max_tokens: int, meta: CallMeta
    ) -> tuple[str, Usage]:
        return "demo", Usage(model=f"demo-{model}")

    def count_tokens(self, *, model: str, system: str, user: str) -> int:
        return len(system + user) // 4

    # --- prepare / ideate ----------------------------------------------------------------
    def _prepare_brief(self, v: dict[str, Any]) -> dict[str, Any]:
        topic = v["topic"]
        facts = [
            {"fact": f"{topic} has 3 parts that most people never notice.", "source_index": -1}
        ]
        for i, src in enumerate(v.get("sources") or []):
            first = str(src.get("text", src) if isinstance(src, dict) else src).split(".")[0]
            if first.strip():
                facts.append({"fact": first.strip()[:200] + ".", "source_index": i})
        return {
            "audience": v.get("default_audience") or "curious general audience",
            "key_facts": facts,
            "constraints": ["no medical, legal or financial advice"],
        }

    def _ideate_directions(self, v: dict[str, Any]) -> dict[str, Any]:
        n = int(v.get("n", 8))
        return {
            "directions": [
                {
                    "name": f"direction {i + 1}: {AXES[i % len(AXES)]}",
                    "axis": AXES[i % len(AXES)],
                    "description": f"Look at the topic through its {AXES[i % len(AXES)]}.",
                }
                for i in range(n)
            ]
        }

    def _ideate_generate(self, v: dict[str, Any]) -> dict[str, Any]:
        d = v["direction"]
        k = int(v.get("k", 2))
        seed = _h(d["name"], v.get("operator"))
        ideas = []
        for j in range(k):
            bank = BANKS[(seed + j * 3) % len(BANKS)]
            a, b, c = (bank[(seed + j + x) % len(bank)] for x in (0, 2, 4))
            ideas.append(
                {
                    "premise": f"A {a} and a {b} explain the {c} side of the topic.",
                    "hook": f"Why does every {a} hide a {c}?",
                    "angle": f"{d['axis']} seen through a {b}",
                    "emotional_target": ["awe", "amusement"][j % 2],
                    "hook_archetype": ARCHETYPES[(seed + j) % len(ARCHETYPES)],
                    "rationale": f"Concrete objects ({a}, {b}) make the {d['axis']} angle visible.",
                    "input_space_a": None,
                    "input_space_b": v.get("second_domain"),
                    "mapping": f"{a} maps to the cause, {c} to the effect"
                    if v.get("operator") == "combine"
                    else None,
                }
            )
        return {"ideas": ideas}

    def _ideate_default_idea(self, v: dict[str, Any]) -> dict[str, Any]:
        t = _short(_topic(v), 6)
        return {
            "ideas": [
                {
                    "premise": f"An overview of {t}.",
                    "hook": f"Here is everything about {t}.",
                    "angle": "general overview",
                    "emotional_target": "interest",
                    "hook_archetype": "overview",
                    "rationale": "the obvious first idea",
                }
            ]
        }

    def _ideate_judge(self, v: dict[str, Any]) -> dict[str, Any]:
        out = []
        for idea in v["ideas"]:
            h = _h(idea["id"]) % 30
            out.append(
                {
                    "idea_id": idea["id"],
                    "justification": "Concrete, answerable in one sentence, fits the brief.",
                    "usefulness": 6 + h / 10,
                    "fit": 6 + (h % 7) / 2,
                }
            )
        return {"scores": out}

    # --- script --------------------------------------------------------------------------
    def _script_draft(self, v: dict[str, Any]) -> dict[str, Any]:
        return demo_script(v)

    def _critique_revise(self, v: dict[str, Any]) -> dict[str, Any]:
        return demo_script(v)

    # --- judges --------------------------------------------------------------------------
    def _critique_hook_judge(self, v: dict[str, Any]) -> dict[str, Any]:
        return {
            "justification": "One concrete question with a number; a guess is possible.",
            "implied_questions": ["What explains the number in the hook?"],
            "top_guess": "a hidden mechanism",
            "guess_probability": 0.45,
            "single_question": 2,
            "partial_knowledge": 2,
            "specificity": 2,
            "forward_reference": 2,
            "resolvable": 2,
        }

    def _critique_payoff_nli(self, v: dict[str, Any]) -> dict[str, Any]:
        return {
            "justification": "The payoff names the cause the hook asks about.",
            "answers_question": True,
        }

    def _critique_deletion_test(self, v: dict[str, Any]) -> dict[str, Any]:
        return {
            "justification": "Each line carries a step the payoff depends on.",
            "removable_line_ids": [],
        }

    def _critique_tension_judge(self, v: dict[str, Any]) -> dict[str, Any]:
        return {
            "justification": f"The script withholds the answer as {v.get('mode')} requires.",
            "passes": True,
        }

    def _critique_belief_trace(self, v: dict[str, Any]) -> dict[str, Any]:
        beats = v["beats"]
        n = len(beats)
        trace = [
            {"beat_id": b["id"], "probability": 0.9 if i == n - 1 else (0.3 + 0.1 * (i % 3))}
            for i, b in enumerate(beats)
        ]
        return {
            "outcome": v.get("outcome", ""),
            "justification": "Uncertain until the payoff.",
            "trace": trace,
        }

    def _critique_beat_valence(self, v: dict[str, Any]) -> dict[str, Any]:
        beats = v["beats"]
        return {
            "justification": "Neutral start, a dip at the turn, a lift at the payoff.",
            "beats": [
                {
                    "beat_id": b["id"],
                    "valence": {
                        "hook": 5,
                        "setup": 5,
                        "escalation": 4,
                        "turn": 3,
                        "payoff": 7,
                        "cta": 7,
                    }.get(b.get("function"), 5),
                }
                for b in beats
            ],
        }


QUESTION_WORDS = ("why", "how", "what", "when", "where", "who", "does", "do", "is", "are", "can")
BODY = [
    "{P} pass it {n} times a day.",
    "{Pp} clue {n} sits in plain sight.",
    "{P} might miss step {n}.",
    "{Pp} step {n} changes the picture.",
    "{P} can check step {n} in seconds.",
    "{P} see it {n} times and never ask.",
]


def topic_parts(topic: str) -> tuple[str, str]:
    """(question word or "", core phrase) from a topic like "Why octopuses have three hearts"."""
    words = topic.strip().rstrip("?.!").split()
    if words and words[0].lower() in QUESTION_WORDS:
        return words[0].lower(), " ".join(words[1:]).lower() or "this"
    return "", " ".join(words).lower() or "this"


def demo_script(v: dict[str, Any]) -> dict[str, Any]:
    """A plain script that satisfies the hard rules, beats and word target it is given."""
    rules = set(v["style"]["hard_rules"])
    banned = {w.lower() for w in v.get("banned_words") or []}
    you = "no_second_person" not in rules
    pron, poss = ("You", "Your") if you else ("People", "The")
    qword, core = topic_parts(str(v["brief"]["topic"]))
    beats = v["beats"]
    target = int(v.get("target_words", 110))
    hook_q = f"{qword.capitalize()} {core}?" if qword else f"What is behind {core}?"
    payoff = "It comes down to 1 simple reason, not luck."

    def clean(text: str) -> str:
        return " ".join("thing" if w.strip(".,").lower() in banned else w for w in text.split())

    def body(i: int) -> str:
        return clean(BODY[i % len(BODY)].format(P=pron, Pp=poss, n=i + 2))

    lines: list[dict[str, Any]] = []
    payoff_idx = max(i for i, b in enumerate(beats) if b["function"] in ("payoff", "cta"))
    counter = 0
    for bi, b in enumerate(beats):
        budget = max(6, round(target * float(b.get("share", 1 / len(beats)))))
        parts: list[str] = []
        if bi == 0:
            parts += [f"{pron} get 1 clue.", hook_q]
            budget -= 4 + len(hook_q.split())
        if bi == payoff_idx:
            budget -= len(payoff.split()) + 6
        while budget > 3:
            sent = body(counter)
            parts.append(sent)
            counter += 1
            budget -= len(sent.split())
        if bi == payoff_idx:
            parts += [payoff, f"{pron} now know all 3 steps."]
        for k in range(0, len(parts), 2):  # one or two sentences per line
            lines.append(
                {
                    "beat_id": b["id"],
                    "text": " ".join(parts[k : k + 2]),
                    "visual_intent": VISUALS[len(lines) % len(VISUALS)],
                    "on_screen_text": None,
                }
            )
    lines[0]["on_screen_text"] = "1 CLUE"
    return {
        "title": f"{core[:1].upper()}{core[1:]}: the short answer",
        "hook_question": hook_q,
        "payoff_sentence": payoff,
        "lines": lines,
    }


class FixtureLLM:
    name = "fixture"

    def __init__(self, root: Path) -> None:
        self.root = root

    def structured(
        self,
        *,
        model: str,
        system: str,
        user: str,
        schema: type[T],
        effort: str,
        max_tokens: int,
        meta: CallMeta,
    ) -> tuple[T, Usage]:
        from storyforge.llm.client import fixture_path  # noqa: PLC0415

        path = fixture_path(self.root, meta.prompt_id, meta.rendered_prompt_sha256)
        if not path.exists():
            raise LLMOutputError(
                "fixture_missing",
                f"no fixture for {meta.prompt_id} at {path}; record with "
                "STORYFORGE_LLM__RECORD=1 against a real provider",
            )
        data = json.loads(path.read_text("utf-8"))
        return schema.model_validate(data), Usage(model=f"fixture-{model}")

    def text(
        self, *, model: str, system: str, user: str, effort: str, max_tokens: int, meta: CallMeta
    ) -> tuple[str, Usage]:
        raise LLMOutputError("fixture_missing", "text fixtures are not supported")

    def count_tokens(self, *, model: str, system: str, user: str) -> int:
        return len(system + user) // 4
