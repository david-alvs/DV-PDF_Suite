"""Diálogo frameless moderno para Proteção de PDF com AES-256 e Permissões (RF-07.1)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.core.pdf_tools import SecurityOptions
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class ProtectDialog(FramelessDialogBase):
    """Configura senhas (usuário/proprietário) e permissões com criptografia AES-256."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(title="Proteger PDF com Senha (AES-256)", palette=palette, parent=parent)
        self.setFixedWidth(510)

        subtitle = QLabel(
            "Criptografia <b>AES-256</b> 100% local. Defina uma senha para abrir o documento "
            "e/ou controle quais ações serão permitidas."
        )
        subtitle.setObjectName("MutedLabel")
        subtitle.setTextFormat(Qt.TextFormat.RichText)
        subtitle.setWordWrap(True)
        self.body_layout.addWidget(subtitle)

        # --- Cartão de Senhas ---
        pw_card = QFrame()
        pw_card.setObjectName("OptionCard")
        pw_layout = QVBoxLayout(pw_card)
        pw_layout.setContentsMargins(14, 12, 14, 12)
        pw_layout.setSpacing(10)

        pw_heading = QLabel("SENHAS DE PROTEÇÃO")
        pw_heading.setObjectName("SectionHeading")
        pw_layout.addWidget(pw_heading)

        self._user_pw = QLineEdit()
        self._user_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self._user_pw.setPlaceholderText("Senha para abrir o PDF (exigida ao abrir)")
        pw_layout.addWidget(self._make_labeled_field("Senha de abertura:", self._user_pw))

        self._confirm_pw = QLineEdit()
        self._confirm_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self._confirm_pw.setPlaceholderText("Repita a senha de abertura")
        pw_layout.addWidget(self._make_labeled_field("Confirmar senha:", self._confirm_pw))

        self._owner_pw = QLineEdit()
        self._owner_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self._owner_pw.setPlaceholderText("Opcional · usada para alterar restrições")
        pw_layout.addWidget(self._make_labeled_field("Proprietário:", self._owner_pw))

        self._show_pw_cb = QCheckBox("Mostrar senhas digitadas")
        self._show_pw_cb.toggled.connect(self._toggle_password_visibility)
        pw_layout.addWidget(self._show_pw_cb)

        self.body_layout.addWidget(pw_card)

        # --- Cartão de Permissões ---
        perm_card = QFrame()
        perm_card.setObjectName("OptionCard")
        perm_layout = QVBoxLayout(perm_card)
        perm_layout.setContentsMargins(14, 12, 14, 12)
        perm_layout.setSpacing(8)

        perm_heading = QLabel("PERMISSÕES DO DOCUMENTO")
        perm_heading.setObjectName("SectionHeading")
        perm_layout.addWidget(perm_heading)

        self._allow_print = QCheckBox("Permitir impressão")
        self._allow_print.setChecked(True)
        perm_layout.addWidget(self._allow_print)

        self._allow_copy = QCheckBox("Permitir copiar texto e imagens")
        self._allow_copy.setChecked(True)
        perm_layout.addWidget(self._allow_copy)

        self._allow_annotate = QCheckBox("Permitir anotações e preenchimento de formulários")
        self._allow_annotate.setChecked(True)
        perm_layout.addWidget(self._allow_annotate)

        self._allow_modify = QCheckBox("Permitir modificar estrutura do documento")
        self._allow_modify.setChecked(False)
        perm_layout.addWidget(self._allow_modify)

        self.body_layout.addWidget(perm_card)

        # --- Banner de Validação ---
        self._status_banner = QFrame()
        self._status_banner.setObjectName("PreviewBanner")
        self._status_banner.setProperty("tone", "info")
        st_row = QHBoxLayout(self._status_banner)
        st_row.setContentsMargins(12, 9, 12, 9)
        st_row.setSpacing(10)

        self._status_icon = QLabel()
        self._status_icon.setFixedSize(18, 18)
        st_row.addWidget(self._status_icon, alignment=Qt.AlignmentFlag.AlignTop)

        self._status_lbl = QLabel()
        self._status_lbl.setWordWrap(True)
        self._status_lbl.setStyleSheet("font-size: 12px;")
        st_row.addWidget(self._status_lbl, stretch=1)
        self.body_layout.addWidget(self._status_banner)

        # --- Rodapé ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self._confirm_btn = QPushButton("Proteger e Salvar...")
        self._confirm_btn.setObjectName("PrimaryButton")
        self._confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._confirm_btn.setIcon(svg_icon("lock", "#FFFFFF", size=15))
        self._confirm_btn.setDefault(True)
        self._confirm_btn.clicked.connect(self._on_confirm)
        btn_row.addWidget(self._confirm_btn)
        self.body_layout.addLayout(btn_row)

        self._user_pw.textChanged.connect(self._validate)
        self._confirm_pw.textChanged.connect(self._validate)
        self._owner_pw.textChanged.connect(self._validate)
        self._validate()
        self._user_pw.setFocus()

    @staticmethod
    def _make_labeled_field(label_text: str, widget: QWidget) -> QWidget:
        row_widget = QWidget()
        row = QHBoxLayout(row_widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        lbl = QLabel(label_text)
        lbl.setFixedWidth(122)
        row.addWidget(lbl)
        row.addWidget(widget, stretch=1)
        return row_widget

    def _toggle_password_visibility(self, visible: bool) -> None:
        mode = QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        self._user_pw.setEchoMode(mode)
        self._confirm_pw.setEchoMode(mode)
        self._owner_pw.setEchoMode(mode)

    def _set_banner(self, text: str, is_error: bool) -> None:
        self._status_banner.setProperty("tone", "error" if is_error else "info")
        self._status_banner.style().unpolish(self._status_banner)
        self._status_banner.style().polish(self._status_banner)
        icon_name = "alert_circle" if is_error else "lock"
        color = self._palette.danger if is_error else self._palette.accent
        self._status_icon.setPixmap(render_svg_pixmap(icon_name, color, size=16))
        self._status_lbl.setText(text)
        self._confirm_btn.setEnabled(not is_error)

    def _validate(self) -> None:
        user = self._user_pw.text()
        confirm = self._confirm_pw.text()
        owner = self._owner_pw.text()

        if not user and not owner:
            self._set_banner(
                "Informe uma senha de abertura ou uma senha de proprietário para continuar.",
                is_error=True,
            )
            return

        if user and user != confirm:
            self._set_banner("A confirmação da senha de abertura não confere.", is_error=True)
            return

        if user:
            self._set_banner(
                "O PDF será protegido com criptografia AES-256 exigindo senha ao abrir.",
                is_error=False,
            )
        else:
            self._set_banner(
                "O PDF poderá ser aberto normalmente, mas com restrições protegidas por AES-256.",
                is_error=False,
            )

    @property
    def security_options(self) -> SecurityOptions:
        return SecurityOptions(
            user_password=self._user_pw.text(),
            owner_password=self._owner_pw.text(),
            allow_print=self._allow_print.isChecked(),
            allow_copy=self._allow_copy.isChecked(),
            allow_modify=self._allow_modify.isChecked(),
            allow_annotate=self._allow_annotate.isChecked(),
        )

    def _on_confirm(self) -> None:
        if self._confirm_btn.isEnabled():
            self.accept()
