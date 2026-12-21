"""TTS engine protocol."""

from __future__ import annotations

from array import array
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class SpokenWord:
    text: str
    start_s: float
    end_s: float


@dataclass
class LineAudio:
    samples: array[int]  # int16 mono
    sample_rate: int
    words: list[SpokenWord] | None  # None = engine has no native timings
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def duration_s(self) -> float:
        return len(self.samples) / self.sample_rate


class VoiceRefusedError(RuntimeError):
    """A voice configuration the pipeline must not use (for example a clone without consent)."""


class TTSEngine(Protocol):
    name: str
    version: str
    component: str  # registry id

    def synth(self, text: str, *, voice: str, speed: float) -> LineAudio: ...
