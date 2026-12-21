from types import SimpleNamespace

from storyforge.tts.kokoro_engine import KokoroEngine


class _Audio:
    def __init__(self, n: int) -> None:
        self.n = n

    def cpu(self) -> "_Audio":
        return self

    def numpy(self) -> "_Audio":
        return self

    def tolist(self) -> list[float]:
        return [0.0] * self.n


def _tok(text: str, start: float | None, end: float | None) -> SimpleNamespace:
    return SimpleNamespace(text=text, start_ts=start, end_ts=end)


def test_punctuation_is_glued_whether_or_not_it_is_timed() -> None:
    eng = object.__new__(KokoroEngine)  # skip loading the real model
    eng.lang_code, eng.version = "a", "test"
    chunk = SimpleNamespace(
        audio=_Audio(24000),
        tokens=[
            _tok("hearts", 0.1, 0.5),
            _tok(",", 0.5, 0.6),  # newer misaki times punctuation
            _tok("and", 0.6, 0.8),
            _tok(".", None, None),
        ],
    )
    eng.pipe = lambda *_a, **_k: [chunk, chunk]
    words = eng.synth("x", voice="af_heart", speed=1.0).words
    assert words is not None
    assert [w.text for w in words] == ["hearts,", "and.", "hearts,", "and."]
    assert (words[0].end_s, words[2].start_s) == (0.6, 1.1)  # second chunk offset by 1 s
