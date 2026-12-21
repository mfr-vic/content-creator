"""LLM provider protocol (spec section 6, LLM provider layer)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMOutputError(RuntimeError):
    """Output unusable: refusal, ``max_tokens`` cut-off, or no parsed output."""

    def __init__(self, stop_reason: str | None, detail: str = "") -> None:
        self.stop_reason = stop_reason
        super().__init__(f"LLM output unusable (stop_reason={stop_reason}) {detail}".strip())


class BudgetExceededError(RuntimeError):
    """The per-run ``max_cost_usd`` guard tripped before a call."""


@dataclass(frozen=True)
class CallMeta:
    """What a provider may know about the call beyond the text (used by fakes)."""

    prompt_id: str
    rendered_prompt_sha256: str
    variables: dict[str, Any] = field(default_factory=dict)


@dataclass
class Usage:
    model: str | None = None  # model the API reports having served
    request_id: str | None = None
    stop_reason: str | None = "end_turn"
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    params: dict[str, str | int | float | bool | None] = field(default_factory=dict)


class LLMProvider(Protocol):
    name: str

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
    ) -> tuple[T, Usage]: ...

    def text(
        self, *, model: str, system: str, user: str, effort: str, max_tokens: int, meta: CallMeta
    ) -> tuple[str, Usage]: ...

    def count_tokens(self, *, model: str, system: str, user: str) -> int: ...
