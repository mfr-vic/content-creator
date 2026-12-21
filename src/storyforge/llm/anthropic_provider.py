"""Direct Anthropic adapter (spec section 6).

Structured output goes through ``messages.parse(output_format=Model)``. Adaptive thinking
is on and effort is set explicitly (Opus 5.5 and Haiku 5.5 default to ``medium``).
Output is parsed only when the stop reason is ``end_turn``. For models that support it
(Opus 5.5, Sonnet 5.5) the server-side refusal fallback beta is enabled, so a policy
decline is retried on a fallback model inside the same call; the model that actually
served the call is recorded as ``response_model``. The SDK has no ``temperature`` or
``seed`` parameter on this path, so those are recorded as null.
"""

from __future__ import annotations

from typing import Any

import anthropic

from storyforge.llm.base import CallMeta, LLMOutputError, T, Usage

FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str | None = None, *, refusal_fallback: bool = True) -> None:
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=3, timeout=600.0)
        self.refusal_fallback = refusal_fallback

    def _common(
        self, model: str, system: str, user: str, effort: str, max_tokens: int
    ) -> dict[str, Any]:
        return {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": effort},
            "cache_control": {"type": "ephemeral"},
        }

    def _usage(self, resp: Any, effort: str, max_tokens: int, fallback: bool) -> Usage:
        u = resp.usage
        return Usage(
            model=resp.model,
            request_id=getattr(resp, "_request_id", None),
            stop_reason=resp.stop_reason,
            input_tokens=u.input_tokens,
            output_tokens=u.output_tokens,
            cache_creation_input_tokens=u.cache_creation_input_tokens or 0,
            cache_read_input_tokens=u.cache_read_input_tokens or 0,
            params={
                "effort": effort,
                "max_tokens": max_tokens,
                "thinking": "adaptive",
                "temperature": None,
                "seed": None,
                "refusal_fallback": fallback,
            },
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
        kwargs = self._common(model, system, user, effort, max_tokens)
        fallback = self.refusal_fallback and model in FALLBACK_MODELS
        if fallback:
            resp: Any = self.client.beta.messages.parse(
                **kwargs, output_format=schema, betas=[FALLBACK_BETA], fallbacks="default"
            )
        else:
            resp = self.client.messages.parse(**kwargs, output_format=schema)
        if resp.stop_reason != "end_turn" or resp.parsed_output is None:
            detail = ""
            stop_details = getattr(resp, "stop_details", None)
            if stop_details is not None:
                detail = f"category={getattr(stop_details, 'category', None)}"
            raise LLMOutputError(resp.stop_reason, detail)
        parsed: T = schema.model_validate(resp.parsed_output.model_dump())  # re-validate bounds
        return parsed, self._usage(resp, effort, max_tokens, fallback)

    def text(
        self, *, model: str, system: str, user: str, effort: str, max_tokens: int, meta: CallMeta
    ) -> tuple[str, Usage]:
        resp: Any = self.client.messages.create(
            **self._common(model, system, user, effort, max_tokens)
        )
        if resp.stop_reason != "end_turn":
            raise LLMOutputError(resp.stop_reason)
        text = "".join(b.text for b in resp.content if b.type == "text")
        return text, self._usage(resp, effort, max_tokens, False)

    def count_tokens(self, *, model: str, system: str, user: str) -> int:
        r = self.client.messages.count_tokens(
            model=model, system=system, messages=[{"role": "user", "content": user}]
        )
        return int(r.input_tokens)
