"""Painel lateral recolhível listando os documentos carregados na sessão (sem cortes)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics, QMouseEvent, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.models.document import SourceDocument
from dv_pdf_suite.ui.icons.svg_icons import svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class _ElidedFileLabel(QLabel):
    """Rótulo clicável que trunca nomes longos com '...' sem nunca estourar a largura do card."""

    clicked = Signal()

    def __init__(self, full_text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = full_text
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("font-weight: 600; font-size: 12px; background: transparent;")
        self._update_elided()

    def _update_elided(self) -> None:
        avail = max(40, self.width() - 2)
        fm = QFontMetrics(self.font())
        self.setText(fm.elidedText(self._full_text, Qt.TextElideMode.ElideMiddle, avail))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._update_elided()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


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
        self.setFixedWidth(276)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Cabeçalho
        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 2, 0)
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

        # Área rolável de cards de arquivo (viewport transparente sem caixa escura interna)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.viewport().setAutoFillBackground(False)
        self._scroll.viewport().setStyleSheet("background: transparent;")

        self._list_container = QWidget()
        self._list_container.setAutoFillBackground(False)
        self._list_container.setStyleSheet("background: transparent;")
        self._list_container.setMinimumWidth(0)
        self._list_layout = QVBoxLayout(self._list_container)
        # Respiro simétrico em todos os lados e folga extra à direita para a scrollbar
        self._list_layout.setContentsMargins(2, 4, 8, 4)
        self._list_layout.setSpacing(8)
        self._list_layout.addStretch()

        self._scroll.setWidget(self._list_container)
        layout.addWidget(self._scroll, stretch=1)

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

        while self._list_layout.count() > 1:
            child = self._list_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.deleteLater()

        for doc, active_pages in items:
            card = self._build_file_card(doc, active_pages)
            self._list_layout.insertWidget(self._list_layout.count() - 1, card)

    def _build_file_card(self, doc: SourceDocument, active_pages: int) -> QFrame:
        card = QFrame(self._list_container)
        card.setObjectName("FileCard")
        card.setMinimumWidth(0)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        row = QHBoxLayout(card)
        row.setContentsMargins(10, 8, 8, 8)
        row.setSpacing(8)

        # Barra colorida identificadora do documento
        color_bar = QFrame(card)
        color_bar.setFixedSize(4, 30)
        color_bar.setStyleSheet(f"background-color: {doc.color_hex}; border-radius: 2px;")
        row.addWidget(color_bar)

        # Nome truncado dinamicamente + metadados
        info_widget = QWidget(card)
        info_widget.setMinimumWidth(0)
        info_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        info = QVBoxLayout(info_widget)
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(2)

        name_lbl = _ElidedFileLabel(doc.name, parent=info_widget)
        name_lbl.setToolTip(f"{doc.path}\nClique para selecionar as páginas deste arquivo")
        name_lbl.clicked.connect(lambda did=doc.id: self.select_document_requested.emit(did))
        info.addWidget(name_lbl)

        pages_word = "página" if active_pages == 1 else "páginas"
        meta = QLabel(f"{active_pages} {pages_word} · {doc.formatted_size}", parent=info_widget)
        meta.setObjectName("MutedLabel")
        meta.setMinimumWidth(0)
        info.addWidget(meta)

        row.addWidget(info_widget, stretch=1)

        # Botão remover todas as páginas deste documento (sempre visível na direita)
        remove_btn = QPushButton(card)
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
