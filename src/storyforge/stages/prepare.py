"""Stage 0: prepare. Topic in, brief with facts and sources out. No brief, no script.

Sources are user-supplied files (``--source``) for now; the spec leaves the fetcher open.
Every source is sanitised, stored by hash with ``trust: untrusted``, and passed to the LLM
inside an ``untrusted_research`` block with no tools.
"""

from __future__ import annotations

import html
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from storyforge.models.common import Brief, Source
from storyforge.models.llm_io import BriefDraft
from storyforge.pipeline.context import StageContext, StageFailedError
from storyforge.pipeline.hashing import normalise_text, sha256_text

MAX_SOURCE_CHARS = 12_000
INPUT_FILE = "input.json"  # by the CLI: {topic, brief_file, sources} (copies under inputs/)
_CONTROL = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_TAGS = re.compile(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", re.DOTALL | re.IGNORECASE)


def sanitise(text: str, cap: int = MAX_SOURCE_CHARS) -> str:
    """Strip HTML, scripts, zero-width and bidirectional control characters; cap length."""
    t = _TAGS.sub(" ", text)
    t = html.unescape(t)
    t = _CONTROL.sub("", t)
    t = re.sub(r"[ \t]+", " ", normalise_text(t))
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t[:cap]


def run(ctx: StageContext) -> None:
    inp = json.loads((ctx.run.root / INPUT_FILE).read_text("utf-8"))
    topic: str = inp["topic"]
    s = ctx.settings
    if inp.get("brief_file"):
        brief = Brief.model_validate_json((ctx.run.root / inp["brief_file"]).read_text("utf-8"))
        ctx.decide(
            "prepare.audience",
            brief.audience,
            "taken from the supplied brief file",
            decided_by="human",
        )
    else:
        brief = _from_topic(ctx, topic, [ctx.run.root / p for p in inp.get("sources", [])])
    if not brief.key_facts:
        raise StageFailedError("prepare", "the brief has no key facts (no brief, no script)")
    if brief.target_duration_s > s.video.max_duration_s:
        raise StageFailedError("prepare", "target duration above the 180 s platform ceiling")
    ctx.decide(
        "prepare.duration",
        f"{brief.target_duration_s:g}s",
        "configured default; keeps the video a Short on every platform",
        decided_by="rule",
        principle_refs=["mm.captions_lore"],
    )
    ctx.write("brief.json", brief)


def _from_topic(ctx: StageContext, topic: str, source_files: list[Path]) -> Brief:
    s = ctx.settings
    sources: list[Source] = []
    texts: list[dict[str, object]] = []
    for i, p in enumerate(source_files):
        text = sanitise(p.read_text("utf-8", errors="replace"))
        digest = sha256_text(text)
        ctx.out(f"sources/{digest}.txt").write_text(text, "utf-8")
        sources.append(
            Source(
                url=p.resolve().as_uri(),
                title=p.name,
                retrieved_at=datetime.now(UTC),
                excerpt_sha256=digest,
            )
        )
        texts.append({"index": i, "title": p.name, "text": text})
    draft = ctx.llm.structured(
        "prepare/brief",
        BriefDraft,
        model=s.llm.ideate_model,
        effort=s.llm.ideate_effort,
        variables={
            "topic": topic,
            "platform": s.script.default_platform,
            "target_duration_s": s.script.default_duration_s,
            "default_audience": s.script.default_audience,
            "sources": texts,
        },
    )
    facts = [
        f.fact.strip()
        for f in draft.key_facts
        if f.fact.strip() and -1 <= f.source_index < len(sources)
    ]
    ctx.decide(
        "prepare.audience",
        draft.audience.strip() or s.script.default_audience,
        "extracted from the topic and sources",
        decided_by="llm",
    )
    return Brief(
        topic=topic,
        audience=draft.audience.strip() or s.script.default_audience,
        platform=s.script.default_platform,
        target_duration_s=s.script.default_duration_s,
        key_facts=facts,
        sources=sources,
        constraints=[c.strip() for c in draft.constraints if c.strip()],
    )
