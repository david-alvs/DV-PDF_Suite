"""Gerenciador assíncrono de renderização de miniaturas com QThreadPool e cache LRU."""

from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QImage, QPixmap

from dv_pdf_suite.core.cache import RenderedImage, ThumbnailCache
from dv_pdf_suite.core.pdf_engine import PdfEngine
from dv_pdf_suite.models.document import PageItem, SourceDocument
from dv_pdf_suite.utils.logger import get_logger

_log = get_logger("thumbnail_worker")


def rendered_image_to_pixmap(rendered: RenderedImage) -> QPixmap:
    """Converte um buffer RGB bruto em QPixmap (executar na thread da UI)."""
    qimg = QImage(
        rendered.data,
        rendered.width,
        rendered.height,
        rendered.bytes_per_line,
        QImage.Format.Format_RGB888,
    )
    return QPixmap.fromImage(qimg.copy())


class _ThumbnailSignals(QObject):
    finished = Signal(tuple, object)  # (cache_key, RenderedImage | None)


class _ThumbnailTask(QRunnable):
    """Tarefa executada em worker thread para renderizar uma única miniatura."""

    def __init__(
        self,
        cache_key: tuple[object, ...],
        page_item: PageItem,
        source_doc: SourceDocument | None,
        max_side_px: int,
        generation: int,
        manager_generation_fn: object,
    ) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self.signals = _ThumbnailSignals()
        self._cache_key = cache_key
        self._page_item = page_item
        self._source_doc = source_doc
        self._max_side_px = max_side_px
        self._generation = generation
        self._manager_generation_fn = manager_generation_fn

    def run(self) -> None:
        # Evita trabalho inútil se o usuário já mudou de zoom/limpou o workspace
        if (
            callable(self._manager_generation_fn)
            and self._manager_generation_fn() != self._generation
        ):
            self.signals.finished.emit(self._cache_key, None)
            return

        try:
            rendered = PdfEngine.render_page(
                page_item=self._page_item,
                source_doc=self._source_doc,
                max_side_px=self._max_side_px,
            )
            self.signals.finished.emit(self._cache_key, rendered)
        except Exception as exc:
            _log.warning("Falha ao renderizar miniatura %s: %s", self._cache_key, exc)
            self.signals.finished.emit(self._cache_key, None)


class ThumbnailManager(QObject):
    """Coordena cache LRU em memória + fila assíncrona sem duplicação de tarefas."""

    thumbnail_ready = Signal(tuple)  # Emite cache_key pronta

    def __init__(self, max_memory_mb: int = 180, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._max_memory_mb = max(16, max_memory_mb)
        self._cache = ThumbnailCache(max_memory_mb=self._max_memory_mb)
        self._pixmap_cache: OrderedDict[tuple[object, ...], QPixmap] = OrderedDict()
        self._in_flight: set[tuple[object, ...]] = set()
        self._generation: int = 0
        self._priority_seq: int = 0
        self._pool = QThreadPool(self)
        # Mantém paralelismo equilibrado sem saturar a CPU
        self._pool.setMaxThreadCount(max(2, min(4, QThreadPool.globalInstance().maxThreadCount())))

    @property
    def max_memory_mb(self) -> int:
        return self._max_memory_mb

    @property
    def cache_used_bytes(self) -> int:
        return self._cache.used_bytes

    @property
    def cache_entry_count(self) -> int:
        return self._cache.entry_count

    @property
    def pixmap_cache_count(self) -> int:
        return len(self._pixmap_cache)

    @staticmethod
    def build_key(page_item: PageItem, bucket_px: int) -> tuple[object, ...]:
        return (*page_item.cache_key_base, bucket_px)

    @staticmethod
    def quantize_resolution(target_px: int) -> int:
        """Agrupa resoluções em degraus discretos para maximizar cache hits e nitidez HiDPI."""
        if target_px <= 220:
            return 220
        if target_px <= 340:
            return 340
        if target_px <= 480:
            return 480
        return 640

    def get_pixmap(
        self,
        page_item: PageItem,
        source_doc: SourceDocument | None,
        target_px: int,
    ) -> QPixmap | None:
        """Retorna QPixmap se estiver em cache; caso contrário agenda renderização assíncrona."""
        bucket = self.quantize_resolution(target_px)
        key = self.build_key(page_item, bucket)

        pix = self._pixmap_cache.get(key)
        if pix is not None:
            self._pixmap_cache.move_to_end(key)
            return pix

        rendered = self._cache.get(key)
        if rendered is not None:
            pix = rendered_image_to_pixmap(rendered)
            self._store_pixmap(key, pix)
            return pix

        if key not in self._in_flight:
            self._in_flight.add(key)
            # Prioridade crescente (LIFO efetivo): páginas solicitadas mais recentemente
            # (visíveis agora após rolagem rápida) são renderizadas antes das antigas.
            self._priority_seq += 1
            task = _ThumbnailTask(
                cache_key=key,
                page_item=page_item,
                source_doc=source_doc,
                max_side_px=bucket,
                generation=self._generation,
                manager_generation_fn=lambda: self._generation,
            )
            task.signals.finished.connect(self._on_task_finished)
            self._pool.start(task, priority=self._priority_seq)

        return None

    def _store_pixmap(self, key: tuple[object, ...], pixmap: QPixmap) -> None:
        self._pixmap_cache[key] = pixmap
        self._pixmap_cache.move_to_end(key)
        # Mantém cache LRU de QPixmap limitado para não vazar memória GPU/Qt
        while len(self._pixmap_cache) > 260:
            self._pixmap_cache.popitem(last=False)

    def _on_task_finished(self, cache_key: tuple[object, ...], rendered: object) -> None:
        self._in_flight.discard(cache_key)
        if isinstance(rendered, RenderedImage):
            self._cache.put(cache_key, rendered)
            self._store_pixmap(cache_key, rendered_image_to_pixmap(rendered))
            self.thumbnail_ready.emit(cache_key)

    def cancel_pending(self) -> None:
        """Invalida tarefas pendentes antigas (sem travar a UI)."""
        self._generation += 1
        self._priority_seq = 0
        self._in_flight.clear()
        self._pool.clear()

    def clear_all(self) -> None:
        self.cancel_pending()
        self._cache.clear()
        self._pixmap_cache.clear()
        PdfEngine.release_cached_handles()

    def shutdown(self) -> None:
        self.cancel_pending()
        self._pool.waitForDone(1500)
        PdfEngine.release_cached_handles()
