"""Stage 5: one folder of post text per film, with checks against each platform's own limits."""
import json
import subprocess

from . import DIST, ROOT, gather, sfx, voice


WORDS = {
    "en": dict(studies="Studies", paintings="Paintings", free="public domain", sounds="Sounds", thanks="Other sound effects, free to use (CC0)"),
    "pt": dict(studies="Fontes", paintings="Pinturas", free="domínio público", sounds="Sons", thanks="Outros efeitos sonoros, de uso livre (CC0)"),
}


def video(slug):
    return DIST / slug / f"{slug}.mp4"


def probe(slug):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format=duration,size", "-of", "json", video(slug)], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    # Play the whole file once: a damaged video still has a perfectly good header.
    played = subprocess.run(["ffmpeg", "-v", "error", "-i", video(slug), "-f", "null", "-"], capture_output=True)
    v = next(s for s in d["streams"] if "width" in s)
    return dict(width=v["width"], height=v["height"], video=v["codec_name"], audio=[s["codec_name"] for s in d["streams"] if "width" not in s], seconds=float(d["format"]["duration"]), bytes=int(d["format"]["size"]), damaged=bool(played.stderr or played.returncode))


def write(film, used, credit=None, sounds=()):
    """Post text for each platform. The AI disclosure and every credit are put in here, not left to memory."""
    p, language = film["post"], voice.language(film)
    say = WORDS[language]
    art = [a for a in gather.ledger() if a["id"] in used]
    long = [p["hook"], p["made"]]
    short = [p["hook"], p["made"]]
    if credit:
        long.append(credit)
        short.append(credit)
    if p.get("studies"):
        long.append(f"{say['studies']}:\n" + "\n".join(f"{n}: {u}" for n, u in p["studies"]))
        short.append(f"{say['studies']}: " + ". ".join(n for n, _ in p["studies"]) + ".")
    if art:
        long.append(f"{say['paintings']}:\n" + "\n".join(f"- {a['creator']}{', ' + a['title'] if a.get('title') else ''}: {say['free']}. {a['evidence']}" for a in art))
        short.append(f"{say['paintings']}: " + ", ".join(a["creator"] for a in art) + f", {say['free']}.")
    must, thanks = sfx.credits(sounds)
    if must:
        long.append(f"{say['sounds']}:\n" + "\n".join(must))
        short.append(f"{say['sounds']}: " + ". ".join(must))
    if thanks:
        long.append(f"{say['thanks']}: " + ", ".join(thanks) + ".")
    tags = " ".join("#" + t.replace(" ", "") for t in p["tags"][:4])
    caption = "\n\n".join(short + [tags])
    return {
        "youtube": dict(title=film["title"], description="\n\n".join(long), tags=p["tags"], categoryId="24", privacyStatus="private", containsSyntheticMedia=True, selfDeclaredMadeForKids=False, language={"en": "en", "pt": "pt-BR"}[language]),
        "instagram": dict(caption=caption, label="In the app, turn on the AI label before sharing"),
        "tiktok": dict(caption=caption, steps=["Open TikTok and choose Upload", "Pick the video", "Paste the caption", "Set who can view it yourself", "Turn on the AI-generated content label", "Preview it with sound, then post"]),
    }


def package(slug):
    film = json.loads((ROOT / "films" / f"{slug}.json").read_text("utf-8"))
    done = json.loads((DIST / slug / "film.json").read_text("utf-8"))
    posts = write(film, done["used"], done["credit"], done.get("sounds", []))
    (DIST / slug / "posts.json").write_text(json.dumps(posts, indent=1, ensure_ascii=False), "utf-8")
    problems = check(posts, probe(slug))
    if problems:
        raise SystemExit("Not ready to post:\n- " + "\n- ".join(problems))
    print("Posting package passes every check")


def check(posts, v):
    p = []
    if v.get("damaged"):
        p.append("the file is damaged and will not play properly, so build it again")
    if (v["width"], v["height"]) != (1080, 1920):
        p.append("the video is not 1080x1920")
    if v["video"] != "h264" or v["audio"] != ["aac"]:
        p.append("the video is not H.264 with AAC sound")
    if v["seconds"] > 180:
        p.append("longer than three minutes, so YouTube will not treat it as a Short")
    if len(posts["youtube"]["title"]) > 100 or len(posts["youtube"]["description"].encode()) > 5000:
        p.append("YouTube title or description is too long")
    tags = posts["youtube"]["tags"]  # YouTube counts one between tags, and quotes around a tag with a space in it
    if sum(len(t) + 2 * (" " in t) for t in tags) + max(0, len(tags) - 1) > 500:
        p.append("YouTube tags are over 500 characters together")
    if len(posts["instagram"]["caption"]) > 2200 or len(posts["tiktok"]["caption"]) > 2200:
        p.append("a caption is over 2,200 characters")
    return p
