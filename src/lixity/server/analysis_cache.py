"""Bounded reuse of paragraph profiles across excerpt requests.

Profiling a large manuscript dominates an excerpt with analysis marks, while
the source and the project settings usually stay unchanged between the option
changes of one dialog. The cache keeps exactly that result: one entry, keyed by
the source digest, the language and the project settings, and only while the
retained profiles fit the paragraph budget.
"""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from collections.abc import Mapping
from threading import Lock
from typing import Any


class ParagraphAnalysisCache:
    """Keep recently profiled paragraphs by exact source and option identity."""

    def __init__(self, *, max_entries: int = 1, max_paragraphs: int = 20_000) -> None:
        self._max_entries = max_entries
        self._max_paragraphs = max_paragraphs
        self._lock = Lock()
        self._items: OrderedDict[str, list[Any]] = OrderedDict()

    @staticmethod
    def key(source_sha256: str, language: str, settings: Mapping[str, Any]) -> str:
        """One digest over everything that changes the profiled paragraphs."""
        payload = json.dumps(settings, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(
            f"{source_sha256}\0{language}\0{payload}".encode()
        ).hexdigest()

    def get(self, key: str) -> list[Any] | None:
        with self._lock:
            paragraphs = self._items.get(key)
            if paragraphs is not None:
                self._items.move_to_end(key)
            return paragraphs

    def put(self, key: str, paragraphs: list[Any]) -> None:
        if len(paragraphs) > self._max_paragraphs:
            return
        with self._lock:
            self._items.pop(key, None)
            self._items[key] = paragraphs
            while len(self._items) > self._max_entries:
                self._items.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
