---
paths:
  - "src/storyforge/media/**"
  - "src/storyforge/stages/assemble.py"
  - "src/storyforge/stages/voice.py"
---
# Media code

- Command builders in `media/ffmpeg.py` are pure: they return `list[str]` and never touch the
  filesystem. Change one, then review the syrupy diff in `tests/golden/` and update it with
  `uv run pytest tests/golden --snapshot-update`.
- Every scene shares `enc_v`, which is what makes stream-copy concat valid. Do not add
  per-scene encoder options.
- Never hash rendered video in tests; assert with ffprobe (`media.ffprobe.check_clip`).
- Linear two-pass loudnorm is a constant gain and keeps word times valid. If pass 2 reports
  `dynamic`, the stage warns; do not silently accept a non-linear result.
- Word times: trim first, subtract the front offset, then add running offsets. Keep the
  invariants in `stages/voice.check_invariants` true.
