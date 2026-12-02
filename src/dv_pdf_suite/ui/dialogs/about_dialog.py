"""Diálogo Sobre moderno e frameless do DV-PDF Suite."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite import APP_AUTHOR, APP_GITHUB, APP_NAME, APP_REPO_URL, __version__
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.dialogs.shortcuts_dialog import ShortcutsDialog
from dv_pdf_suite.ui.dialogs.whats_new_dialog import WhatsNewDialog
from dv_pdf_suite.ui.icons.svg_icons import make_app_logo_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette
from dv_pdf_suite.utils.settings import AppSettings


class AboutDialog(FramelessDialogBase):
    """Exibe informações do projeto, versão, novidades, atualizações, autor e atalhos."""

    def __init__(
        self,
        palette: ThemePalette,
        parent: QWidget | None = None,
        *,
        settings: AppSettings | None = None,
        on_check_updates: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(title=f"Sobre — {APP_NAME}", palette=palette, parent=parent)
        self._palette = palette
        self._settings = settings
        self._on_check_updates = on_check_updates
        self.setFixedWidth(490)

        top = QHBoxLayout()
        top.setSpacing(14)

        logo = QLabel()
        logo.setPixmap(make_app_logo_pixmap(palette.accent, size=52))
        top.addWidget(logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name = QLabel(
            f"<span style='font-weight:800; color:{palette.text};'>DV-PDF</span> "
            f"<span style='font-weight:400; color:{palette.text_muted};'>Suite</span>"
        )
        name.setTextFormat(Qt.TextFormat.RichText)
        name.setStyleSheet("font-size: 18px;")
        name_row.addWidget(name)

        badge = QLabel(f"v{__version__}")
        badge.setObjectName("VersionBadge")
        name_row.addWidget(badge, alignment=Qt.AlignmentFlag.AlignVCenter)
        name_row.addStretch()
        title_col.addLayout(name_row)

        ver = QLabel("Suíte Desktop Profissional · 100% Offline e Privada")
        ver.setObjectName("MutedLabel")
        title_col.addWidget(ver)
        top.addLayout(title_col, stretch=1)
        self.body_layout.addLayout(top)

        desc = QLabel(
            "Organize, visualize, mescle, divida, comprima, proteja com AES-256, "
            "aplique marca d'água, numere páginas e converta PDFs e imagens sem "
            "enviar nenhum arquivo para a nuvem."
        )
        desc.setWordWrap(True)
        self.body_layout.addWidget(desc)

        info_card = QFrame()
        info_card.setObjectName("OptionCard")
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(14, 12, 14, 12)
        info_layout.setSpacing(6)

        author = QLabel(
            f"<b>Desenvolvedor:</b> "
            f"<a href='{APP_GITHUB}' style='color:{palette.text}; text-decoration:none;'>"
            f"{APP_AUTHOR}</a><br>"
            f"<b>Licença:</b> GNU AGPL v3.0 (Open-Source)<br>"
            f"<b>Repositório:</b> "
            f"<a href='{APP_REPO_URL}' style='color:{palette.accent};'>{APP_REPO_URL}</a>"
        )
        author.setOpenExternalLinks(True)
        info_layout.addWidget(author)

        credits = QLabel("Motor: PySide6 (Qt 6 · LGPL-3.0) · PyMuPDF (AGPL-3.0) · Pillow")
        credits.setObjectName("MutedLabel")
        credits.setWordWrap(True)
        info_layout.addWidget(credits)
        self.body_layout.addWidget(info_card)

        if settings is not None:
            auto_chk = QCheckBox("Verificar atualizações automaticamente ao abrir (GitHub)")
            auto_chk.setChecked(settings.auto_check_updates)
            auto_chk.toggled.connect(self._on_auto_updates_toggled)
            self.body_layout.addWidget(auto_chk)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        shortcuts_btn = QPushButton("Atalhos (F1)")
        shortcuts_btn.setObjectName("GhostButton")
        shortcuts_btn.setIcon(svg_icon("keyboard", palette.text, size=14))
        shortcuts_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        shortcuts_btn.clicked.connect(self._open_shortcuts)
        btn_row.addWidget(shortcuts_btn)

        whats_new_btn = QPushButton("Novidades")
        whats_new_btn.setObjectName("GhostButton")
        whats_new_btn.setIcon(svg_icon("sparkles", palette.accent, size=14))
        whats_new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        whats_new_btn.clicked.connect(self._open_whats_new)
        btn_row.addWidget(whats_new_btn)

        if on_check_updates is not None:
            updates_btn = QPushButton("Atualizações")
            updates_btn.setObjectName("GhostButton")
            updates_btn.setIcon(svg_icon("refresh_cw", palette.text, size=14))
            updates_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            updates_btn.clicked.connect(self._trigger_update_check)
            btn_row.addWidget(updates_btn)

        btn_row.addStretch()
        close_btn = QPushButton("Fechar")
        close_btn.setObjectName("PrimaryButton")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        self.body_layout.addLayout(btn_row)

    def _on_auto_updates_toggled(self, checked: bool) -> None:
        if self._settings is not None:
            self._settings.auto_check_updates = checked

    def _open_shortcuts(self) -> None:
        ShortcutsDialog(self._palette, parent=self).exec()

    def _open_whats_new(self) -> None:
        WhatsNewDialog(self._palette, parent=self).exec()

    def _trigger_update_check(self) -> None:
        cb = self._on_check_updates
        self.accept()
        if cb is not None:
            cb()
