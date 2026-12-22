"""What plays underneath. Your own licensed clip if there is one in media/, otherwise the game made for this project."""
import hashlib
import json
import subprocess

import cv2

from . import ROOT, WORK, gather, keep, render, unfinished

FPS, LONGEST = render.FPS, 81.0


def film_page(page, out, start, end, params):
    """Film stage/<page> from start to end, in seconds. Kept until its script or its page changes."""
    WORK.mkdir(exist_ok=True)
    part, spec = unfinished(out), out.with_suffix(".params.json")
    look = b"".join((ROOT / "stage" / f).read_bytes() for f in (page, "kit.js", "film.mjs") if page != "hop.html" or f == page)
    text = json.dumps(dict(params, page=hashlib.sha1(look).hexdigest()[:12]))
    if out.exists() and spec.exists() and spec.read_text() == text:
        return out
    tmp = unfinished(spec)
    tmp.write_text(text)
    print(f"Filming {page}, {end - start:.0f} s. Allow a few minutes")
    subprocess.run(["node", ROOT / "stage" / "film.mjs", page, part, str(start), str(end), tmp], check=True)
    if keep(part, out):
        keep(tmp, spec)
    else:  # the older film stayed, so do not mark it as up to date
        tmp.unlink()
    return out


class Stills:
    """Storyboard mode: only the moments asked for, drawn one by one."""

    def __init__(self, page, params, w, h, name):
        folder = WORK / "stills" / name
        folder.mkdir(parents=True, exist_ok=True)
        spec = folder / "params.json"
        spec.write_text(json.dumps(params))
        self.stem, self.w, self.h = folder / page.split(".")[0], w, h
        self.names = {round(t, 3): f"{round(t, 3):g}" for t in render.BOARD}
        subprocess.run(["node", ROOT / "stage" / "film.mjs", page, self.stem, "0", "0", spec, ",".join(self.names.values())], check=True)

    def at(self, t):
        f = cv2.imread(f"{self.stem}_{self.names[round(t, 3)]}.jpg")
        return cv2.resize(f, (self.w, self.h), interpolation=cv2.INTER_CUBIC)


def scene(page, name, seconds, params, w, h):
    """A page from stage/, as frames that can be asked for by time."""
    if render.BOARD is not None:
        return Stills(page, params, w, h, name)
    return Clip([(film_page(page, WORK / f"{name}.mp4", 0, seconds, params), 0, 10 ** 9, .5)], w, h)


class Clip:
    """Frames in order, cropped to fill the box."""

    def __init__(self, parts, w, h):
        self.parts, self.w, self.h, self.n, self.frame = parts, w, h, -1, None
        self.cap, self.until, self.skip = None, -1, 0

    def at(self, t):
        n = round(t * FPS)
        while self.n < n:
            self.n += 1
            if self.cap is None or self.n >= self.until:
                path, start, frames, self.crop = self.parts.pop(0)
                self.cap, self.until = cv2.VideoCapture(str(path)), self.n + frames
                self.rate = (self.cap.get(cv2.CAP_PROP_FPS) or FPS) / FPS
                self.cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
                self.want = 0.0
            self.want += self.rate
            ok = f = None
            while self.want >= 1 or f is None:  # a 60 fps clip gives every second frame
                ok, f = self.cap.read()
                self.want -= 1
                if not ok:
                    break
            if ok:
                ih, iw = f.shape[:2]
                k = max(self.w / iw, self.h / ih)
                if k != 1:
                    f = cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
                y, x = int((f.shape[0] - self.h) * self.crop), (f.shape[1] - self.w) // 2
                self.frame = f[y:y + self.h, x:x + self.w]
        return self.frame


def background(wanted, seconds, w, h, name):
    """Returns (clip, credit or None). name: the film it is for."""
    for m in gather.media():
        path = ROOT / "media" / m["file"]
        if m["id"] == wanted and path.exists():
            gather.check_media(m)
            print("Background:", m["title"])
            start = m.get("start", 0)
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
            if float(r.stdout) < start + seconds:
                raise SystemExit(f"{m['file']} is {float(r.stdout):.0f} s long. This film needs {seconds:.0f} s, starting at {start:.0f} s. Use a longer clip, or change its start in media.json")
            return Clip([(path, start, 10 ** 9, m.get("crop", .5))], w, h), m
    if wanted:
        print(f"media/ has no file for '{wanted}' yet, so the original game plays instead")
    if seconds > LONGEST:
        raise SystemExit(f"The original course lasts {LONGEST:.0f} s and this film needs {seconds:.0f} s")
    if render.BOARD is not None:
        return Stills("hop.html", {}, w, h, name), None
    return Clip([(film_page("hop.html", WORK / "hop.mp4", 0, LONGEST, {}), 0, 10 ** 9, .5)], w, h), None
