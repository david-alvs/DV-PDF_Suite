"""Diálogo seguro e frameless para solicitação de senha de PDFs criptografados (RN-006)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class PasswordDialog(FramelessDialogBase):
    """Solicita a senha de abertura de um PDF protegido."""

    def __init__(
        self,
        file_name: str,
        palette: ThemePalette,
        error_message: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title="PDF Protegido por Senha", palette=palette, parent=parent)
        self.setFixedWidth(440)

        title = QLabel(f"O arquivo '{file_name}' exige senha de abertura")
        title.setStyleSheet("font-size: 14px; font-weight: 700;")
        title.setWordWrap(True)
        self.body_layout.addWidget(title)

        if error_message:
            err = QLabel(error_message)
            err.setStyleSheet(f"color: {palette.danger}; font-size: 12px; font-weight: 600;")
            err.setWordWrap(True)
            self.body_layout.addWidget(err)

        self._input = QLineEdit()
        self._input.setEchoMode(QLineEdit.EchoMode.Password)
        self._input.setPlaceholderText("Digite a senha do PDF...")
        self._input.returnPressed.connect(self.accept)
        self.body_layout.addWidget(self._input)

        show_cb = QCheckBox("Mostrar senha")
        show_cb.toggled.connect(
            lambda checked: self._input.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        self.body_layout.addWidget(show_cb)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(cancel_btn)

        ok_btn = QPushButton("Desbloquear")
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)
        buttons.addWidget(ok_btn)

        self.body_layout.addLayout(buttons)
        self._input.setFocus()

    @property
    def password(self) -> str:
        return self._input.text()
