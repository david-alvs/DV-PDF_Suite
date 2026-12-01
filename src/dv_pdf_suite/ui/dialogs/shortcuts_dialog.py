"""Diálogo moderno de atalhos de teclado do DV-PDF Suite (F1)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette

SHORTCUT_GROUPS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    (
        "Arquivos & Exportação",
        (
            ("Ctrl+O", "Adicionar PDFs ou imagens"),
            ("Ctrl+S", "Salvar / mesclar PDF do workspace"),
            ("Ctrl+Shift+S", "Dividir PDF em múltiplos arquivos"),
            ("Ctrl+E", "Exportar páginas como imagens (PNG/JPEG)"),
        ),
    ),
    (
        "Edição & Seleção de Páginas",
        (
            ("Ctrl+Z / Ctrl+Y", "Desfazer / Refazer última ação"),
            ("Ctrl+A / Ctrl+I", "Selecionar tudo / Inverter seleção"),
            ("Ctrl+Shift+← / →", "Girar selecionadas 90° anti-horário / horário"),
            ("Ctrl+Shift+↑ / ↓", "Girar selecionadas em 180°"),
            ("Ctrl+R / Ctrl+Shift+R", "Girar selecionadas 90° horário / anti-horário"),
            ("Ctrl+D", "Duplicar páginas selecionadas"),
            ("Delete", "Excluir páginas selecionadas"),
            ("Esc", "Limpar seleção atual"),
        ),
    ),
    (
        "Visualização & Interface",
        (
            ("Espaço / Enter", "Abrir visualizador rápido da página"),
            ("Ctrl + Scroll / Ctrl++ / Ctrl+-", "Aumentar ou diminuir miniaturas"),
            ("Ctrl+0", "Restaurar zoom padrão das miniaturas"),
            ("Ctrl+B", "Mostrar ou ocultar painel lateral de arquivos"),
            ("F1", "Abrir este guia de atalhos"),
        ),
    ),
)


class ShortcutsDialog(FramelessDialogBase):
    """Exibe todos os atalhos globais do DV-PDF Suite em cartões limpos."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(title="Atalhos de Teclado", palette=palette, parent=parent)
        self.setFixedWidth(520)

        intro = QLabel(
            "Use os atalhos abaixo para organizar, rotacionar, visualizar e exportar "
            "documentos com agilidade."
        )
        intro.setObjectName("MutedLabel")
        intro.setWordWrap(True)
        self.body_layout.addWidget(intro)

        for group_title, items in SHORTCUT_GROUPS:
            card = QFrame()
            card.setObjectName("OptionCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)
            card_layout.setSpacing(6)

            heading = QLabel(group_title)
            heading.setStyleSheet(f"font-weight: 700; font-size: 12px; color: {palette.accent};")
            card_layout.addWidget(heading)

            for keys, desc in items:
                row = QHBoxLayout()
                row.setSpacing(10)

                desc_lbl = QLabel(desc)
                desc_lbl.setWordWrap(True)
                row.addWidget(desc_lbl, stretch=1)

                kbd = QLabel(keys)
                kbd.setAlignment(Qt.AlignmentFlag.AlignCenter)
                kbd.setStyleSheet(
                    f"background-color: {palette.surface_alt};"
                    f"color: {palette.text};"
                    f"border: 1px solid {palette.border_strong};"
                    "border-radius: 6px;"
                    "padding: 2px 8px;"
                    "font-family: 'Cascadia Mono', 'Consolas', monospace;"
                    "font-size: 11px;"
                    "font-weight: 600;"
                )
                row.addWidget(kbd, alignment=Qt.AlignmentFlag.AlignRight)
                card_layout.addLayout(row)

            self.body_layout.addWidget(card)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        close_btn = QPushButton("Fechar")
        close_btn.setObjectName("PrimaryButton")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        self.body_layout.addLayout(btn_row)
