# Tutorial: your first run

This tutorial takes you from a fresh clone to an offline run through the four text stages,
then to a rendered test video, an approval and a dry-run publish. It needs no API key.

You will:

1. install the project with uv;
2. run prepare, ideate, script and critique offline with the demo LLM;
3. read the manifest and the stage folders;
4. render a full video with the smoke-test profile;
5. approve it and run publish in dry-run mode.

## 1. Install

You need [uv](https://docs.astral.sh/uv/) (CI pins 0.14.0) and Git. uv installs Python
3.12 itself.

```bash
uv python install 3.12
uv sync --locked --dev
uv run storyforge version
```

`--dev` installs the test and lint tools but not PyTorch or Kokoro. The demo LLM and the
fake TTS engine need neither.

## 2. Run the text stages offline

```bash
uv run storyforge --llm fake --tts fake run "Why octopuses have three hearts" --until critique
```

`--llm fake` selects the offline demo provider, which writes deterministic scripts that
satisfy the blocking rules. `--tts fake` selects the fake narrator. Global options such as
these go before the command name.

The command prints the run id (for example `20261221-074426-f54619`), log lines for every
stage and LLM call, and a summary table:

```text
stage      status       time s    tokens    cost $
prepare    succeeded       0.3       214    0.0000
ideate     succeeded       1.6      5390    0.0000
script     succeeded       0.5      1063    0.0000
critique   succeeded       2.2      3709    0.0000
voice      pending           -         0    0.0000
...
```

Your times and run id will differ. Costs are zero because the demo provider is not billed.
Two warnings from critique, such as `rule emo.declared_arc_matches warned`, are normal: warn
rules are recorded and do not block.

Run it again with `resume` and every stage is served from the cache:

```bash
uv run storyforge --llm fake --tts fake resume <run-id> --until critique
```

The four stages now show `cached`.

## 3. Read the run

Everything lives under `runs/<run-id>/`:

```text
manifest.json            the run record
config.snapshot.yaml     resolved settings, no secrets
input.json               topic and inputs, written by the CLI
00_prepare/brief.json
01_ideate/ideas.json     every idea with novelty and usefulness
01_ideate/chosen.json    idea, template, arc, tension mode, style card
02_script/beats.json
02_script/script.v1.json
02_script/script.json
03_critique/critique.v1.json   every rule result, per round
03_critique/revisions.json
03_critique/script.json        the script later stages use
llm/<call_id>.request.json     full prompt of each call
llm/<call_id>.response.json    parsed reply and usage
logs/<stage>.jsonl             structured log per stage
```

Print the summary again at any time:

```bash
uv run storyforge report <run-id>
```

Open `manifest.json` in an editor and look for:

- `commercial`, `components` (the licence of every component in use) and `environment`;
- `stages.<name>.cache_key`, `inputs` and `outputs` (SHA-256 of every file);
- `stages.<name>.decisions`: each has an `id`, a `choice`, a `rationale`, `decided_by` and
  `principle_refs`. In the run above, ideate recorded `script.template = hook_turn_payoff`,
  `script.arc`, `script.tension_mode`, `script.style` and `ideate.mode`; script recorded
  `script.hook.choice` and `script.payoff`.
- `stages.critique.llm_calls`: 15 judge calls with model, prompt hashes and tokens.

A short way to list the decisions:

```bash
uv run python -c "import json,sys; m=json.load(open(sys.argv[1])); [print(d['id'], '=', d['choice']) for s in m['stages'].values() for d in s['decisions']]" runs/<run-id>/manifest.json
```

Try changing one setting that only critique reads, and see only critique rerun:

```bash
STORYFORGE_LLM__CRITIQUE_EFFORT=low uv run storyforge --llm fake --tts fake resume <run-id> --until critique
```

(In PowerShell, set `$env:STORYFORGE_LLM__CRITIQUE_EFFORT = "low"` first.)

## 4. Render a full video

The media stages need `ffmpeg` and `ffprobe` on `PATH`, and ffmpeg must be built with
libass for the caption filter. Check:

```bash
uv run storyforge doctor
ffmpeg -hide_banner -filters | grep " ass "
```

`doctor` reports a missing ffmpeg or ffprobe (exit 5) but does not check libass. The dev
container in `.devcontainer/` installs Debian's ffmpeg and espeak-ng.

Use the smoke-test profile, which the slow end-to-end test uses. `tests/fixtures/config_smoke.yaml`
sets the demo LLM and fake TTS, a 20-second target, one critique round with one judge
sample, the `test` visual route (ffmpeg's `testsrc2` pattern, no downloads), 108x192 frames
with a fast preset, and dry-run publishing to YouTube, TikTok and Instagram. Its
`runs_dir` is `tests/_artifacts/runs`, which Git ignores.

```bash
uv run storyforge -c tests/fixtures/config_smoke.yaml run "Why octopuses have three hearts" --run smoke1
```

The default `--until` is `assemble`. When it succeeds you have
`tests/_artifacts/runs/smoke1/07_assemble/final.mp4` plus `subtitles.ass`, `subtitles.srt`
and `cmd.json`, and `06_verify/report.json` with `passed: true`.

On Windows, install ffmpeg with `winget install Gyan.FFmpeg` (the full build includes
libass) and open a new terminal so it is on `PATH`. At the default 1080x1920 with
`preset: slow`, assembling a 40-second video takes a few minutes.

## 5. Approve and publish (dry run)

Publishing refuses any file that has not been approved:

```bash
uv run storyforge -c tests/fixtures/config_smoke.yaml stage publish smoke1   # exit 4
```

Review and approve. The review lists the sources, every warning, every decision and the
manual disclosure steps; answer `y` or pass `--yes`:

```bash
uv run storyforge -c tests/fixtures/config_smoke.yaml approve smoke1 --by "your name" --note "first test"
```

The approval stores the SHA-256 of `final.mp4`. Now publish:

```bash
uv run storyforge -c tests/fixtures/config_smoke.yaml stage publish smoke1
```

Because `publish.dry_run` is true, nothing is sent. Look in `08_publish/`:

- `upload.json`: the disclosure object and, per platform, the mode (`dry_run` for YouTube,
  `manual` for TikTok and Instagram) and the exact request body that would be sent;
- `tiktok_checklist.md` and `instagram_checklist.md`: the manual posting steps, including
  the AI label;
- `approval.json`.

If `final.mp4` changes after approval, publish exits 4 again until you approve the new
file.

## Next steps

- [Use real stock footage](../how-to/stock-footage.md)
- [Install Kokoro](../how-to/kokoro.md)
- [Upload to YouTube](../how-to/youtube-upload.md)
- [Stage reference](../reference/stages/prepare.md) and [CLI reference](../reference/cli.md)
