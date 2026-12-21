"""Build the stage's LLM client from settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from storyforge.llm.base import LLMProvider
from storyforge.llm.client import LLMClient
from storyforge.llm.prompts import PromptLibrary

if TYPE_CHECKING:
    from storyforge.pipeline.context import StageContext


def make_provider(ctx: StageContext) -> LLMProvider:
    s = ctx.settings
    p = s.llm.provider
    if p == "fake":
        from storyforge.llm.fake import DemoLLM  # noqa: PLC0415

        return DemoLLM()
    if p == "fixture":
        from storyforge.llm.fake import FixtureLLM  # noqa: PLC0415

        return FixtureLLM(s.llm.fixtures_dir)
    if p == "ollama":
        from storyforge.llm.ollama_provider import OllamaProvider  # noqa: PLC0415

        return OllamaProvider(s.llm.ollama_base_url)
    from storyforge.llm.anthropic_provider import AnthropicProvider  # noqa: PLC0415

    key = s.anthropic_api_key.get_secret_value() if s.anthropic_api_key else None
    return AnthropicProvider(key, refusal_fallback=s.llm.refusal_fallback)


def make_llm_client(ctx: StageContext) -> LLMClient:
    s = ctx.settings
    return LLMClient(
        provider=make_provider(ctx),
        prompts=PromptLibrary(s.prompts_dir),
        stage=ctx.name,
        llm_dir=ctx.run.llm,
        max_cost_usd=s.max_cost_usd,
        spent_usd=ctx.spent_usd,
        record=ctx.record_llm,
        default_max_tokens=s.llm.max_tokens,
        fixtures_dir=s.llm.fixtures_dir,
        record_fixtures=s.llm.record,
    )
