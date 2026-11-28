"""Diálogo Sobre moderno e frameless do DV-PDF Suite."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from dv_pdf_suite import APP_AUTHOR, APP_GITHUB, APP_NAME, __version__
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import make_app_logo_pixmap
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class AboutDialog(FramelessDialogBase):
    """Exibe informações do projeto, versão, autor e compromisso offline."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(title=f"Sobre — {APP_NAME}", palette=palette, parent=parent)
        self.setFixedWidth(440)

        top = QHBoxLayout()
        top.setSpacing(14)

        logo = QLabel()
        logo.setPixmap(make_app_logo_pixmap(palette.accent, size=48))
        top.addWidget(logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        name = QLabel(
            f"<span style='font-weight:800; color:{palette.text};'>DV-PDF</span> "
            f"<span style='font-weight:400; color:{palette.text_muted};'>Suite</span>"
        )
        name.setTextFormat(Qt.TextFormat.RichText)
        name.setStyleSheet("font-size: 17px;")
        ver = QLabel(f"Versão {__version__} · 100% Offline")
        ver.setObjectName("MutedLabel")
        title_col.addWidget(name)
        title_col.addWidget(ver)
        top.addLayout(title_col, stretch=1)
        self.body_layout.addLayout(top)

        desc = QLabel(
            "Suíte desktop moderna, leve e ágil para organizar, visualizar, "
            "mesclar, extrair e transformar documentos PDF com total privacidade."
        )
        desc.setWordWrap(True)
        self.body_layout.addWidget(desc)

        author = QLabel(
            f"<b>Desenvolvedor:</b> {APP_AUTHOR}<br>"
            f"<b>Licença:</b> GNU AGPL v3.0 (Open-Source)<br>"
            f"<b>GitHub:</b> "
            f"<a href='{APP_GITHUB}' style='color:{palette.accent};'>{APP_GITHUB}</a>"
        )
        author.setOpenExternalLinks(True)
        self.body_layout.addWidget(author)

        credits = QLabel("Construído com PySide6 (Qt 6 · LGPL-3.0), PyMuPDF (AGPL-3.0) e Pillow.")
        credits.setObjectName("MutedLabel")
        credits.setWordWrap(True)
        self.body_layout.addWidget(credits)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        close_btn = QPushButton("Fechar")
        close_btn.setObjectName("PrimaryButton")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        self.body_layout.addLayout(btn_row)
