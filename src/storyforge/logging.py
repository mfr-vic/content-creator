"""structlog setup: JSON lines per stage plus a console renderer.

Event names are dotted and past tense: ``stage.started``, ``stage.cached``,
``llm.call.finished``, ``licence.gate.refused`` and so on.
"""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

import structlog

SECRET_KEY = re.compile(r"(?i)(key|token|secret|password|authorization)")
# Field names that match SECRET_KEY but never hold a secret: counts and content hashes.
SAFE_KEY = re.compile(r"(?i)(_tokens$|^tokens$|cache_key$|^max_tokens$)")


def _is_secret_key(name: str) -> bool:
    return bool(SECRET_KEY.search(name)) and not SAFE_KEY.search(name)


SECRET_VALUE = re.compile(
    r"(sk-ant-[A-Za-z0-9_\-]{8,}|Bearer\s+[A-Za-z0-9._\-]{8,}|(?<=[?&]key=)[^&'\"\s]+)"
)


def _scrub(value: Any) -> Any:
    if isinstance(value, str):
        return SECRET_VALUE.sub("[REDACTED]", value)
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if _is_secret_key(str(k)) and v else _scrub(v))
            for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [_scrub(v) for v in value]
    return value


def redact_secrets(
    _logger: Any, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    for k in list(event_dict):
        v = event_dict[k]
        if k != "event" and _is_secret_key(k) and v:
            event_dict[k] = "[REDACTED]"
        else:
            event_dict[k] = _scrub(v)
    return event_dict


_file_handler: logging.Handler | None = None


def configure_logging(verbose: int = 0) -> None:
    shared: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        redact_secrets,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.DEBUG if verbose else logging.INFO
        ),
        cache_logger_on_first_use=False,
    )
    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processor=structlog.dev.ConsoleRenderer(colors=sys.stderr.isatty())
        )
    )
    console.setLevel(logging.DEBUG if verbose else logging.WARNING if verbose < 0 else logging.INFO)
    root = logging.getLogger()
    root.handlers = [console]
    root.setLevel(logging.DEBUG)


def attach_stage_file(log_path: Path | None) -> None:
    """Send subsequent records to ``runs/<id>/logs/<stage>.jsonl`` (one file per stage)."""
    global _file_handler  # noqa: PLW0603
    root = logging.getLogger()
    if _file_handler is not None:
        root.removeHandler(_file_handler)
        _file_handler.close()
        _file_handler = None
    if log_path is None:
        return
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(processor=structlog.processors.JSONRenderer())
    )
    root.addHandler(handler)
    _file_handler = handler


def get_logger(name: str = "storyforge") -> Any:
    return structlog.get_logger(name)
