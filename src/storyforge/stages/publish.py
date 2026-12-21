"""Stage 8: publish. Upload an approved file with the right disclosure; record what was sent.

Refuses to run unless the approval's ``output_sha256`` equals the SHA-256 of ``final.mp4``
(CLI exit code 4). The orchestrator reruns the licence gate before this stage. YouTube goes up
as private; TikTok and Instagram get manual checklists. With ``publish.dry_run`` (the default)
nothing leaves the machine: the request bodies are written to ``upload.json`` instead.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from storyforge.models.common import Brief, Script, Shot
from storyforge.models.creative import Chosen
from storyforge.pipeline.context import ApprovalMissingError, StageContext, StageFailedError
from storyforge.pipeline.hashing import sha256_file
from storyforge.proc.atomic import atomic_write_jsonable
from storyforge.publish import instagram, tiktok
from storyforge.publish.base import PublishResult
from storyforge.publish.disclosure import (
    burned_text_problems,
    caption_problems,
    disclosure,
    youtube_metadata,
)
from storyforge.publish.youtube import YouTubePublisher


def _description(script: Script, credits: dict[str, Any], disc: dict[str, Any]) -> str:
    parts = [script.hook_question or script.lines[0].text]
    if credits.get("description_credits"):
        parts.append(credits["description_credits"])
    if disc["ai_voice"]:
        parts.append("Narration: synthetic voice.")
    return "\n\n".join(p for p in parts if p)


def _tags(brief: Brief, chosen: Chosen) -> list[str]:
    raw = [brief.topic, chosen.idea.angle, chosen.template.replace("_", " ")]
    tags: list[str] = []
    for item in raw:
        t = " ".join(str(item).split())[:60]
        if t and t.lower() not in {x.lower() for x in tags}:
            tags.append(t)
    return tags


def _recent_uploads(ctx: StageContext) -> int:
    """Real (non-dry-run) YouTube uploads in the last 24 hours across runs."""
    since = datetime.now(UTC) - timedelta(hours=24)
    n = 0
    for m in ctx.history():
        state = ctx.settings.runs_dir / m.run_id / "publish.state.json"
        if not state.exists():
            continue
        for rec in json.loads(state.read_text("utf-8")).values():
            at = datetime.fromisoformat(rec["at"])
            if rec.get("mode") == "api" and at >= since:
                n += 1
    return n


def _youtube(
    ctx: StageContext,
    final: Path,
    meta: dict[str, Any],
    disc: dict[str, Any],
    problems: list[str],
    state: dict[str, Any],
    state_path: Path,
) -> PublishResult:
    s = ctx.settings
    pub = YouTubePublisher(
        privacy=s.publish.privacy,
        category_id=s.publish.category_id,
        client_file=s.publish.oauth_client_file,
    )
    blockers = problems + pub.prepare(final, meta, disc)
    if blockers:
        raise StageFailedError("publish", "youtube: " + "; ".join(blockers))
    if s.publish.dry_run:
        return PublishResult("youtube", "dry_run", sent=pub.body(meta, disc))
    if _recent_uploads(ctx) >= s.publish.max_uploads_per_day:
        raise StageFailedError(
            "publish", f"upload cap reached: {s.publish.max_uploads_per_day} per 24 hours"
        )
    res = pub.upload(final, meta, disc)
    state["youtube"] = {
        "platform_video_id": res.platform_video_id,
        "url": res.url,
        "mode": res.mode,
        "at": datetime.now(UTC).isoformat(),
    }
    atomic_write_jsonable(state_path, state)  # recorded at once, so a rerun never re-posts
    return res


def run(ctx: StageContext) -> None:
    s = ctx.settings
    final = ctx.input("assemble", "final.mp4")
    approval = ctx.manifest.approval
    digest = sha256_file(final)
    if approval is None:
        raise ApprovalMissingError(
            f"run {ctx.manifest.run_id} is not approved: storyforge approve {ctx.manifest.run_id}"
        )
    if approval.output_sha256 != digest:
        raise ApprovalMissingError(
            "the approval is for a different final.mp4 "
            f"({approval.output_sha256[:12]} != {digest[:12]}); approve again"
        )
    ctx.write("approval.json", approval)

    script = Script.model_validate_json(ctx.script_path().read_text("utf-8"))
    brief = ctx.load("prepare", "brief.json", Brief)
    chosen = ctx.load("ideate", "chosen.json", Chosen)
    shots = ctx.load_list("visuals", "shots.json", Shot)
    credits = json.loads(ctx.input("visuals", "credits.json").read_text("utf-8"))
    disc = disclosure(s, shots)

    title = script.title.strip()
    meta, problems = youtube_metadata(
        title, _description(script, credits, disc), _tags(brief, chosen)
    )
    caption = f"{title}\n\n{meta['description']}"
    meta["caption"] = caption
    burned = [ln.on_screen_text or "" for ln in script.lines] + [ln.text for ln in script.lines]
    if "tiktok" in s.publish.platforms:
        problems += burned_text_problems(burned)

    # A partial earlier attempt records platform ids outside the stage folder, so a rerun
    # never posts twice.
    state_path = ctx.run.root / "publish.state.json"
    state: dict[str, Any] = json.loads(state_path.read_text("utf-8")) if state_path.exists() else {}
    results: list[PublishResult] = []
    for platform in s.publish.platforms:
        if platform in state and state[platform].get("platform_video_id"):
            prev = state[platform]
            ctx.warn(
                f"{platform}: already uploaded as {prev['platform_video_id']}; not posting again"
            )
            results.append(
                PublishResult(platform, prev["mode"], prev["platform_video_id"], prev.get("url"))
            )
            continue
        if platform == "youtube":
            results.append(_youtube(ctx, final, meta, disc, problems, state, state_path))
        else:
            mod = tiktok if platform == "tiktok" else instagram
            blockers = problems + caption_problems(platform, caption)
            if blockers:
                raise StageFailedError("publish", f"{platform}: " + "; ".join(blockers))
            name = f"{platform}_checklist.md"
            ctx.out(name).write_text(mod.checklist(final, caption, disc), encoding="utf-8")
            results.append(
                PublishResult(
                    platform, "manual", sent={"caption": caption}, checklist=ctx.final_rel(name)
                )
            )

    ctx.write_obj(
        "upload.json",
        {
            "run_id": ctx.manifest.run_id,
            "file": "07_assemble/final.mp4",
            "sha256": digest,
            "approved_by": approval.approved_by,
            "disclosure": disc,
            "metadata": meta,
            "results": [r.__dict__ for r in results],
        },
    )
    ctx.decide(
        "publish.mode",
        ", ".join(f"{r.platform}:{r.mode}" for r in results),
        "dry run: nothing was sent" if s.publish.dry_run else "uploaded where configured",
        decided_by="config",
    )
