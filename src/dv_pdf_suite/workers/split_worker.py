"""Worker assíncrono para divisão de PDF em múltiplos arquivos (RF-03.3, RN-010)."""

from __future__ import annotations

from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QThread, Signal

from dv_pdf_suite.core.pdf_engine import PdfEngine, SplitOptions
from dv_pdf_suite.models.document import PageItem, SourceDocument


class SplitWorker(QThread):
    """Executa PdfEngine.split_pdf fora da thread principal da UI."""

    progress = Signal(int, int, str)  # (atual, total, mensagem)
    succeeded = Signal(list)  # list[Path]
    cancelled = Signal()
    failed = Signal(str)

    def __init__(
        self,
        pages: list[PageItem],
        documents: dict[str, SourceDocument],
        output_dir: Path,
        options: SplitOptions,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._pages = list(pages)
        self._documents = dict(documents)
        self._output_dir = Path(output_dir)
        self._options = options
        self._cancel_event = Event()

    def cancel(self) -> None:
        """Sinaliza cancelamento cooperativo da divisão."""
        self._cancel_event.set()

    def run(self) -> None:
        try:
            created = PdfEngine.split_pdf(
                pages=self._pages,
                documents=self._documents,
                output_dir=self._output_dir,
                options=self._options,
                progress_cb=self._emit_progress,
                is_cancelled=self._cancel_event.is_set,
            )
        except InterruptedError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(created)

    def _emit_progress(self, current: int, total: int, message: str) -> None:
        self.progress.emit(current, total, message)
