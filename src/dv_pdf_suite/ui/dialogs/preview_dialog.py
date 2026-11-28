"""Diálogo frameless de visualização rápida (Preview) em alta nitidez (Espaço / Duplo clique)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.core.pdf_engine import PdfEngine
from dv_pdf_suite.models.workspace import DocumentWorkspace
from dv_pdf_suite.ui.icons.svg_icons import svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette
from dv_pdf_suite.workers.thumbnail_worker import rendered_image_to_pixmap


class PreviewDialog(QDialog):
    """Visualizador rápido frameless em alta resolução com zoom, navegação e rotação."""

    rotate_page_requested = Signal(int, int)

    def __init__(
        self,
        workspace: DocumentWorkspace,
        initial_index: int,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._workspace = workspace
        self._index = max(0, min(initial_index, workspace.page_count - 1))
        self._palette = palette
        self._zoom: float = 1.0
        self._base_pixmap: QPixmap | None = None
        self._drag_pos: QPoint | None = None

        self.setWindowTitle("Visualização Rápida — DV-PDF Suite")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowSystemMenuHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(840, 900)
        self.setMinimumSize(580, 520)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)

        self._card = QFrame()
        self._card.setObjectName("ModernDialogCard")
        shadow = QGraphicsDropShadowEffect(self._card)
        shadow.setBlurRadius(34)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 145 if palette.is_dark else 55))
        self._card.setGraphicsEffect(shadow)
        outer.addWidget(self._card)

        root = QVBoxLayout(self._card)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Barra superior própria do preview
        self._top = QFrame()
        self._top.setObjectName("TopBar")
        self._top.setStyleSheet(
            f"QFrame#TopBar {{ border-top-left-radius: 15px; border-top-right-radius: 15px; "
            f"background-color: {palette.surface}; border-bottom: 1px solid {palette.border}; }}"
        )
        top_layout = QHBoxLayout(self._top)
        top_layout.setContentsMargins(18, 10, 12, 10)
        top_layout.setSpacing(8)

        self._title_lbl = QLabel()
        self._title_lbl.setStyleSheet("font-weight: 700; font-size: 14px;")
        self._sub_lbl = QLabel()
        self._sub_lbl.setObjectName("MutedLabel")

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title_col.addWidget(self._title_lbl)
        title_col.addWidget(self._sub_lbl)
        top_layout.addLayout(title_col, stretch=1)

        self._prev_btn = self._icon_btn("chevron_left", "Página anterior (←)")
        self._prev_btn.clicked.connect(lambda: self._go(-1))
        top_layout.addWidget(self._prev_btn)

        self._next_btn = self._icon_btn("chevron_right", "Próxima página (→)")
        self._next_btn.clicked.connect(lambda: self._go(1))
        top_layout.addWidget(self._next_btn)

        self._zoom_out_btn = self._icon_btn("zoom_out", "Diminuir zoom (-)")
        self._zoom_out_btn.clicked.connect(lambda: self._adjust_zoom(-0.2))
        top_layout.addWidget(self._zoom_out_btn)

        self._zoom_lbl = QLabel("100%")
        self._zoom_lbl.setMinimumWidth(44)
        self._zoom_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_layout.addWidget(self._zoom_lbl)

        self._zoom_in_btn = self._icon_btn("zoom_in", "Aumentar zoom (+)")
        self._zoom_in_btn.clicked.connect(lambda: self._adjust_zoom(0.2))
        top_layout.addWidget(self._zoom_in_btn)

        self._rot_btn = QPushButton("Girar 90°")
        self._rot_btn.setObjectName("GhostButton")
        self._rot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._rot_btn.setIcon(svg_icon("rotate_cw", palette.text, size=15))
        self._rot_btn.clicked.connect(self._rotate_current)
        top_layout.addWidget(self._rot_btn)

        close_btn = QPushButton()
        close_btn.setObjectName("WindowCloseBtn")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Fechar visualização (Esc)")
        close_btn.setIcon(svg_icon("x", palette.text_muted, size=15))
        close_btn.clicked.connect(self.accept)
        top_layout.addWidget(close_btn)

        root.addWidget(self._top)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._image_lbl = QLabel()
        self._image_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_lbl.setContentsMargins(24, 24, 24, 24)
        self._scroll.setWidget(self._image_lbl)
        root.addWidget(self._scroll, stretch=1)

        self._render_current()

    def _icon_btn(self, icon_name: str, tooltip: str) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("IconButton")
        btn.setFixedSize(32, 32)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(tooltip)
        btn.setIcon(svg_icon(icon_name, self._palette.text, size=16))
        return btn

    def _go(self, delta: int) -> None:
        new_idx = self._index + delta
        if 0 <= new_idx < self._workspace.page_count:
            self._index = new_idx
            self._render_current()

    def _adjust_zoom(self, delta: float) -> None:
        self._zoom = max(0.4, min(2.5, round(self._zoom + delta, 2)))
        self._apply_zoom_pixmap()

    def _rotate_current(self) -> None:
        self.rotate_page_requested.emit(self._index, 90)
        self._render_current()

    def _render_current(self) -> None:
        pages = self._workspace.pages
        if not pages:
            self.accept()
            return
        self._index = max(0, min(self._index, len(pages) - 1))
        page = pages[self._index]
        src_doc = self._workspace.get_document(page.source_id)

        self._title_lbl.setText(f"Página {self._index + 1} de {len(pages)}")
        rot_str = f" · Rotação {page.rotation}°" if page.rotation else ""
        self._sub_lbl.setText(f"{page.display_origin}{rot_str}")
        self._prev_btn.setEnabled(self._index > 0)
        self._next_btn.setEnabled(self._index < len(pages) - 1)

        try:
            rendered = PdfEngine.render_page(page, src_doc, max_side_px=1300)
            self._base_pixmap = rendered_image_to_pixmap(rendered)
            self._apply_zoom_pixmap()
        except Exception as exc:
            self._base_pixmap = None
            self._image_lbl.setText(f"Não foi possível renderizar esta página:\n{exc}")

    def _apply_zoom_pixmap(self) -> None:
        self._zoom_lbl.setText(f"{int(self._zoom * 100)}%")
        if self._base_pixmap is None:
            return
        viewport_w = max(480, self._scroll.viewport().width() - 64)
        base_scale = min(1.0, viewport_w / max(1, self._base_pixmap.width()))
        final_w = max(120, int(self._base_pixmap.width() * base_scale * self._zoom))
        scaled = self._base_pixmap.scaledToWidth(
            final_w, Qt.TransformationMode.SmoothTransformation
        )
        self._image_lbl.setPixmap(scaled)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._top.geometry().contains(
            self._card.mapFromParent(event.position().toPoint())
        ):
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_PageUp):
            self._go(-1)
            return
        if event.key() in (Qt.Key.Key_Right, Qt.Key.Key_PageDown):
            self._go(1)
            return
        if event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self._adjust_zoom(0.2)
            return
        if event.key() == Qt.Key.Key_Minus:
            self._adjust_zoom(-0.2)
            return
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Space):
            self.accept()
            return
        super().keyPressEvent(event)
