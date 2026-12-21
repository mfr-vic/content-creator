# CLI reference

Source: `src/storyforge/cli.py` (Typer). Entry point: `storyforge` (`uv run storyforge ...`)
or `python -m storyforge`.

## Global options

These go before the command.

| Option | Effect |
|---|---|
| `-c, --config PATH` | YAML config file (default `config/storyforge.yaml`). Must exist, or the CLI exits 2. |
| `-v, --verbose` | Repeatable. Any value above 0 turns on debug logging. |
| `--llm NAME` | Overrides `llm.provider`: `anthropic`, `fake`, `fixture`, `ollama` |
| `--tts NAME` | Overrides `tts.engine`: `kokoro`, `voicestudio`, `fake` |

Example: `uv run storyforge --llm fake --tts fake run "Why octopuses have three hearts"`.

## Exit codes

| Code | Meaning | Raised by |
|---|---|---|
| 0 | success | |
| 1 | stage failure | `StageFailedError`, `BudgetExceededError`, `LLMOutputError`, `RunLockedError`, uncaught errors |
| 2 | usage error | Typer usage errors, a missing run (`FileNotFoundError`), a missing config file |
| 3 | licence gate refused | `GateRefusedError`; printed as a list of reasons |
| 4 | approval missing | `ApprovalMissingError`; also when you answer "no" in `approve` |
| 5 | external tool missing | `ToolMissingError` (ffmpeg, ffprobe); also `doctor` when a required tool is absent |

## Commands

### `run TOPIC`

Create a run and execute stages up to `--until`.

| Option | Default | Effect |
|---|---|---|
| `TOPIC` | required | A topic string, or a path to a brief file (`.json`, `.yaml`, `.yml`) |
| `--until STAGE` | `assemble` | Last stage to run. Publish needs `--until publish` or `stage publish`. |
| `--run ID` | generated | Name the run, or reuse an existing run with that id |
| `--commercial / --non-commercial` | from settings | Commercial mode for a new run |
| `--force STAGE` | none | Ignore the cache for this stage; repeatable |
| `--source PATH` | none | Research file copied into `inputs/`; repeatable; only used when the run is created |

The run id is `YYYYMMDD-HHMMSS-<first 6 hex of the topic's SHA-256>`. The command prints the
run id, then a table of stage, status, time, tokens and cost.

### `resume RUN_ID`

Continue an existing run. Cached stages are skipped.

| Option | Default |
|---|---|
| `--until STAGE` | `assemble` |
| `--force STAGE` | none, repeatable |

### `stage <name> RUN_ID [--force]`

One subcommand per stage: `prepare`, `ideate`, `script`, `critique`, `voice`, `visuals`,
`verify`, `assemble`, `publish`. Runs only that stage of an existing run. Every upstream
stage must already be `succeeded` or `cached`. `--force` ignores the cache.

### `approve RUN_ID`

Print a review (video path, sources and licences from `credits.json`, every stage warning,
every decision, manual disclosure steps for the configured platforms, the AI disclosure
flag) and ask for confirmation. On "yes", record an `Approval` in the manifest with the
approver, time, note and the SHA-256 of `07_assemble/final.mp4`.

| Option | Default |
|---|---|
| `--by NAME` | the OS user name |
| `--note TEXT` | none |
| `-y, --yes` | ask |

Exit 1 if `final.mp4` does not exist or the run is locked; exit 2 if the run does not
exist; exit 4 if you decline.

### `report RUN_ID`

Print the stage table and totals from the manifest. Exit 2 if the run does not exist.

### `schema [--out DIR] [--check]`

Export the JSON Schemas of `Brief`, `Idea`, `BeatSheet`, `Script`, `WordTiming`, `Shot`,
`Chosen`, `Ideas`, `CritiqueReport`, `VerifyReport`, `Manifest` and `Settings` to
`schemas/<name>.schema.json`. `--check` compares instead of writing and exits 1 on drift.

Deviation from the spec: the spec names the files
`schemas/<name>.v<schema_version>.schema.json`; the code writes them without the version.

### `doctor`

Report `ffmpeg` and `ffprobe` (required), `espeak-ng`, `node` and `claude` (optional),
whether `ANTHROPIC_API_KEY`, `PEXELS_API_KEY` and `PIXABAY_API_KEY` are set (never their
values), whether Kokoro is installed, and the licence gate result in the configured mode.
Exit 3 if the gate refuses, else 5 if a required tool is missing.

`doctor` does not check that ffmpeg has libass. Check with
`ffmpeg -hide_banner -filters | grep " ass "`.

### `metrics RUN_ID`

Append one record to `runs/<id>/metrics.jsonl`.

| Option | Default | Effect |
|---|---|---|
| `--platform NAME` | `youtube` | |
| `--video-id ID` | from `publish.state.json` | |
| `--set field=value` | none | Repeatable; the value is parsed as JSON when possible |
| `--pull` | off | YouTube only: pull the audience retention curve through the Analytics API |

Recognised fields: `views`, `likes`, `comments`, `shares`, `saves`, `avg_view_duration_s`,
`avg_view_pct`, `skip_rate_3s`, `retention_curve`. Each record also carries the creative
variables of the run (template, arc, style card, tension mode, hook type, duration,
caption mode, voice). The `--pull` path has not been run against the live API.

### `version`

Print the package version.

## Other entry points

`python -m storyforge.licence.gate` runs the licence gate for CI:

| Option | Default |
|---|---|
| `--config PATH` | `config/storyforge.yaml` |
| `--components PATH` | `components_file` from the settings |
| `--pip-licenses PATH` | none; output of `pip-licenses --format=json` |
| `--overrides PATH` | `config/licence_overrides.yaml` |
| `--commercial` / `--non-commercial` | from the settings |

It exits 3 when refused, else 0.
