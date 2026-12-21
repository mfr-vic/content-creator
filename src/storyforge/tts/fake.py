"""FakeTTS: a sine tone of ``len(words) * 0.3 s`` with evenly spaced word timings.

Lead and tail silence are included so the trim-and-shift path is exercised in tests.
"""

from __future__ import annotations

from array import array

from storyforge.principles.text import words as split_words
from storyforge.tts.audio import silence, sine
from storyforge.tts.base import LineAudio, SpokenWord

SR = 24000
PER_WORD = 0.3
LEAD = 0.15
TAIL = 0.25


class FakeTTS:
    name = "fake"
    version = "1"
    component = "fake-tts"

    def synth(self, text: str, *, voice: str, speed: float) -> LineAudio:
        ws = split_words(text) or ["..."]
        per = PER_WORD / speed
        body = sine(len(ws) * per, SR, freq=180 + (len(text) % 7) * 20)
        samples = array("h", silence(LEAD, SR)) + body + silence(TAIL, SR)
        timed = [
            SpokenWord(w, round(LEAD + i * per, 4), round(LEAD + (i + 1) * per - 0.02, 4))
            for i, w in enumerate(ws)
        ]
        return LineAudio(samples, SR, timed, {"voice": voice})
