"""Stage 6: posting. Nothing is sent unless you add --confirm, and YouTube uploads always start private.

TikTok is a manual hand-off on purpose: its sharing guidelines do not accept a tool that only uploads to accounts you
manage yourself, so automating that step would break the rules this project is trying to respect.
"""
import json
import os
import time
import urllib.error
import urllib.request

from . import DIST
from .package import check, probe, video

GRAPH = "https://graph.facebook.com/v26.0"


def http(method, url, headers=None, body=None):
    data = json.dumps(body).encode() if isinstance(body, dict) else body
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            raw = r.read()
            return dict(r.headers), json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {url.split('?')[0]} was refused ({e.code}): {e.read().decode(errors='replace')[:600]}")


def need(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"Set {name} in your environment first. Never put it in a file you commit.")
    return v


def youtube(post, film, send=http):
    auth = {"Authorization": "Bearer " + need("YOUTUBE_ACCESS_TOKEN")}
    said = {k: post["language"] for k in ("defaultLanguage", "defaultAudioLanguage") if post.get("language")}
    body = {"snippet": {**{k: post[k] for k in ("title", "description", "tags", "categoryId")}, **said},
            "status": {"privacyStatus": "private", "containsSyntheticMedia": post["containsSyntheticMedia"], "selfDeclaredMadeForKids": post["selfDeclaredMadeForKids"]}}
    head, _ = send("POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                   {**auth, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(film))}, body)
    where = next(v for k, v in head.items() if k.lower() == "location")
    _, done = send("PUT", where, {**auth, "Content-Type": "video/mp4"}, film)
    return f"Private upload finished. Review and publish it at https://studio.youtube.com/video/{done['id']}/edit"


def instagram(post, film, send=http, wait=time.sleep):
    token, user = need("INSTAGRAM_ACCESS_TOKEN"), need("INSTAGRAM_USER_ID")
    auth = {"Authorization": "Bearer " + token}
    js = {**auth, "Content-Type": "application/json"}
    _, box = send("POST", f"{GRAPH}/{user}/media", js, {"media_type": "REELS", "upload_type": "resumable", "caption": post["caption"]})
    send("POST", f"https://rupload.facebook.com/ig-api-upload/v26.0/{box['id']}", {"Authorization": "OAuth " + token, "offset": "0", "file_size": str(len(film))}, film)
    for _ in range(60):
        _, s = send("GET", f"{GRAPH}/{box['id']}?fields=status_code", auth)
        if s.get("status_code") == "FINISHED":
            _, done = send("POST", f"{GRAPH}/{user}/media_publish", js, {"creation_id": box["id"]})
            return f"Published as a public reel, id {done['id']}"
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Instagram could not process the video: {s}")
        wait(5)
    raise SystemExit("Instagram is still processing after five minutes. Nothing was published.")


def post(platform, slug, confirm=False):
    if not (DIST / slug / "posts.json").exists():
        raise SystemExit(f"Build it first: python -m lab build {slug}")
    posts = json.loads((DIST / slug / "posts.json").read_text("utf-8"))
    problems = check(posts, probe(slug))
    if problems:
        raise SystemExit("Not ready to post:\n- " + "\n- ".join(problems))
    p = posts[platform]
    print(f"--- {platform}: {slug} ---\n{p.get('title', '')}\n{p.get('description') or p['caption']}\n")
    if platform == "tiktok":
        print("Post this one by hand:\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(p["steps"], 1)))
    elif not confirm:
        print("Rehearsal only: nothing was sent." + (" Instagram has no private state, so --confirm publishes to everyone." if platform == "instagram" else " --confirm uploads it as private."))
    else:
        print({"youtube": youtube, "instagram": instagram}[platform](p, video(slug).read_bytes()))
