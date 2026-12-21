"""Local models through Ollama's OpenAI-compatible endpoint (``/v1/chat/completions``).

Structured output uses ``response_format`` with a JSON schema; the result is validated again
with pydantic. Effort has no equivalent and is recorded only. The registry marks
``ollama-local`` non-commercial until the chosen model's licence is checked.
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from storyforge.llm.base import CallMeta, LLMOutputError, T, Usage


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def _chat(
        self,
        model: str,
        system: str,
        user: str,
        max_tokens: int,
        response_format: dict[str, Any] | None,
    ) -> tuple[str, Usage]:
        body: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "stream": False,
            "messages": ([{"role": "system", "content": system}] if system else [])
            + [{"role": "user", "content": user}],
        }
        if response_format:
            body["response_format"] = response_format
        r = httpx.post(f"{self.base_url}/chat/completions", json=body, timeout=600)
        r.raise_for_status()
        data = r.json()
        choice = data["choices"][0]
        finish = choice.get("finish_reason")
        if finish not in (None, "stop"):
            raise LLMOutputError("max_tokens" if finish == "length" else finish)
        u = data.get("usage") or {}
        return choice["message"]["content"], Usage(
            model=data.get("model", model),
            stop_reason="end_turn",
            input_tokens=int(u.get("prompt_tokens", 0)),
            output_tokens=int(u.get("completion_tokens", 0)),
            params={"max_tokens": max_tokens},
        )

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
        fmt = {
            "type": "json_schema",
            "json_schema": {
                "name": schema.__name__,
                "schema": schema.model_json_schema(),
                "strict": True,
            },
        }
        text, usage = self._chat(model, system, user, max_tokens, fmt)
        try:
            return schema.model_validate(json.loads(text)), usage
        except (json.JSONDecodeError, ValueError) as e:
            raise LLMOutputError("invalid_json", str(e)[:200]) from e

    def text(
        self, *, model: str, system: str, user: str, effort: str, max_tokens: int, meta: CallMeta
    ) -> tuple[str, Usage]:
        return self._chat(model, system, user, max_tokens, None)

    def count_tokens(self, *, model: str, system: str, user: str) -> int:
        return len(system + user) // 4
