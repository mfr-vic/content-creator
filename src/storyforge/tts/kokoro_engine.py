"""Kokoro-82M, the default narrator (spec section 9.1). Optional extra: ``tts-kokoro``.

English (``lang_code`` a or b) yields word timestamps in ``result.tokens``; timestamps are
relative to each Result's audio, so the running sample offset is added. Punctuation tokens
without times are glued to the previous word. The timestamp code carries an upstream TODO
about a 3-frame offset at chunk starts: expect tens of milliseconds of error there.
"""

from __future__ import annotations

from array import array
from typing import Any

from storyforge.tts.audio import float_to_int16
from storyforge.tts.base import LineAudio, SpokenWord

SR = 24000


class KokoroEngine:
    name = "kokoro"
    component = "kokoro-82m"

    def __init__(self, lang_code: str = "a") -> None:
        try:
            import kokoro  # noqa: PLC0415
            from kokoro import KPipeline  # noqa: PLC0415
        except ImportError as e:  # pragma: no cover - depends on the optional extra
            raise RuntimeError(
                "Kokoro is not installed: uv sync --extra tts-kokoro (Python 3.12, espeak-ng)"
            ) from e
        self.version = str(getattr(kokoro, "__version__", "0.9.x"))
        self.lang_code = lang_code
        self.pipe: Any = KPipeline(lang_code=lang_code, repo_id="hexgrad/Kokoro-82M")

    def synth(self, text: str, *, voice: str, speed: float) -> LineAudio:
        samples: array[int] = array("h")
        words: list[SpokenWord] = []
        offset = 0.0
        native = self.lang_code in ("a", "b")
        for r in self.pipe(text, voice=voice, speed=speed, split_pattern=None):
            audio = r.audio.cpu().numpy().tolist()
            for t in r.tokens or []:
                if t.start_ts is None or t.end_ts is None:
                    if words and t.text and not t.text.isalnum():
                        last = words[-1]
                        words[-1] = SpokenWord(last.text + t.text, last.start_s, last.end_s)
                    continue
                words.append(SpokenWord(t.text, offset + t.start_ts, offset + t.end_ts))
            samples.extend(float_to_int16(audio))
            offset += len(audio) / SR
        return LineAudio(
            samples,
            SR,
            words if native and words else None,
            {"voice": voice, "engine": f"kokoro {self.version}"},
        )
