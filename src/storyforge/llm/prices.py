"""Cost from API-reported usage with a dated price table (spec section 14)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from typing import Any

import yaml

from storyforge.llm.base import Usage


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_write_5m: float
    cache_write_1h: float
    cache_read: float


@lru_cache(maxsize=1)
def price_table() -> dict[str, Any]:
    text = resources.files("storyforge.llm").joinpath("prices.yaml").read_text("utf-8")
    data: dict[str, Any] = yaml.safe_load(text)
    return data


def prices_as_of() -> str:
    return str(price_table()["as_of"])


def price_for(model: str, *, prompt_tokens: int) -> Price | None:
    entry = price_table()["models"].get(model)
    if entry is None:
        return None
    if "tiers" in entry:
        for tier in entry["tiers"]:
            cap = tier["max_prompt_tokens"]
            if cap is None or prompt_tokens <= cap:
                return Price(**{k: v for k, v in tier.items() if k != "max_prompt_tokens"})
    return Price(**entry)


def cost_usd(model: str, u: Usage, *, batch: bool = False, cache_ttl: str = "5m") -> float | None:
    prompt = u.input_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens
    p = price_for(model, prompt_tokens=prompt)
    if p is None:
        return None
    write = p.cache_write_1h if cache_ttl == "1h" else p.cache_write_5m
    c = (
        u.input_tokens * p.input
        + u.cache_creation_input_tokens * write
        + u.cache_read_input_tokens * p.cache_read
        + u.output_tokens * p.output
    ) / 1_000_000
    mult = float(price_table()["batch_multiplier"]) if batch else 1.0
    return round(c * mult, 6)
