"""Last good GET responses, used (clearly marked with their age) when the core is down."""
from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any


class LastGoodCache:
    def __init__(self, max_items: int = 500) -> None:
        self._items: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._max = max_items

    def put(self, key: str, value: Any) -> None:
        self._items[key] = (time.time(), value)
        self._items.move_to_end(key)
        while len(self._items) > self._max:
            self._items.popitem(last=False)

    def get(self, key: str) -> tuple[Any, int] | None:
        """Return (value, age in minutes)."""
        hit = self._items.get(key)
        return None if hit is None else (hit[1], int((time.time() - hit[0]) // 60))
