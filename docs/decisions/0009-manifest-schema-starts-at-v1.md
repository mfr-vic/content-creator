# 0009. Manifest schema starts at version 1

- Status: accepted
- Date: 2026-12-21

## Context and Problem Statement

The spec's manifest example declares `schema_version: Literal[3]` and a migration table
`{1: _v1_to_v2, 2: _v2_to_v3}`. Those versions came from the design history of the
specification; no manifest of version 1 or 2 was ever written by any released code. Which
version should the first implementation use?

## Considered Options

1. Start at 3, as in the spec, with migrations for shapes that never existed.
2. Start at 1, with the migration mechanism in place and an empty table.

## Decision Outcome

Chosen: option 2. Deviation from the spec.

- `MANIFEST_SCHEMA_VERSION = 1` and `schema_version: Literal[1]`
  (`src/storyforge/models/manifest.py`).
- `src/storyforge/pipeline/manifest_io.py` keeps the forward-only mechanism:
  `MIGRATIONS: dict[int, Migration] = {}`, `migrate()` applies steps in order, a manifest
  newer than the code raises `ManifestTooNewError`, and an older one is copied to
  `manifest.v<N>.json.bak` before it is rewritten.
- `tests/unit/test_manifest_io.py` tests the chain with a synthetic migration table and the
  too-new refusal.

## Consequences

- No fictional migrations and no golden fixtures for shapes that never existed.
- The first change that removes, renames or retypes a manifest field must bump the version
  to 2, add `{1: _v1_to_v2}` and one golden fixture, and regenerate
  `schemas/manifest.schema.json`.
- The registry (`config/components.yaml`) and `Brief` also start at schema version 1.
