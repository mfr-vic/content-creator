"""Word-timing alignment, trimming, subtitle chunking and shot coverage (property tests)."""

from __future__ import annotations

import itertools
from array import array

from hypothesis import given, settings
from hypothesis import strategies as st

from storyforge.media.ass import chunk_subtitles
from storyforge.models.common import Script, ScriptLine, WordTiming
from storyforge.stages.visuals import plan_shots
from storyforge.stages.voice import check_invariants
from storyforge.tts.align import enforce_monotonic, proportional, reconcile
from storyforge.tts.audio import silence, sine, trim_silence
from storyforge.tts.base import SpokenWord
from storyforge.tts.fake import FakeTTS


@st.composite
def word_timings(draw: st.DrawFn) -> list[WordTiming]:
    n = draw(st.integers(1, 60))
    durs = draw(st.lists(st.floats(0.03, 1.2, allow_nan=False), min_size=n, max_size=n))
    gaps = draw(st.lists(st.floats(0.0, 0.5, allow_nan=False), min_size=n, max_size=n))
    t, out = 0.0, []
    for i, (d, g) in enumerate(zip(durs, gaps, strict=True)):
        t += g
        out.append(
            WordTiming(line_id=f"L{i // 7 + 1:03d}", index=i, word=f"w{i}", start_s=t, end_s=t + d)
        )
        t += d
    return out


@given(word_timings(), st.integers(1, 6))
def test_chunks_partition_words(words: list[WordTiming], max_words: int) -> None:
    chunks = chunk_subtitles(words, max_words=max_words)
    assert [w for c in chunks for w in c.words] == words
    assert all(a.end_s <= b.start_s + 1e-9 for a, b in itertools.pairwise(chunks))
    assert all(len(c.words) <= max_words for c in chunks)


@given(
    st.lists(st.text("abcdefgh", min_size=1, max_size=9), min_size=1, max_size=30),
    st.floats(0.5, 20),
)
def test_proportional_is_monotonic_and_bounded(display: list[str], dur: float) -> None:
    out = proportional(display, dur)
    assert len(out) == len(display)
    assert all(a.start_s <= b.start_s for a, b in itertools.pairwise(out))
    assert all(w.start_s <= w.end_s <= dur + 1e-6 for w in out)


def test_reconcile_maps_numbers_and_fills_gaps() -> None:
    display = ["You", "get", "3", "clues", "today."]
    recog = [
        SpokenWord("you", 0.0, 0.2),
        SpokenWord("get", 0.2, 0.4),
        SpokenWord("three", 0.4, 0.7),
        SpokenWord("today", 1.0, 1.3),
    ]
    timed, ratio = reconcile(display, recog, 1.5)
    assert [w.text for w in timed] == display
    assert ratio == 0.8
    assert timed[3].start_s >= timed[2].end_s and timed[3].end_s <= timed[4].start_s


def test_enforce_monotonic_clamps_overlaps() -> None:
    out = enforce_monotonic([SpokenWord("a", 0.5, 0.4), SpokenWord("b", 0.3, 0.6)], 1.0)
    assert out[0].start_s <= out[0].end_s <= out[1].start_s


def test_trim_reports_front_offset_exactly() -> None:
    sr = 24000
    samples = array("h", silence(0.25, sr)) + sine(0.5, sr) + silence(0.3, sr)
    trimmed, front = trim_silence(samples, sr, -50, keep_ms=0)
    assert abs(front / sr - 0.25) < 0.002
    assert abs(len(trimmed) / sr - 0.5) < 0.01


def test_fake_tts_words_shift_after_trim() -> None:
    audio = FakeTTS().synth("one two three", voice="v", speed=1.0)
    _, front = trim_silence(audio.samples, audio.sample_rate, -50, keep_ms=0)
    assert audio.words is not None
    assert abs(audio.words[0].start_s - front / audio.sample_rate) < 0.01


def test_check_invariants_catches_problems() -> None:
    ok = [
        WordTiming(line_id="L1", index=0, word="a", start_s=0, end_s=0.2),
        WordTiming(line_id="L1", index=1, word="b", start_s=0.2, end_s=0.5),
    ]
    assert check_invariants(ok, 0.5) == []
    late = [*ok, WordTiming(line_id="L1", index=2, word="c", start_s=0.1, end_s=0.9)]
    problems = check_invariants(late, 0.5)
    assert any("before the previous" in p for p in problems)
    assert any("after the audio" in p for p in problems)


@settings(max_examples=60)
@given(st.lists(st.tuples(st.integers(1, 4), st.floats(0.2, 4.0)), min_size=1, max_size=20))
def test_shots_cover_the_timeline(spec: list[tuple[int, float]]) -> None:
    lines, timings, t = [], [], 0.0
    beat = 1
    for i, (step, dur) in enumerate(spec):
        beat = min(beat + (step == 1), 6)
        lid = f"L{i + 1:03d}"
        lines.append(ScriptLine(id=lid, beat_id=f"B{beat}", text="x y"))
        timings.append(WordTiming(line_id=lid, index=0, word="x", start_s=t, end_s=t + dur / 2))
        t += dur
    script = Script(title="t", lines=lines)
    plans = plan_shots(script, timings, t)
    assert plans[0].start_s == 0
    assert abs(plans[-1].end_s - t) < 1e-9
    assert all(abs(a.end_s - b.start_s) < 1e-9 for a, b in itertools.pairwise(plans))
    assert sorted(ln.id for p in plans for ln in p.lines) == [ln.id for ln in lines]
