"""Tela inicial convidativa (Empty State) com área clara de Drag & Drop."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class EmptyStateWidget(QWidget):
    """Exibido quando não há páginas no workspace, guiando o usuário de forma simples."""

    open_files_requested = Signal()

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.setContentsMargins(32, 32, 32, 32)

        self._card = QFrame()
        self._card.setObjectName("EmptyDropCard")
        self._card.setMaximumWidth(520)
        self._card.setMinimumWidth(360)
        self._card.setProperty("dragActive", False)

        card_layout = QVBoxLayout(self._card)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.setContentsMargins(40, 44, 40, 44)
        card_layout.setSpacing(14)

        self._icon_box = QLabel()
        self._icon_box.setFixedSize(64, 64)
        self._icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(self._icon_box, alignment=Qt.AlignmentFlag.AlignCenter)

        title = QLabel("Arraste seus PDFs ou imagens aqui")
        title.setObjectName("EmptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setWordWrap(True)
        card_layout.addWidget(title)

        subtitle = QLabel(
            "Organize páginas visualmente, junte arquivos, gire, duplique, extraia ou "
            "exclua páginas — tudo 100% offline e instantâneo."
        )
        subtitle.setObjectName("EmptySubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)
        card_layout.addWidget(subtitle)

        card_layout.addSpacing(6)

        self._open_btn = QPushButton("Escolher Arquivos...")
        self._open_btn.setObjectName("PrimaryButton")
        self._open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._open_btn.setMinimumHeight(40)
        self._open_btn.setMinimumWidth(190)
        self._open_btn.clicked.connect(self.open_files_requested.emit)
        card_layout.addWidget(self._open_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        card_layout.addSpacing(4)

        pills_row = QHBoxLayout()
        pills_row.setSpacing(8)
        pills_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for text in ("PDF", "PNG / JPG / WEBP", "Atalho: Ctrl+O"):
            pill = QLabel(text)
            pill.setObjectName("FormatPill")
            pills_row.addWidget(pill)
        card_layout.addLayout(pills_row)

        root.addWidget(self._card)
        self.apply_theme(palette)

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._icon_box.setStyleSheet(
            f"background-color: {palette.accent_soft}; border-radius: 16px;"
        )
        self._icon_box.setPixmap(
            render_svg_pixmap("upload", palette.accent, size=30, stroke_width=2.0)
        )
        self._open_btn.setIcon(svg_icon("plus", "#FFFFFF", size=16, stroke_width=2.4))

    def set_drag_active(self, active: bool) -> None:
        self._card.setProperty("dragActive", active)
        self._card.style().unpolish(self._card)
        self._card.style().polish(self._card)
