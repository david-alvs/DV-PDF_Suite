"""Diálogo limpo e frameless de progresso real com suporte a cancelamento (RN-010)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QWidget

from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class ExportProgressDialog(FramelessDialogBase):
    """Exibe progresso percentual real durante a gravação do PDF com botão Cancelar."""

    cancel_requested = Signal()

    def __init__(
        self,
        palette: ThemePalette,
        title: str = "Salvando PDF...",
        initial_status: str = "Preparando páginas...",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title=title,
            palette=palette,
            parent=parent,
            show_close_button=False,
        )
        self.setModal(True)
        self.setFixedWidth(460)

        self._status = QLabel(initial_status)
        self._status.setObjectName("MutedLabel")
        self._status.setWordWrap(True)
        self.body_layout.addWidget(self._status)

        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        self._bar.setTextVisible(False)
        self.body_layout.addWidget(self._bar)

        row = QHBoxLayout()
        self._pct_lbl = QLabel("0%")
        self._pct_lbl.setStyleSheet("font-weight: 700; font-size: 12px;")
        row.addWidget(self._pct_lbl)
        row.addStretch()

        self._cancel_btn = QPushButton("Cancelar")
        self._cancel_btn.setObjectName("SecondaryButton")
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self._on_cancel)
        row.addWidget(self._cancel_btn)
        self.body_layout.addLayout(row)

    def update_progress(self, current: int, total: int, message: str) -> None:
        pct = 100 if total <= 0 else min(100, int((current / total) * 100))
        self._bar.setValue(pct)
        self._pct_lbl.setText(f"{pct}%")
        self._status.setText(message)

    def _on_cancel(self) -> None:
        self._cancel_btn.setEnabled(False)
        self._cancel_btn.setText("Cancelando...")
        self._status.setText("Interrompendo operação com segurança...")
        self.cancel_requested.emit()
