"""Workers assíncronos para verificação e download de atualizações do GitHub (zero freeze)."""

from __future__ import annotations

from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QThread, Signal

from dv_pdf_suite.utils.updater import (
    UpdateCancelledError,
    UpdateCheckResult,
    UpdateInfo,
    check_for_updates,
    download_update_asset,
)


class UpdateCheckWorker(QThread):
    """Consulta o GitHub Releases em segundo plano sem bloquear a interface."""

    checked = Signal(object)  # UpdateCheckResult
    failed = Signal(str)

    def __init__(self, *, timeout: float = 6.0, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._timeout = timeout

    def run(self) -> None:
        try:
            result: UpdateCheckResult = check_for_updates(timeout=self._timeout)
            self.checked.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class UpdateDownloadWorker(QThread):
    """Baixa o patch ou instalador com progresso real, verificação SHA-256 e cancelamento."""

    progress = Signal(int, int, str)  # (done, total, status)
    succeeded = Signal(object)  # Path
    cancelled = Signal()
    failed = Signal(str)

    def __init__(
        self,
        info: UpdateInfo,
        *,
        dest_dir: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._info = info
        self._dest_dir = dest_dir
        self._cancel_event = Event()

    def cancel(self) -> None:
        self._cancel_event.set()

    def run(self) -> None:
        try:
            path: Path = download_update_asset(
                self._info,
                dest_dir=self._dest_dir,
                progress_cb=lambda done, total, msg: self.progress.emit(done, total, msg),
                is_cancelled=self._cancel_event.is_set,
            )
            self.succeeded.emit(path)
        except UpdateCancelledError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
