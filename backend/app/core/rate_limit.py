"""Best-effort, process-local rate limiting and extraction concurrency control.

This is intentionally in-memory: it protects a single Render instance from
accidental burst usage, not distributed abuse. It is not authentication.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

import anyio

from app.core.config import settings
from app.core.errors import RateLimitError, UploadBusyError

_lock = threading.Lock()
_events: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_extraction_slots = threading.BoundedSemaphore(
    max(1, settings.max_concurrent_extractions)
)


def _check(bucket: str, identity: str, limit: int) -> None:
    key = (bucket, identity)
    now = time.monotonic()
    with _lock:
        queue = _events[key]
        while queue and now - queue[0] >= 60.0:
            queue.popleft()
        if len(queue) >= max(1, limit):
            raise RateLimitError("Too many requests. Please try again shortly.")
        queue.append(now)


def check_upload(identity: str) -> None:
    _check("upload", identity, settings.upload_rate_per_minute)


def check_extract(identity: str) -> None:
    _check("extract", identity, settings.extract_rate_per_minute)


class ExtractionSlot:
    """Non-blocking context manager for a bounded Gemini concurrency slot."""

    def __enter__(self) -> "ExtractionSlot":
        if not _extraction_slots.acquire(blocking=False):
            raise RateLimitError(
                "The service is busy with other extractions. Please retry shortly."
            )
        return self

    def __exit__(self, *_exc: object) -> None:
        _extraction_slots.release()


_upload_slots: anyio.Semaphore | None = None


def _get_upload_semaphore() -> anyio.Semaphore:
    global _upload_slots
    if _upload_slots is None:
        _upload_slots = anyio.Semaphore(max(1, settings.max_concurrent_ocr_uploads))
    return _upload_slots


@asynccontextmanager
async def upload_slot():
    """Reserve the single process-local heavy-upload slot without blocking the loop."""
    semaphore = _get_upload_semaphore()
    try:
        semaphore.acquire_nowait()
    except anyio.WouldBlock as exc:
        raise UploadBusyError() from exc
    try:
        yield
    finally:
        semaphore.release()


def reset_for_tests() -> None:
    with _lock:
        _events.clear()
    global _upload_slots
    _upload_slots = None
