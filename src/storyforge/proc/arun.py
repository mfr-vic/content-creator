"""Bounded parallel execution of independent per-line or per-shot jobs.

The spec sketches an asyncio variant over ``create_subprocess_exec``. Every job here
already goes through :func:`run_tool`, so the async layer only needs to bound concurrency;
running ``run_tool`` in worker threads keeps the process-group kill logic in one place.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable, Sequence
from typing import TypeVar

T = TypeVar("T")


def default_parallelism() -> int:
    return max(1, min(4, (os.cpu_count() or 2) // 2))


async def gather_bounded[T](jobs: Sequence[Callable[[], T]], limit: int) -> list[T]:
    sem = asyncio.Semaphore(max(1, limit))

    async def one(job: Callable[[], T]) -> T:
        async with sem:
            return await asyncio.to_thread(job)

    return list(await asyncio.gather(*(one(j) for j in jobs)))


def run_bounded[T](jobs: Sequence[Callable[[], T]], limit: int) -> list[T]:
    """Run jobs with at most ``limit`` at once; results keep the input order."""
    if limit <= 1 or len(jobs) <= 1:
        return [j() for j in jobs]
    return asyncio.run(gather_bounded(jobs, limit))
