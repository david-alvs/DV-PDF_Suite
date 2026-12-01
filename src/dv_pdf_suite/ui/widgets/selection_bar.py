"""Barra contextual exibida acima da grade quando há páginas selecionadas."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from dv_pdf_suite.ui.icons.svg_icons import svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class SelectionActionBar(QFrame):
    """Ações rápidas e intuitivas sobre as páginas selecionadas."""

    rotate_cw_requested = Signal()
    rotate_ccw_requested = Signal()
    duplicate_requested = Signal()
    extract_requested = Signal()
    export_images_requested = Signal()
    delete_requested = Signal()
    clear_selection_requested = Signal()

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.setObjectName("SelectionBar")
        self.hide()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        self._badge = QLabel("0 selecionadas")
        self._badge.setObjectName("SelectionBadge")
        layout.addWidget(self._badge)

        self._hint = QLabel("Ações rápidas:")
        self._hint.setObjectName("MutedLabel")
        layout.addWidget(self._hint)
        self._compact = False

        layout.addStretch()

        self._rot_ccw_btn = self._make_btn(
            "Girar -90°", "Girar selecionadas 90° anti-horário (Ctrl+Shift+← ou Ctrl+Shift+R)"
        )
        self._rot_ccw_btn.clicked.connect(self.rotate_ccw_requested.emit)
        layout.addWidget(self._rot_ccw_btn)

        self._rot_cw_btn = self._make_btn(
            "Girar 90°", "Girar selecionadas 90° horário (Ctrl+Shift+→ ou Ctrl+R)"
        )
        self._rot_cw_btn.clicked.connect(self.rotate_cw_requested.emit)
        layout.addWidget(self._rot_cw_btn)

        self._dup_btn = self._make_btn("Duplicar", "Duplicar páginas selecionadas (Ctrl+D)")
        self._dup_btn.clicked.connect(self.duplicate_requested.emit)
        layout.addWidget(self._dup_btn)

        self._extract_btn = self._make_btn("Extrair PDF", "Salvar apenas as páginas selecionadas")
        self._extract_btn.clicked.connect(self.extract_requested.emit)
        layout.addWidget(self._extract_btn)

        self._images_btn = self._make_btn(
            "Para Imagens", "Exportar páginas selecionadas como PNG ou JPEG"
        )
        self._images_btn.clicked.connect(self.export_images_requested.emit)
        layout.addWidget(self._images_btn)

        self._del_btn = QPushButton("Excluir")
        self._del_btn.setObjectName("DangerButton")
        self._del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._del_btn.setToolTip("Excluir páginas selecionadas (Delete)")
        self._del_btn.clicked.connect(self.delete_requested.emit)
        layout.addWidget(self._del_btn)

        self._clear_btn = QPushButton("Limpar")
        self._clear_btn.setObjectName("GhostButton")
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.setToolTip("Desmarcar seleção (Esc)")
        self._clear_btn.clicked.connect(self.clear_selection_requested.emit)
        layout.addWidget(self._clear_btn)

        self.apply_theme(palette)

    @staticmethod
    def _make_btn(label: str, tooltip: str) -> QPushButton:
        btn = QPushButton(label)
        btn.setObjectName("GhostButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(tooltip)
        return btn

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._rot_ccw_btn.setIcon(svg_icon("rotate_ccw", palette.text, size=15))
        self._rot_cw_btn.setIcon(svg_icon("rotate_cw", palette.text, size=15))
        self._dup_btn.setIcon(svg_icon("copy", palette.text, size=15))
        self._extract_btn.setIcon(svg_icon("extract", palette.text, size=15))
        self._images_btn.setIcon(svg_icon("image", palette.text, size=15))
        self._del_btn.setIcon(svg_icon("trash", palette.danger, size=15))

    def set_selection_count(self, count: int) -> None:
        if count <= 0:
            self.hide()
            return
        self._badge.setText("1 selecionada" if count == 1 else f"{count} selecionadas")
        self.show()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        compact = self.width() < 740
        if compact == self._compact:
            return
        self._compact = compact
        self._hint.setVisible(not compact)
        if compact:
            self._rot_ccw_btn.setText("")
            self._rot_cw_btn.setText("")
            self._dup_btn.setText("")
            self._extract_btn.setText("Extrair")
            self._images_btn.setText("")
            self._del_btn.setText("")
        else:
            self._rot_ccw_btn.setText("Girar -90°")
            self._rot_cw_btn.setText("Girar 90°")
            self._dup_btn.setText("Duplicar")
            self._extract_btn.setText("Extrair PDF")
            self._images_btn.setText("Para Imagens")
            self._del_btn.setText("Excluir")
