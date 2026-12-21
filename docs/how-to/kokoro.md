# How to install and use Kokoro

Kokoro-82M is the default narrator (`tts.engine: kokoro`). It is Apache-2.0, outputs 24 kHz
mono, and for English gives word timestamps at no extra cost
([model card](https://huggingface.co/hexgrad/Kokoro-82M)).

## 1. Install the extra

```bash
uv sync --locked --dev --extra tts-kokoro
```

This installs `kokoro>=0.9.4,<0.10` and `soundfile`, which pull in PyTorch. The `kokoro`
wheel supports Python below 3.13, which is one reason the project pins 3.12
([ADR 0001](../decisions/0001-python-3-12-and-uv.md)).

## 2. Install espeak-ng

Kokoro's phonemiser needs the `espeak-ng` system package:

```bash
sudo apt-get install -y espeak-ng      # Debian, Ubuntu, the dev container, CI
```

On other systems install espeak-ng from its project and make sure it is on `PATH`; this
was not tested here. `uv run storyforge doctor` reports whether `espeak-ng` is found and
whether Kokoro imports.

espeak-ng is GPL-3.0. The registry marks it usable commercially because Storyforge runs it
as a separate process and neither links nor redistributes it.

## 3. First run

The first synthesis downloads the model from Hugging Face (`hexgrad/Kokoro-82M`), so the
first voice stage needs network access. Later runs use the Hugging Face cache, and every
synthesised line is also stored in Storyforge's cross-run cache
(`<cache>/storyforge/tts/<key>.wav`), keyed by text, voice, speed, engine version and
language.

```bash
uv run storyforge run "Why octopuses have three hearts"
```

No `--tts` flag is needed; Kokoro is the default.

## Settings

| Key | Default | Notes |
|---|---|---|
| `tts.voice` | `af_heart` | Graded A in Kokoro's `VOICES.md`; a comma-separated list such as `af_heart,af_bella` blends voices |
| `tts.speed` | `1.0` | |
| `tts.lang_code` | `a` | `a` American, `b` British English; also `e`, `f`, `h`, `i`, `p`, `j`, `z` |
| `tts.aligner` | `native` | Used only when the engine gives no word times |

## Word timestamps

With `lang_code` `a` or `b`, Kokoro returns `start_ts` and `end_ts` per token. Storyforge
adds the running offset when a line yields several chunks, glues punctuation tokens without
times to the previous word, and then reconciles the tokens with the display words.

Kokoro's timestamp code carries an upstream TODO about a 3-frame offset at chunk starts:
expect errors of tens of milliseconds there. The practical accuracy was not measured.

Other languages give no timestamps. Then:

- `aligner: native` falls back to a character-proportional estimate and warns per line;
- `aligner: faster-whisper` transcribes each line and aligns it. faster-whisper is not in
  any extra; install it with `uv pip install faster-whisper`. It is MIT and cleared in the
  registry;
- `aligner: ctc` fails: the default CTC weights are CC-BY-NC and no adapter exists.

## Known limits

- Kokoro works best at roughly 100 to 200 tokens per call and weaker under about 10 to 20
  (spec section 9.1). Storyforge synthesises one call per line and does not group short
  lines.
- Homographs such as "bass", "bow", "lead" and "wind" are not disambiguated. Use Kokoro's
  inline override in the script text, for example `[Kokoro](/kˈOkəɹO/)`.
- Synthesis runs in process on the CPU unless PyTorch finds a GPU. No first-party CPU
  benchmark exists.
- The CI job that installs Kokoro is manual only (`workflow_dispatch`).
