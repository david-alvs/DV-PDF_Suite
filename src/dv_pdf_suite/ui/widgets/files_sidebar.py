"""Painel lateral recolhível listando os documentos carregados na sessão."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.models.document import SourceDocument
from dv_pdf_suite.ui.icons.svg_icons import svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class FilesSidebar(QFrame):
    """Lista os arquivos ativos no workspace com contagem de páginas e remoção rápida."""

    remove_document_requested = Signal(str)  # doc_id
    select_document_requested = Signal(str)  # doc_id
    select_all_requested = Signal()
    clear_all_requested = Signal()

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.setObjectName("SidebarPanel")
        self.setFixedWidth(256)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Cabeçalho
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        self._heading = QLabel("ARQUIVOS (0)")
        self._heading.setObjectName("SectionHeading")
        header.addWidget(self._heading)
        header.addStretch()

        self._select_all_btn = QPushButton("Selecionar tudo")
        self._select_all_btn.setObjectName("GhostButton")
        self._select_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._select_all_btn.clicked.connect(self.select_all_requested.emit)
        header.addWidget(self._select_all_btn)
        layout.addLayout(header)

        # Área rolável de cards de arquivo
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._list_container = QWidget()
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(8)
        self._list_layout.addStretch()

        scroll.setWidget(self._list_container)
        layout.addWidget(scroll, stretch=1)

        # Botão limpar tudo
        self._clear_btn = QPushButton("Limpar área de trabalho")
        self._clear_btn.setObjectName("DangerButton")
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.clicked.connect(self.clear_all_requested.emit)
        self._clear_btn.hide()
        layout.addWidget(self._clear_btn)

        # Dica rápida
        self._tip_box = QFrame()
        self._tip_box.setObjectName("FileCard")
        tip_layout = QVBoxLayout(self._tip_box)
        tip_layout.setContentsMargins(10, 10, 10, 10)
        tip_layout.setSpacing(4)
        tip_title = QLabel("Dica rápida")
        tip_title.setStyleSheet("font-weight: 600; font-size: 12px;")
        tip_text = QLabel(
            "Arraste miniaturas para reordenar, dê duplo clique (ou Espaço) para ampliar "
            "e use Ctrl+Z para desfazer."
        )
        tip_text.setObjectName("MutedLabel")
        tip_text.setWordWrap(True)
        tip_layout.addWidget(tip_title)
        tip_layout.addWidget(tip_text)
        layout.addWidget(self._tip_box)

        self._last_items: list[tuple[SourceDocument, int]] = []
        self.apply_theme(palette)

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._clear_btn.setIcon(svg_icon("trash", palette.danger, size=14))
        self.update_documents(self._last_items)

    def update_documents(self, items: list[tuple[SourceDocument, int]]) -> None:
        """Reconstrói a lista de arquivos carregados com a contagem atual de páginas."""
        self._last_items = list(items)
        self._heading.setText(f"ARQUIVOS ({len(items)})")
        self._clear_btn.setVisible(bool(items))
        self._select_all_btn.setEnabled(bool(items))

        # Remove cards anteriores mantendo apenas o stretch final
        while self._list_layout.count() > 1:
            child = self._list_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.deleteLater()

        for doc, active_pages in items:
            card = self._build_file_card(doc, active_pages)
            self._list_layout.insertWidget(self._list_layout.count() - 1, card)

    def _build_file_card(self, doc: SourceDocument, active_pages: int) -> QFrame:
        card = QFrame()
        card.setObjectName("FileCard")
        card.setCursor(Qt.CursorShape.PointingHandCursor)

        row = QHBoxLayout(card)
        row.setContentsMargins(10, 8, 8, 8)
        row.setSpacing(10)

        # Barra colorida identificadora do documento
        color_bar = QFrame()
        color_bar.setFixedSize(4, 30)
        color_bar.setStyleSheet(f"background-color: {doc.color_hex}; border-radius: 2px;")
        row.addWidget(color_bar)

        # Nome e metadados
        info = QVBoxLayout()
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(2)

        name_btn = QPushButton(doc.name)
        name_btn.setFlat(True)
        name_btn.setToolTip(f"{doc.path}\nClique para selecionar as páginas deste arquivo")
        name_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        name_btn.setStyleSheet(
            "QPushButton { text-align: left; border: none; padding: 0; font-weight: 600; "
            "font-size: 12px; background: transparent; }"
        )
        name_btn.clicked.connect(
            lambda _=False, did=doc.id: self.select_document_requested.emit(did)
        )
        info.addWidget(name_btn)

        pages_word = "página" if active_pages == 1 else "páginas"
        meta = QLabel(f"{active_pages} {pages_word} · {doc.formatted_size}")
        meta.setObjectName("MutedLabel")
        info.addWidget(meta)

        row.addLayout(info, stretch=1)

        # Botão remover todas as páginas deste documento
        remove_btn = QPushButton()
        remove_btn.setObjectName("IconButton")
        remove_btn.setFixedSize(26, 26)
        remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        remove_btn.setToolTip(f"Remover todas as páginas de {doc.name}")
        remove_btn.setIcon(svg_icon("x", self._palette.text_muted, size=14))
        remove_btn.clicked.connect(
            lambda _=False, did=doc.id: self.remove_document_requested.emit(did)
        )
        row.addWidget(remove_btn)

        return card
