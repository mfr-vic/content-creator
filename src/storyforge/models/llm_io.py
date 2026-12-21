"""LLM-facing output contracts.

Kept small and separate from the storage models: constrained decoding may not enforce
numeric bounds, so these carry no ``ge``/``le`` constraints and every value is validated
again (clamped or rejected) after parsing (spec section 5).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class LLMOut(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- prepare -------------------------------------------------------------------------------
class ExtractedFact(LLMOut):
    fact: str
    source_index: int  # index into the numbered source list; -1 = from the topic itself


class BriefDraft(LLMOut):
    audience: str
    key_facts: list[ExtractedFact]
    constraints: list[str]


# --- ideate --------------------------------------------------------------------------------
class Direction(LLMOut):
    name: str
    axis: str  # audience, emotion, scale, time frame, antagonist, medium metaphor
    description: str


class DirectionList(LLMOut):
    directions: list[Direction]


class IdeaDraft(LLMOut):
    premise: str
    hook: str
    angle: str
    emotional_target: str
    hook_archetype: str
    rationale: str
    input_space_a: str | None = None
    input_space_b: str | None = None
    mapping: str | None = None


class IdeaDraftList(LLMOut):
    ideas: list[IdeaDraft]


class IdeaScore(LLMOut):
    idea_id: str
    justification: str  # written before the score
    usefulness: float  # 0..10
    fit: float  # 0..10


class IdeaJudgement(LLMOut):
    scores: list[IdeaScore]


# --- script --------------------------------------------------------------------------------
class DraftLine(LLMOut):
    beat_id: str
    text: str
    visual_intent: str
    on_screen_text: str | None = None


class ScriptDraft(LLMOut):
    title: str
    hook_question: str
    payoff_sentence: str
    lines: list[DraftLine]


# --- critique judges -------------------------------------------------------------------------
class HookJudgement(LLMOut):
    justification: str
    implied_questions: list[str]
    top_guess: str
    guess_probability: float  # 0..1
    single_question: float  # 0..2
    partial_knowledge: float  # 0..2
    specificity: float  # 0..2
    forward_reference: float  # 0..2
    resolvable: float  # 0..2


class PayoffJudgement(LLMOut):
    justification: str
    answers_question: bool


class DeletionJudgement(LLMOut):
    justification: str
    removable_line_ids: list[str]


class BeatProbability(LLMOut):
    beat_id: str
    probability: float  # 0..1, viewer's estimate that the stated outcome happens


class BeliefTrace(LLMOut):
    outcome: str
    justification: str
    trace: list[BeatProbability]


class BeatValence(LLMOut):
    beat_id: str
    valence: float  # 1..9


class ValenceJudgement(LLMOut):
    justification: str
    beats: list[BeatValence]


class TensionJudgement(LLMOut):
    justification: str
    passes: bool
