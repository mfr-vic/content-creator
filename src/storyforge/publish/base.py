"""Publisher interface (spec 11, proposed): prepare, upload, status."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


@dataclass
class PublishResult:
    platform: str
    mode: str  # api | dry_run | manual
    platform_video_id: str | None = None
    url: str | None = None
    sent: dict[str, Any] = field(default_factory=dict)
    checklist: str | None = None  # run-relative path of a manual checklist


class Publisher(Protocol):
    platform: str

    def prepare(self, video: Path, meta: dict[str, Any], disclosure: dict[str, Any]) -> list[str]:
        """Return problems that block the upload."""
        ...

    def upload(
        self, video: Path, meta: dict[str, Any], disclosure: dict[str, Any]
    ) -> PublishResult: ...

    def status(self, platform_video_id: str) -> dict[str, Any]: ...
