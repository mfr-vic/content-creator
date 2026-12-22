import os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
DIST = ROOT / "dist"


def unfinished(path):
    """Where to write a file before it is whole. Each build has its own name, and the ending stays for the tools that read it."""
    return path.with_name(f"{path.stem}.{os.getpid()}.part{path.suffix}")


def keep(part, path):
    """Put a finished file in its place. If another build is reading that file right now, theirs will do, and this says False."""
    try:
        part.replace(path)
    except PermissionError:
        if not path.exists():
            raise
        part.unlink()
        return False
    return True
