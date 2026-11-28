"""Worker assíncrono para exportação/mesclagem atômica com progresso real e cancelamento."""

from __future__ import annotations

from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QThread, Signal

from dv_pdf_suite.core.pdf_engine import ExportOptions, PdfEngine
from dv_pdf_suite.models.document import PageItem, SourceDocument


class ExportWorker(QThread):
    """Executa PdfEngine.export_pages fora da thread principal da UI."""

    progress = Signal(int, int, str)  # (atual, total, mensagem)
    succeeded = Signal(Path)
    cancelled = Signal()
    failed = Signal(str)

    def __init__(
        self,
        pages: list[PageItem],
        documents: dict[str, SourceDocument],
        output_path: Path,
        options: ExportOptions | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._pages = list(pages)
        self._documents = dict(documents)
        self._output_path = Path(output_path)
        self._options = options or ExportOptions()
        self._cancel_event = Event()

    def cancel(self) -> None:
        """Sinaliza cancelamento cooperativo da exportação."""
        self._cancel_event.set()

    def run(self) -> None:
        try:
            saved = PdfEngine.export_pages(
                pages=self._pages,
                documents=self._documents,
                output_path=self._output_path,
                options=self._options,
                progress_cb=self._emit_progress,
                is_cancelled=self._cancel_event.is_set,
            )
        except InterruptedError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(saved)

    def _emit_progress(self, current: int, total: int, message: str) -> None:
        self.progress.emit(current, total, message)
