"""Diálogo moderno 'Novidades da Versão' exibido ao abrir uma nova versão do app."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite import APP_NAME, __version__
from dv_pdf_suite.changelog import ReleaseNotesEntry, get_release_notes
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import make_app_logo_pixmap
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class WhatsNewDialog(FramelessDialogBase):
    """Apresenta de forma limpa e convidativa o que mudou na versão atual."""

    def __init__(
        self,
        palette: ThemePalette,
        *,
        version: str = __version__,
        is_first_install: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        entry: ReleaseNotesEntry = get_release_notes(version)
        heading_title = (
            f"Bem-vindo ao {APP_NAME} v{entry.version}"
            if is_first_install
            else f"Novidades da versão v{entry.version}"
        )
        super().__init__(title=heading_title, palette=palette, parent=parent)
        self.setFixedWidth(560)

        # Cabeçalho visual com emblema + subtítulo
        hero = QHBoxLayout()
        hero.setSpacing(14)

        logo = QLabel()
        logo.setPixmap(make_app_logo_pixmap(palette.accent, size=46))
        hero.addWidget(logo, alignment=Qt.AlignmentFlag.AlignTop)

        hero_col = QVBoxLayout()
        hero_col.setSpacing(4)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(8)
        ver_pill = QLabel(f"Versão v{entry.version}")
        ver_pill.setObjectName("VersionBadge")
        badge_row.addWidget(ver_pill)

        date_lbl = QLabel(entry.date)
        date_lbl.setObjectName("MutedLabel")
        badge_row.addWidget(date_lbl)
        badge_row.addStretch()
        hero_col.addLayout(badge_row)

        headline = QLabel(entry.headline)
        headline.setWordWrap(True)
        headline.setStyleSheet("font-weight: 700; font-size: 14px;")
        hero_col.addWidget(headline)

        hero.addLayout(hero_col, stretch=1)
        self.body_layout.addLayout(hero)

        # Lista rolável de novidades em cartões limpos
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMaximumHeight(370)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        items_layout = QVBoxLayout(container)
        items_layout.setContentsMargins(0, 2, 4, 2)
        items_layout.setSpacing(8)

        for item in entry.highlights:
            card = QFrame()
            card.setObjectName("OptionCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 10, 14, 10)
            card_layout.setSpacing(4)

            title_row = QHBoxLayout()
            title_row.setSpacing(8)

            tag_lbl = QLabel(item.tag.upper())
            is_new = item.tag.lower() == "novo"
            tag_bg = palette.accent_soft if is_new else palette.surface_alt
            tag_fg = palette.accent if is_new else palette.text_muted
            tag_lbl.setStyleSheet(
                f"background-color: {tag_bg}; color: {tag_fg}; "
                "font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 5px;"
            )
            title_row.addWidget(tag_lbl)

            title_lbl = QLabel(item.title)
            title_lbl.setStyleSheet("font-weight: 700; font-size: 13px;")
            title_lbl.setWordWrap(True)
            title_row.addWidget(title_lbl, stretch=1)
            card_layout.addLayout(title_row)

            desc_lbl = QLabel(item.description)
            desc_lbl.setObjectName("MutedLabel")
            desc_lbl.setWordWrap(True)
            card_layout.addWidget(desc_lbl)

            items_layout.addWidget(card)

        items_layout.addStretch()
        scroll.setWidget(container)
        self.body_layout.addWidget(scroll)

        # Rodapé
        btn_row = QHBoxLayout()
        tip = QLabel("Você pode rever estas novidades a qualquer momento em Sobre.")
        tip.setObjectName("MutedLabel")
        btn_row.addWidget(tip, stretch=1)

        ok_btn = QPushButton("Começar a usar" if is_first_install else "Entendi")
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        self.body_layout.addLayout(btn_row)
