"""Cache LRU thread-safe com limite de memória para miniaturas renderizadas."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock


@dataclass(frozen=True, slots=True)
class RenderedImage:
    """Buffer RGB bruto renderizado pelo motor PyMuPDF/Pillow (agnóstico de Qt)."""

    width: int
    height: int
    bytes_per_line: int
    data: bytes

    @property
    def size_bytes(self) -> int:
        return len(self.data)


class ThumbnailCache:
    """Cache LRU limitado em megabytes para manter o consumo de RAM sob controle."""

    def __init__(self, max_memory_mb: int = 180) -> None:
        self._max_bytes = max(16, max_memory_mb) * 1024 * 1024
        self._current_bytes = 0
        self._store: OrderedDict[tuple[object, ...], RenderedImage] = OrderedDict()
        self._lock = RLock()

    def get(self, key: tuple[object, ...]) -> RenderedImage | None:
        with self._lock:
            item = self._store.get(key)
            if item is not None:
                self._store.move_to_end(key)
            return item

    def put(self, key: tuple[object, ...], image: RenderedImage) -> None:
        with self._lock:
            existing = self._store.pop(key, None)
            if existing is not None:
                self._current_bytes -= existing.size_bytes

            self._store[key] = image
            self._current_bytes += image.size_bytes

            while self._current_bytes > self._max_bytes and len(self._store) > 1:
                _, evicted = self._store.popitem(last=False)
                self._current_bytes -= evicted.size_bytes

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
            self._current_bytes = 0

    @property
    def entry_count(self) -> int:
        with self._lock:
            return len(self._store)

    @property
    def used_bytes(self) -> int:
        with self._lock:
            return self._current_bytes
