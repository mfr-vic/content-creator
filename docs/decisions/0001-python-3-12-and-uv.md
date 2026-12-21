# 0001. Python 3.12 and uv

- Status: accepted
- Date: 2026-12-21

## Context and Problem Statement

Storyforge needs one Python version that every dependency accepts, and one tool for
installing Python, creating the environment, locking dependencies and running commands.

The default narrator package `kokoro` declares `>=3.10,<3.13` on PyPI and has had no release
since 2025-04-05; its GitHub `pyproject.toml` disagrees with the published wheel about the
upper bound. Typer, syrupy, Hypothesis, pydantic-settings, filelock and platformdirs need
3.11 or later. lemo-opuscar's `setup.sh` builds its own environment with Python 3.12
(spec section 2).

## Considered Options

1. Python 3.11.
2. Python 3.12.
3. Python 3.13, dropping the `kokoro` package or replacing it with `kokoro-onnx`.

For tooling: uv, or pip with a separate lock tool.

## Decision Outcome

Chosen: Python 3.12 (`requires-python = ">=3.12,<3.13"`, `.python-version` is `3.12`) and
uv with the `uv_build` backend.

- 3.12 satisfies every bound above and matches lemo-opuscar's environment.
- 3.13 is excluded by the `kokoro` wheel.
- uv installs Python, manages `.venv`, writes `uv.lock`, installs the `dev` dependency
  group by default, and runs the `storyforge` script entry point.

Heavy or optional dependencies are extras: `tts-kokoro` (PyTorch, Kokoro), `agent`
(claude-agent-sdk), `upload` (Google API client, keyring), `ollama`, `litellm`. The
`licence` group holds pip-licenses and reuse.

## Consequences

- `uv sync --locked --dev` gives a working offline pipeline without PyTorch.
- CI and the dev container pin uv 0.14.0 and install Python 3.12 through uv.
- The upper bound is tied to one unmaintained wheel. Revisit this ADR if a new `kokoro`
  wheel supports 3.13, or if Kokoro is replaced.
