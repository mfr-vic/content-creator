"""The one helper every external tool runs through (spec section 6, subprocess handling).

argv list only, never a shell string; a new process group; output streamed to a log
file; a timeout that kills the whole group. On POSIX the group is killed with
``os.killpg``; on Windows (outside the dev container) the tree is killed with
``taskkill /T`` because ``killpg`` does not exist there.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"

# Variables a third-party tool may inherit. Everything else (API keys, upload tokens)
# must be passed explicitly through ``env``.
ENV_ALLOWLIST = (
    "PATH",
    "HOME",
    "USERPROFILE",
    "SYSTEMROOT",
    "TEMP",
    "TMP",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "FONTCONFIG_PATH",
    "FONTCONFIG_FILE",
    "XDG_CACHE_HOME",
    "COMSPEC",
    "PATHEXT",
    "WINDIR",
)


class ToolError(RuntimeError):
    def __init__(self, result: ProcResult) -> None:
        self.result = result
        why = "timed out" if result.timed_out else f"exited {result.returncode}"
        super().__init__(
            f"{Path(result.argv[0]).name} {why}; log: {result.log_path}\n{result.stderr_tail}"
        )


class ToolMissingError(RuntimeError):
    """An external executable is not on PATH (CLI exit code 5)."""


@dataclass(frozen=True)
class ProcResult:
    argv: list[str]
    returncode: int | None
    timed_out: bool
    duration_s: float
    log_path: Path
    stderr_tail: str


def safe_env(extra: Mapping[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k.upper() in ENV_ALLOWLIST}
    if extra:
        env.update(extra)
    return env


def _tail(path: Path, n: int) -> str:
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return ""
    return data[-n:].decode("utf-8", errors="replace")


def _kill_group(proc: subprocess.Popen[bytes], grace_s: float) -> None:
    if IS_WINDOWS:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        proc.wait()
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(proc.pid, signal.SIGTERM)  # type: ignore[attr-defined,unused-ignore]
    try:
        proc.wait(timeout=grace_s)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)  # type: ignore[attr-defined,unused-ignore]
        proc.wait()


def run_tool(
    argv: Sequence[str | Path],
    *,
    cwd: Path,
    log_path: Path,
    timeout_s: float,
    env: Mapping[str, str] | None = None,
    grace_s: float = 5.0,
    check: bool = True,
) -> ProcResult:
    args = [str(a) for a in argv]
    log_path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    timed_out = False
    group_kwargs: dict[str, object] = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}  # type: ignore[attr-defined,unused-ignore]
        if IS_WINDOWS
        else {"start_new_session": True}
    )
    with log_path.open("wb") as log:
        try:
            proc = subprocess.Popen(  # type: ignore[call-overload]
                args,
                cwd=cwd,
                env=dict(env) if env is not None else safe_env(),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                **group_kwargs,
            )
        except FileNotFoundError as e:
            raise ToolMissingError(f"{args[0]} not found on PATH") from e
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_group(proc, grace_s)
        except BaseException:  # KeyboardInterrupt etc.: never orphan ffmpeg
            _kill_group(proc, grace_s)
            raise
    res = ProcResult(
        args, proc.returncode, timed_out, time.monotonic() - t0, log_path, _tail(log_path, 4000)
    )
    if check and (timed_out or proc.returncode != 0):
        raise ToolError(res)
    return res


def capture(argv: Sequence[str | Path], *, timeout_s: float = 30.0) -> str:
    """Run a short, read-only query (``ffprobe``, ``-version``) and return stdout."""
    args = [str(a) for a in argv]
    try:
        out = subprocess.run(
            args,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            stdin=subprocess.DEVNULL,
            env=safe_env(),
        )
    except FileNotFoundError as e:
        raise ToolMissingError(f"{args[0]} not found on PATH") from e
    return out.stdout
