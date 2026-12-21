"""Stage 5: visuals. One shot per line (short lines join their neighbour inside a beat).

A router tries the configured routes in order for each shot and falls through on failure.
Cuts sit on the first spoken word of a line, so hard changes land at line and beat boundaries
(spec 7, stage 5; Magliano & Zacks 2011). Scenes are rendered in assemble; this stage chooses
and fetches sources, then checks every downloaded clip with ffprobe.
"""

from __future__ import annotations

import itertools
import shutil
from dataclasses import dataclass, field

from storyforge.adapters.base import Fetched, Route, RouteUnavailableError, ShotRequest
from storyforge.adapters.gameplay import GameplayRoute
from storyforge.adapters.gbro import GbroRoute
from storyforge.adapters.onetake import OnetakeRoute
from storyforge.adapters.opuscar import OpuscarRoute
from storyforge.adapters.stock import StockRoute
from storyforge.adapters.titlecard import TestPatternRoute, TitleCardRoute
from storyforge.licence.gate import Registry
from storyforge.media.ffprobe import check_clip, info
from storyforge.models.common import Asset, Script, ScriptLine, Shot, WordTiming
from storyforge.pipeline.context import StageContext, StageFailedError
from storyforge.principles.text import lower_words
from storyforge.tts.audio import wav_duration

MIN_SHOT_S = 1.2  # proposed: a line shorter than this joins the previous shot in its beat
STOP = frozenset(
    """a an the and or but so of to in on at for with from by as is are was were
be been it its this that these those you your we our they their he she his her i me my not no
do does did have has had will would can could should just very really then than there here
what which who whom when where why how if about into over under after before more most some
any all one two three""".split()  # noqa: SIM905
)


def build_routes(names: list[str]) -> list[Route]:
    table: dict[str, Route] = {
        "stock_video": StockRoute("video"),
        "stock_photo": StockRoute("photo"),
        "title_card": TitleCardRoute(),
        "test": TestPatternRoute(),
        "gameplay": GameplayRoute(),
        "gbro": GbroRoute(),
        "opuscar": OpuscarRoute(),
        "onetake": OnetakeRoute(),
    }
    unknown = [n for n in names if n not in table]
    if unknown:
        raise StageFailedError("visuals", f"unknown visual routes: {unknown}")
    routes = [table[n] for n in names]
    if "title_card" not in names and "test" not in names:
        routes.append(table["title_card"])  # the fallback is always last
    return routes


def query_for(lines: list[ScriptLine]) -> str:
    for ln in lines:
        if ln.visual_intent:
            return ln.visual_intent.strip()[:80]
    toks = [w for ln in lines for w in lower_words(ln.text) if w not in STOP and len(w) > 2]
    best = sorted(dict.fromkeys(toks), key=lambda w: -len(w))[:3]
    return " ".join(best) or "abstract texture"


@dataclass
class Plan:
    lines: list[ScriptLine]
    start_s: float
    end_s: float = 0.0
    beat_id: str = ""
    extra: list[str] = field(default_factory=list)


def plan_shots(script: Script, timings: list[WordTiming], total_s: float) -> list[Plan]:
    first_word: dict[str, float] = {}
    for t in timings:
        first_word.setdefault(t.line_id, t.start_s)
    plans: list[Plan] = []
    for ln in script.lines:
        start = 0.0 if not plans else first_word.get(ln.id, plans[-1].start_s)
        plans.append(Plan([ln], start, beat_id=ln.beat_id))
    for i, p in enumerate(plans):
        p.end_s = plans[i + 1].start_s if i + 1 < len(plans) else total_s
    merged: list[Plan] = []
    for p in plans:
        prev = merged[-1] if merged else None
        if (
            prev
            and prev.beat_id == p.beat_id
            and (p.end_s - p.start_s < MIN_SHOT_S or prev.end_s - prev.start_s < MIN_SHOT_S)
        ):
            prev.lines += p.lines
            prev.end_s = p.end_s
        else:
            merged.append(p)
    return merged


def _route_one(ctx: StageContext, routes: list[Route], req: ShotRequest) -> Fetched:
    reasons = []
    for r in routes:
        why = r.available(ctx)
        if why:
            reasons.append(f"{r.name}: {why}")
            continue
        try:
            got = r.fetch(ctx, req)
        except RouteUnavailableError as e:
            reasons.append(f"{r.name}: {e}")
            continue
        if reasons:
            ctx.log.info("visuals.route.fell_through", shot_id=req.shot_id, reasons=reasons)
        return got
    raise StageFailedError("visuals", f"{req.shot_id}: every route failed: {'; '.join(reasons)}")


