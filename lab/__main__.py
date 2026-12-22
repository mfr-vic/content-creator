import argparse
import importlib
import os

from . import ROOT


def positive(s):
    n = float(s)
    if not n > 0:
        raise argparse.ArgumentTypeError("must be more than 0")
    return n


films = sorted(p.stem for p in (ROOT / "films").glob("*.json"))  # names only: a half-written script must not stop the others
p = argparse.ArgumentParser(prog="python -m lab", description="From a script to a finished, credited short.")
s = p.add_subparsers(dest="do", required=True)
s.add_parser("sources", help="download and check the pictures only")
s.add_parser("voices", help="read one passage in several voices, so you can choose by ear")
b = s.add_parser("board", help="draw a storyboard as still pictures, without making a video")
b.add_argument("film", choices=[*films])
b.add_argument("--every", type=positive, help="seconds between pictures. Left out, one per spoken line")
m = s.add_parser("build", help="make a film and its posting package")
m.add_argument("film", choices=[*films, "all"])
for x in (b, m):
    x.add_argument("--gpu", action="store_true", help="draw 3D scenes with the graphics card instead of the processor")
q = s.add_parser("post", help="rehearse a post; add --confirm to really send it")
q.add_argument("platform", choices=["youtube", "instagram", "tiktok"])
q.add_argument("film", choices=[*films])
q.add_argument("--confirm", action="store_true")
a = p.parse_args()
if getattr(a, "gpu", False):
    os.environ["LAB_GPU"] = "1"  # read by stage/film.mjs
if a.do == "sources":
    from . import gather
    for k, v in gather.gather().items():
        print("ok", k, v.name)
elif a.do == "voices":
    from .casting import build
    build()
elif a.do == "board":
    from .board import draw
    draw(a.film, a.every)
elif a.do == "build":
    from .short import script
    for f in films if a.film == "all" else [a.film]:
        importlib.import_module("lab." + script(f)["format"]).build(f)
else:
    from .publish import post
    post(a.platform, a.film, a.confirm)
