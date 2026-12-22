"""Drawing at 1080x1920: text, paintings, and the silent film that sound is joined to later."""
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import ROOT, WORK

W, H, FPS = 1080, 1920, 30
PAPER = (240, 234, 220)  # RGB
FONTS = {"loud": "Anton.ttf", "round": "Montserrat.ttf", "plain": "Inter-SemiBold.otf"}
WEIGHT = {"round": "Black"}
BOARD = None  # in storyboard mode, the moments to draw, in seconds. No video is written


def font(name, size):
    f = ImageFont.truetype(str(ROOT / "fonts" / FONTS[name]), size)
    if name in WEIGHT:
        f.set_variation_by_name(WEIGHT[name])
    return f


class Layer:
    """A small picture with transparency, blended only over the box it covers."""

    def __init__(self, rgba, x, y):
        self.x, self.y = int(x), int(y)
        self.bgr = np.ascontiguousarray(rgba[:, :, 2::-1]).copy()
        self.a = cv2.merge([rgba[:, :, 3]] * 3)

    def on(self, frame, alpha=1.0):
        if alpha <= 0.004:
            return
        h, w = self.a.shape[:2]
        box = frame[self.y:self.y + h, self.x:self.x + w]
        a = self.a if alpha >= .996 else cv2.convertScaleAbs(self.a, alpha=alpha)
        box[:] = cv2.add(cv2.multiply(self.bgr, a, scale=1 / 255), cv2.multiply(box, cv2.bitwise_not(a), scale=1 / 255))


def text(s, face, size, y, colour=PAPER, width=840, x=90, centre=False, stroke=0, shadow=True, gap=1.32):
    f, lines = font(face, size), []
    for para in s.split("\n"):
        line = ""
        for w in para.split():
            if line and f.getlength(line + " " + w) > width:
                lines.append(line)
                line = w
            else:
                line = (line + " " + w).strip()
        lines.append(line)
    if len(lines) > 1 and len(lines[-1]) < 12 and " " not in lines[-1] and width > 500:
        return text(s, face, size, y, colour, width - 60, x + (30 if centre else 0), centre, stroke, shadow, gap)
    m, step = 40, int(size * gap)
    im = Image.new("RGBA", (width + 2 * m, step * len(lines) + 2 * m), colour + (0,))
    d = ImageDraw.Draw(im)
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ds = ImageDraw.Draw(sh)
        for i, l in enumerate(lines):
            ds.text((m + ((width - f.getlength(l)) / 2 if centre else 0), m + i * step + 2), l, font=f, fill=(0, 0, 0, 230), stroke_width=4)
        sh = Image.fromarray(cv2.GaussianBlur(np.array(sh), (0, 0), 9))
        im = sh
        d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text((m + ((width - f.getlength(l)) / 2 if centre else 0), m + i * step), l, font=f, fill=colour + (255,), stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return Layer(np.array(im), x - m, y - m)


class Painting:
    def __init__(self, path):
        im = cv2.imread(str(path))
        k = max(W / im.shape[1], H / im.shape[0]) * 1.32
        if k < 1:
            im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        self.im = im

    def view(self, cx, cy, zoom, w=W, h=H):
        """cx, cy: where to look, as fractions of the painting. zoom 1 just covers the frame."""
        ih, iw = self.im.shape[:2]
        k = max(w / iw, h / ih) * zoom
        px = min(max(cx * iw, w / 2 / k), iw - w / 2 / k)
        py = min(max(cy * ih, h / 2 / k), ih - h / 2 / k)
        return cv2.warpAffine(self.im, np.float32([[k, 0, w / 2 - k * px], [0, k, h / 2 - k * py]]), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


class Film:
    def __init__(self, name, seconds, crf=19):
        if BOARD is not None:
            self.name = name
            return
        self.path, self.tmp = WORK / f"{name}.mp4", WORK / f"{name}.part.mp4"
        self.n = round(seconds * FPS)
        self.p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                   "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast", "-pix_fmt", "yuv420p", "-g", "60", "-video_track_timescale", "15360", str(self.tmp)], stdin=subprocess.PIPE)

    def write(self, draw):
        if BOARD is not None:
            folder = WORK / "board" / self.name
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob("*.jpg"):
                old.unlink()
            for i, t in enumerate(BOARD, 1):
                cv2.imwrite(str(folder / f"{i:02}.jpg"), draw(t), [1, 90])
            return folder
        for i in range(self.n):
            self.p.stdin.write(draw(i / FPS).tobytes())
        self.p.stdin.close()
        if self.p.wait():
            raise RuntimeError(f"ffmpeg failed on {self.path.name}")
        self.tmp.replace(self.path)
        return self.path
