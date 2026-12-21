"""ASS caption generation from word timings (spec section 10, captions).

``engage`` mode: 2-5 word chunks, one event per word with the active word popped, each
word's event extended to the next word's start so nothing flickers. ``signal`` mode: only
the emphasised term of each line (its ``on_screen_text``). A full SRT caption file is
written in both modes for accessibility.
"""

from __future__ import annotations

from dataclasses import dataclass

from storyforge.models.common import Script, WordTiming
from storyforge.settings import CaptionSettings, SafeZone


@dataclass(frozen=True)
class Chunk:
    words: list[WordTiming]

    @property
    def start_s(self) -> float:
        return self.words[0].start_s

    @property
    def end_s(self) -> float:
        return self.words[-1].end_s


def chunk_subtitles(
    words: list[WordTiming], *, max_words: int = 3, max_chars: int = 18, max_gap_s: float = 0.6
) -> list[Chunk]:
    """Partition words into chunks; every word appears exactly once, in order."""
    chunks: list[Chunk] = []
    cur: list[WordTiming] = []
    for w in words:
        if cur and (
            len(cur) >= max_words
            or len(" ".join(x.word for x in [*cur, w])) > max_chars
            or w.start_s - cur[-1].end_s > max_gap_s
            or w.line_id != cur[-1].line_id
        ):
            chunks.append(Chunk(cur))
            cur = []
        cur.append(w)
    if cur:
        chunks.append(Chunk(cur))
    return chunks


def escape(text: str) -> str:
    """Escape characters libass would read as override blocks or line breaks."""
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", " ")


def ass_time(t: float) -> str:
    cs = max(0, round(t * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, c = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def srt_time(t: float) -> str:
    ms = max(0, round(t * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def header(c: CaptionSettings) -> str:
    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n"
        "YCbCr Matrix: TV.709\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Cap,{c.font_name},{c.font_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,{c.outline},{c.shadow},5,{c.margin_x},{c.margin_x},0,1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )


def _event(start: float, end: float, text: str) -> str:
    return f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Cap,,0,0,0,,{text}\n"


def build_ass(words: list[WordTiming], script: Script, c: CaptionSettings) -> str:
    pos = f"{{\\an5\\pos(540,{c.y})}}"
    out = [header(c)]
    if c.mode == "signal":
        for line in script.lines:
            if not line.on_screen_text:
                continue
            lw = [w for w in words if w.line_id == line.id]
            if lw:
                out.append(
                    _event(lw[0].start_s, lw[-1].end_s, pos + escape(line.on_screen_text.upper()))
                )
        return "".join(out)
    pop = "\\fscx112\\fscy112\\t(0,90,\\fscx100\\fscy100)" if c.pop else ""
    hi = f"{{\\c&H{c.highlight_bgr}&{pop}}}"
    chunks = chunk_subtitles(
        words, max_words=c.max_words, max_chars=c.max_chars, max_gap_s=c.max_gap_s
    )
    for ch in chunks:
        for i, w in enumerate(ch.words):
            end = ch.words[i + 1].start_s if i + 1 < len(ch.words) else w.end_s
            parts = [
                (hi + escape(x.word.upper()) + "{\\r}") if j == i else escape(x.word.upper())
                for j, x in enumerate(ch.words)
            ]
            out.append(_event(w.start_s, max(end, w.start_s + 0.01), pos + " ".join(parts)))
    return "".join(out)


def build_srt(words: list[WordTiming], script: Script) -> str:
    """Full captions, one cue per script line, kept in every caption mode."""
    cues = []
    n = 0
    for line in script.lines:
        lw = [w for w in words if w.line_id == line.id]
        if not lw:
            continue
        n += 1
        cues.append(f"{n}\n{srt_time(lw[0].start_s)} --> {srt_time(lw[-1].end_s)}\n{line.text}\n")
    return "\n".join(cues)


def caption_band(c: CaptionSettings, lines: int = 1) -> tuple[int, int]:
    """Approximate vertical extent of the caption band in 1080x1920 coordinates."""
    height = int(c.font_size * 1.25 * lines + 2 * c.outline)
    return c.y - height // 2, c.y + height // 2


def caption_inside_safe_zone(c: CaptionSettings, z: SafeZone) -> bool:
    top, bottom = caption_band(c)
    left, right = c.margin_x, 1080 - c.margin_x  # libass wraps inside the margins
    return z.top <= top and bottom <= z.bottom and z.left <= left and right <= z.right
