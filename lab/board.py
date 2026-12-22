"""A storyboard before the film: one still for each line on a single sheet, and a screenplay to go with it."""
import importlib
import json
import re

import cv2
import numpy as np

from . import DIST, WORK, render, short, voice


def moments(slug, every=None):
    """When to look. By default, late in each spoken line, when its picture has settled."""
    film = short.script(slug)
    made = importlib.import_module("lab." + film["format"]).plan(film)
    if every:
        return [round(float(t), 3) for t in np.arange(.2, made[1], every)]
    return [round(float(x.get("look_at", x["at"] + (x["end"] - x["at"]) * .82)), 3) for x in made[0]]


def draw(slug, every=None, across=4):
    render.BOARD = times = moments(slug, every)
    importlib.import_module("lab." + short.script(slug)["format"]).build(slug)
    render.BOARD = None
    w, h, gap = 360, 640, 18
    down = -(-len(times) // across)
    sheet = np.full((down * (h + 52 + gap) + gap, across * (w + gap) + gap, 3), 246, np.uint8)
    for i, t in enumerate(times):
        x, y = gap + i % across * (w + gap), gap + i // across * (h + 52 + gap)
        sheet[y:y + h, x:x + w] = cv2.resize(cv2.imread(str(WORK / "board" / slug / f"{i + 1:02}.jpg")), (w, h), interpolation=cv2.INTER_AREA)
        cv2.putText(sheet, f"{i + 1}   {int(t) // 60}:{t % 60:04.1f}", (x + 4, y + h + 34), cv2.FONT_HERSHEY_SIMPLEX, .78, (60, 60, 60), 2, cv2.LINE_AA)
    out = DIST / slug / "storyboard.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), sheet, [1, 88])
    length = json.loads((WORK / "board" / slug / "words.json").read_text())["seconds"]
    print(f"Storyboard: {out} ({len(times)} pictures, the film would last {length:.0f} s)")
    screenplay(slug)


def screenplay(slug):
    """What is seen, what is said and what is heard, written out from the script."""
    film = short.script(slug)
    made = importlib.import_module("lab." + film["format"]).plan(film)[0]
    rows = []
    for x, m in zip(film.get("lines") or film["items"], made):
        said = re.sub(r"\[([\w-]+)\]", r"*(\1)*", " ".join(voice.tokens(f"{x['say']} {x.get('quip', '')}")))
        rows.append(f"| {len(rows) + 1} | {int(m['at']) // 60}:{m['at'] % 60:04.1f} | {x.get('shot', '')} | {said} |")
    (DIST / slug / "screenplay.md").write_text(f"# {film['title']}\n\n![Storyboard](storyboard.jpg)\n\n| | Time | We see | We hear |\n| --- | --- | --- | --- |\n" + "\n".join(rows)
        + "\n\nSources:\n\n" + "\n".join(f"- [{n}]({u})" for n, u in film["post"]["studies"]) + "\n", "utf-8")
