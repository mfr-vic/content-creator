# 0008. Windows support in run_tool

- Status: accepted
- Date: 2026-12-21

## Context and Problem Statement

Every external tool (ffmpeg, ffprobe, and later agent renderers) runs through one helper,
`storyforge.proc.run.run_tool`. The spec's version starts each child with
`start_new_session=True` and kills the whole process group with `os.killpg` on timeout or
interrupt, so no orphan ffmpeg or Chromium workers remain. `os.killpg` and
`start_new_session` do not exist on Windows, and the project is also developed on Windows
outside the dev container. Should `run_tool` support Windows?

## Considered Options

1. POSIX only; Windows users must use the dev container or WSL.
2. Support both: POSIX process groups, and on Windows a new process group plus a tree kill.

## Decision Outcome

Chosen: option 2. Deviation from the spec, which shows only the POSIX path.

| | POSIX | Windows (`sys.platform == "win32"`) |
|---|---|---|
| Start | `start_new_session=True` | `creationflags=CREATE_NEW_PROCESS_GROUP` |
| Kill on timeout or interrupt | `os.killpg(SIGTERM)`, wait `grace_s` (5 s), then `os.killpg(SIGKILL)` | `taskkill /F /T /PID <pid>`, then wait |

Common to both: argv list only, never a shell string; `stdin=DEVNULL`; stdout and stderr
streamed to a log file; a timeout (`tool_timeout_s` by default); a missing executable
raises `ToolMissingError` (exit 5); a non-zero exit or timeout raises `ToolError` with the
log path and the last 4,000 bytes of output.

The child environment is an allowlist (`PATH`, `HOME`, `USERPROFILE`, `SYSTEMROOT`, `TEMP`,
`TMP`, `TMPDIR`, `LANG`, `LC_ALL`, `FONTCONFIG_PATH`, `FONTCONFIG_FILE`, `XDG_CACHE_HOME`,
`COMSPEC`, `PATHEXT`, `WINDIR`); the Windows entries are needed for executables to start
there. API keys must be passed explicitly.

## Consequences

- The offline stages (prepare to critique) ran on Windows while these docs were written,
  but they make no `run_tool` calls. The Windows kill path and the media stages on Windows
  were not exercised, because ffmpeg was not installed on that machine.
- On Windows the tree kill is immediate (`/F`); there is no grace period.
- `taskkill` must be on `PATH`, which it is on standard Windows installs.
