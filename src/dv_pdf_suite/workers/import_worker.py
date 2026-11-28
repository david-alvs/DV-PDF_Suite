"""Worker assíncrono para abertura/inspeção de múltiplos PDFs e imagens com progresso real."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QThread, Signal

from dv_pdf_suite.core.exceptions import (
    CorruptedPdfError,
    PasswordRequiredError,
    UnsupportedFileError,
)
from dv_pdf_suite.core.pdf_engine import PdfEngine
from dv_pdf_suite.models.document import SourceDocument


@dataclass(frozen=True, slots=True)
class ImportBatchResult:
    """Resultado consolidado de um lote de abertura de arquivos."""

    documents: list[SourceDocument]
    password_required: list[Path]
    errors: list[str]
    cancelled: bool


class ImportWorker(QThread):
    """Lê e valida arquivos PDF/imagem em background informando progresso etapa a etapa."""

    progress = Signal(int, int, str)  # (atual, total, mensagem)
    completed = Signal(object)  # ImportBatchResult

    def __init__(
        self,
        paths: list[Path],
        colors: list[str],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._paths = [Path(p) for p in paths]
        self._colors = list(colors)
        self._cancel_event = Event()

    def cancel(self) -> None:
        """Solicita cancelamento cooperativo da importação."""
        self._cancel_event.set()

    def run(self) -> None:
        total = len(self._paths)
        docs: list[SourceDocument] = []
        password_required: list[Path] = []
        errors: list[str] = []
        cancelled = False

        for idx, path in enumerate(self._paths):
            if self._cancel_event.is_set():
                cancelled = True
                break

            self.progress.emit(
                idx,
                total,
                f"Abrindo ({idx + 1} de {total}): {path.name}",
            )
            color = self._colors[idx] if idx < len(self._colors) else "#E11D48"

            try:
                doc = PdfEngine.inspect_file(path, color_hex=color)
                docs.append(doc)
            except PasswordRequiredError:
                password_required.append(path)
            except (UnsupportedFileError, CorruptedPdfError, OSError) as exc:
                errors.append(f"• {path.name}: {exc}")

        if not cancelled:
            self.progress.emit(total, total, "Organizando miniaturas na área de trabalho...")

        self.completed.emit(
            ImportBatchResult(
                documents=docs,
                password_required=password_required,
                errors=errors,
                cancelled=cancelled,
            )
        )