def _post_condition(ctx: StageContext, got: Fetched, req: ShotRequest) -> None:
    if got.local_path is None:
        return
    if shutil.which("ffprobe") is None:
        from storyforge.proc.run import ToolMissingError  # noqa: PLC0415

        raise ToolMissingError("ffprobe is not on PATH")
    mi = info(ctx.probe(got.local_path))
    if got.kind == "stock_image":
        if not mi.width or not mi.height:
            raise RouteUnavailableError(f"{got.local_path.name}: ffprobe found no image")
        return
    problems = check_clip(mi)
    if mi.vcodec is None:
        problems.append("no video stream")
    if mi.duration + 1e-3 < got.source_in_s + req.duration_s:
        problems.append(f"clip is {mi.duration:.2f}s, shot needs {req.duration_s:.2f}s")
    if problems:
        raise RouteUnavailableError(f"{got.local_path.name}: {'; '.join(problems)}")


def run(ctx: StageContext) -> None:
    s = ctx.settings
    script = Script.model_validate_json(ctx.script_path().read_text("utf-8"))
    timings = ctx.load_list("voice", "timings.json", WordTiming)
    total = round(wav_duration(ctx.input("voice", "voice.wav")), 3)
    registry = Registry.load(s.components_file)
    routes = build_routes(list(s.visuals.routes))

    shots: list[Shot] = []
    credits = []
    used_routes: dict[str, int] = {}
    for i, p in enumerate(plan_shots(script, timings, total)):
        sid = f"S{i + 1:03d}"
        req = ShotRequest(
            shot_id=sid,
            index=i,
            line_ids=[ln.id for ln in p.lines],
            text=" ".join(ln.text for ln in p.lines),
            query=query_for(p.lines),
            duration_s=round(p.end_s - p.start_s, 3),
        )
        for _attempt in range(2):
            got = _route_one(ctx, routes, req)
            try:
                _post_condition(ctx, got, req)
                break
            except RouteUnavailableError as e:
                ctx.warn(f"{sid}: {e}; trying the next candidate")
        else:
            got = TitleCardRoute().fetch(ctx, req)
        comp = registry.components.get(got.component)
        asset = None
        if got.local_path is not None:
            if comp is None:
                raise StageFailedError("visuals", f"{got.component} is not in the registry")
            asset = Asset(
                path=ctx.final_rel(got.local_path.relative_to(ctx.out_dir).as_posix()),
                sha256=got.credit["sha256"],
                licence=comp.licence,
                commercial_use=comp.commercial_use,
                component=got.component,
                attribution=got.credit.get("attribution_text"),
                source_url=got.credit.get("source_page_url"),
            )
            credits.append(
                {
                    **got.credit,
                    "local_path": asset.path,
                    "commercial_use": comp.commercial_use,
                    "used_in_scenes": [i + 1],
                    "in_s": got.source_in_s,
                    "out_s": round(got.source_in_s + req.duration_s, 3),
                }
            )
        used_routes[got.kind] = used_routes.get(got.kind, 0) + 1
        shots.append(
            Shot(
                id=sid,
                line_ids=req.line_ids,
                kind=got.kind,
                start_s=round(p.start_s, 3),
                end_s=round(p.end_s, 3),
                asset=asset,
                generator=got.component,
                source_in_s=got.source_in_s,
                query=req.query,
                params=got.params,
            )
        )

    gaps = [
        f"{a.id}->{b.id}"
        for a, b in itertools.pairwise(shots)
        if abs(b.start_s - a.end_s) > 1 / s.video.fps
    ]
    if gaps or not shots or shots[0].start_s != 0 or abs(shots[-1].end_s - total) > 1e-3:
        raise StageFailedError("visuals", f"shots do not cover [0, {total}]: gaps {gaps}")

    ctx.write_list("shots.json", shots)
    people = sorted({c.get("creator_name", "") for c in credits if c.get("creator_name")})
    providers = sorted({c["provider"].title() for c in credits})
    ctx.write_obj(
        "credits.json",
        {
            "video_id": ctx.manifest.run_id,
            "generated_at": ctx.manifest.created_at.isoformat(timespec="seconds"),
            "assets": credits,
            "description_credits": (
                f"Footage: {', '.join(providers)} ({', '.join(people)})." if credits else ""
            ),
        },
    )
    ctx.decide(
        "visuals.routes",
        ", ".join(f"{k} x{v}" for k, v in sorted(used_routes.items())),
        f"route order {list(s.visuals.routes)}",
        decided_by="config",
        principle_refs=["mm.one_idea_per_beat"],
    )
