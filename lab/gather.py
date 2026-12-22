"""Stage 1: fetch source material, and refuse anything that is not free for unrestricted use."""
import hashlib
import json
import urllib.request
from datetime import date

from . import ROOT, WORK, keep, unfinished

OPEN = {"CC0-1.0", "public-domain"}  # attribution-only licences (CC BY, OFL media) are conditions, so they are refused


class Refused(Exception):
    pass


def ledger():
    return json.loads((ROOT / "assets.json").read_text("utf-8"))["assets"]


def check(asset, year=None):
    """Raise Refused unless the entry supports unrestricted use. A rule of thumb, not legal advice."""
    year = year or date.today().year
    name = asset.get("id", "?")
    if asset.get("rights") not in OPEN:
        raise Refused(f"{name}: '{asset.get('rights')}' carries conditions or is unknown")
    for field in ("url", "evidence", "sha256", "creator"):
        if not asset.get(field):
            raise Refused(f"{name}: no {field} recorded")
    if asset["rights"] == "public-domain":
        died = asset.get("creator_died")
        if not died or year - died <= 70:
            raise Refused(f"{name}: creator's death is unknown or within 70 years")
        # A work cannot be newer than its maker; 95 years is the US term for older published work.
        if asset.get("published", died) >= year - 95:
            raise Refused(f"{name}: may still be in copyright in the United States")
    return asset


def media():
    return json.loads((ROOT / "media.json").read_text("utf-8"))["media"]


def check_media(m):
    """Clips you add yourself may carry a credit condition, as long as the terms and the credit line are written down."""
    name = m.get("id", "?")
    if m.get("rights") not in {"free-to-use", "credit-required"}:
        raise Refused(f"{name}: '{m.get('rights')}' is not permission to use it")
    for field in ("url", "creator", "terms", "read_on", "credit"):
        if not m.get(field):
            raise Refused(f"{name}: no {field} recorded")
    if m["creator"] not in m["credit"] or m["url"] not in m["credit"]:
        raise Refused(f"{name}: the credit line must name {m['creator']} and link to the clip")
    return m


def fetch(asset):
    check(asset)
    path = WORK / "source" / (asset["id"] + ".jpg")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(asset["url"], timeout=120) as r:
            part = unfinished(path)
            part.write_bytes(r.read())
        keep(part, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != asset["sha256"]:
        path.unlink()
        raise Refused(f"{asset['id']}: the file does not match its recorded checksum")
    return path


def gather():
    return {a["id"]: fetch(a) for a in ledger()}
