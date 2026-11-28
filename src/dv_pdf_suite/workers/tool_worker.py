"""Worker assíncrono genérico para ferramentas PDF em background (RN-010)."""

from __future__ import annotations

from collections.abc import Callable
from threading import Event
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

from dv_pdf_suite.core.pdf_engine import CancelCheck, ProgressCallback

ToolTask = Callable[[ProgressCallback, CancelCheck], Any]


class PdfToolWorker(QThread):
    """Executa qualquer operação do motor PDF fora da thread principal da UI."""

    progress = Signal(int, int, str)
    succeeded = Signal(object)
    cancelled = Signal()
    failed = Signal(str)

    def __init__(self, task: ToolTask, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._task = task
        self._cancel_event = Event()

    def cancel(self) -> None:
        """Sinaliza cancelamento cooperativo da tarefa."""
        self._cancel_event.set()

    def run(self) -> None:
        try:
            result = self._task(self._emit_progress, self._cancel_event.is_set)
        except InterruptedError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(result)

    def _emit_progress(self, current: int, total: int, message: str) -> None:
        self.progress.emit(current, total, message)
