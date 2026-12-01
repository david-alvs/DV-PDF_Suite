"""Diálogo frameless de visualização contínua (Preview) em alta nitidez (Espaço / Duplo clique)."""

from __future__ import annotations

import contextlib
from collections import OrderedDict

from PySide6.QtCore import (
    QEvent,
    QObject,
    QPoint,
    QRect,
    QRectF,
    QRunnable,
    QSize,
    Qt,
    QThreadPool,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QResizeEvent,
    QWheelEvent,
)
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
from dv_pdf_suite.models.document import PageItem, SourceDocument
from dv_pdf_suite.models.workspace import DocumentWorkspace
from dv_pdf_suite.ui.icons.svg_icons import svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette
from dv_pdf_suite.workers.thumbnail_worker import rendered_image_to_pixmap

_PAGE_GAP_PX = 22
_CANVAS_PADDING_X = 28
_CANVAS_PADDING_Y = 24
_PAGE_LABEL_HEIGHT = 20
_MAX_CACHED_PAGES = 16
_DEFAULT_A4_RATIO = 1.4142


class _RenderSignals(QObject):
    """Sinais emitidos ao concluir renderização assíncrona de uma página do preview."""

    ready = Signal(tuple, object)  # (cache_key, RenderedImage)
    failed = Signal(tuple, str)  # (cache_key, error_message)


class _PreviewRenderTask(QRunnable):
    """Renderiza uma página em alta resolução em segundo plano para o preview contínuo."""

    def __init__(
        self,
        cache_key: tuple[object, ...],
        page: PageItem,
        source_doc: SourceDocument | None,
        max_side_px: int,
        signals: _RenderSignals,
    ) -> None:
        super().__init__()
        self._cache_key = cache_key
        self._page = page
        self._source_doc = source_doc
        self._max_side_px = max_side_px
        self._signals = signals

    def run(self) -> None:
        try:
            rendered = PdfEngine.render_page(
                self._page,
                self._source_doc,
                max_side_px=self._max_side_px,
            )
            self._signals.ready.emit(self._cache_key, rendered)
        except Exception as exc:
            self._signals.failed.emit(self._cache_key, str(exc))


class _ContinuousPagesCanvas(QWidget):
    """Canvas vertical virtualizado que desenha todas as páginas em rolagem contínua."""

    def __init__(
        self,
        owner: PreviewDialog,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._owner = owner
        self._palette = palette
        self._page_rects: list[QRect] = []
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)

    @property
    def page_rects(self) -> list[QRect]:
        return self._page_rects

    def set_layout_geometry(self, page_rects: list[QRect], total_size: QSize) -> None:
        self._page_rects = page_rects
        self.setMinimumSize(total_size)
        self.resize(total_size)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        p = self._palette
        dirty = event.rect()
        painter.fillRect(dirty, QColor(p.bg))

        pages = self._owner._workspace.pages
        total_pages = len(pages)
        if not pages or not self._page_rects:
            painter.end()
            return

        label_font = QFont(self.font())
        label_font.setPixelSize(11)
        label_font.setBold(True)

        muted_font = QFont(self.font())
        muted_font.setPixelSize(12)

        for idx, rect in enumerate(self._page_rects):
            if idx >= total_pages:
                break
            # Inclui espaço da legenda inferior e sombra ao testar visibilidade
            expanded = rect.adjusted(-8, -8, 8, _PAGE_LABEL_HEIGHT + 12)
            if not expanded.intersects(dirty):
                continue

            page = pages[idx]
            rf = QRectF(rect)

            # Sombra suave da folha de papel
            shadow_rect = rf.translated(0, 3)
            shadow_path = QPainterPath()
            shadow_path.addRoundedRect(shadow_rect, 4.0, 4.0)
            painter.fillPath(shadow_path, QColor(0, 0, 0, 70 if p.is_dark else 28))

            # Fundo branco do papel
            painter.fillRect(rf, QColor(p.paper))

            pixmap, error_msg = self._owner._lookup_or_schedule_page(idx, rect)
            if pixmap is not None and not pixmap.isNull():
                painter.drawPixmap(rf, pixmap, QRectF(pixmap.rect()))
            elif error_msg:
                painter.setPen(QColor(p.danger))
                painter.setFont(muted_font)
                painter.drawText(
                    rf.adjusted(20, 20, -20, -20),
                    Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                    f"Não foi possível renderizar esta página:\n{error_msg}",
                )
            else:
                painter.setPen(QColor(p.text_muted))
                painter.setFont(muted_font)
                painter.drawText(
                    rf,
                    Qt.AlignmentFlag.AlignCenter,
                    f"Carregando página {idx + 1}...",
                )

            # Borda fina do papel (destaque sutil se for a página ativa)
            is_current = idx == self._owner._index
            border_color = QColor(p.accent) if is_current else QColor(p.paper_border)
            border_w = 1.6 if is_current else 1.0
            painter.setPen(QPen(border_color, border_w))
            painter.drawRect(rf)

            # Legenda discreta abaixo da folha (Página X de Y · Rotação)
            rot_suffix = f" · {page.rotation}°" if page.rotation else ""
            caption = f"Página {idx + 1} de {total_pages}{rot_suffix}"
            cap_rect = QRectF(
                rf.left(),
                rf.bottom() + 4,
                rf.width(),
                _PAGE_LABEL_HEIGHT - 2,
            )
            painter.setFont(label_font)
            painter.setPen(QColor(p.accent if is_current else p.text_muted))
            painter.drawText(cap_rect, Qt.AlignmentFlag.AlignCenter, caption)

        painter.end()


class PreviewDialog(QDialog):
    """Visualizador rápido frameless com rolagem contínua, zoom fluido e rotação."""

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
        self._index = max(0, min(initial_index, max(0, workspace.page_count - 1)))
        self._palette = palette
        self._zoom: float = 1.0
        self._drag_pos: QPoint | None = None
        self._is_closing = False
        self._syncing_scroll = False

        # Cache LRU de pixmaps renderizados + proporções conhecidas por página
        self._pixmap_cache: OrderedDict[tuple[object, ...], QPixmap] = OrderedDict()
        self._error_cache: dict[tuple[object, ...], str] = {}
        self._page_ratios: dict[tuple[object, ...], float] = {}
        self._pending_keys: set[tuple[object, ...]] = set()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._render_signals = _RenderSignals(self)
        self._render_signals.ready.connect(self._on_page_rendered)
        self._render_signals.failed.connect(self._on_page_render_failed)

        self.setWindowTitle("Visualização Rápida — DV-PDF Suite")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowSystemMenuHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(860, 900)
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

        self._rot_ccw_btn = self._icon_btn("rotate_ccw", "Girar 90° anti-horário (Ctrl+Shift+←)")
        self._rot_ccw_btn.clicked.connect(lambda: self._rotate_current(-90))
        top_layout.addWidget(self._rot_ccw_btn)

        self._rot_btn = QPushButton("Girar 90°")
        self._rot_btn.setObjectName("GhostButton")
        self._rot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._rot_btn.setToolTip("Girar 90° horário (Ctrl+Shift+→)")
        self._rot_btn.setIcon(svg_icon("rotate_cw", palette.text, size=15))
        self._rot_btn.clicked.connect(lambda: self._rotate_current(90))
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
        self._scroll.setWidgetResizable(False)
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll.viewport().installEventFilter(self)
        self._scroll.verticalScrollBar().valueChanged.connect(self._on_scroll_changed)

        self._canvas = _ContinuousPagesCanvas(self, palette, parent=self._scroll)
        self._scroll.setWidget(self._canvas)
        root.addWidget(self._scroll, stretch=1)

        # Renderiza imediatamente a página inicial para abertura sem flash
        self._prerender_page_sync(self._index)
        self._rebuild_layout(anchor_page=self._index)
        self._update_header()
        QTimer.singleShot(0, self._jump_to_initial_page)

    @property
    def current_page_index(self) -> int:
        """Índice 0-based da página atualmente em foco na rolagem contínua."""
        return self._index

    def _icon_btn(self, icon_name: str, tooltip: str) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("IconButton")
        btn.setFixedSize(32, 32)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(tooltip)
        btn.setIcon(svg_icon(icon_name, self._palette.text, size=16))
        return btn

    def _render_bucket_px(self, page_width_px: int) -> int:
        dpr = max(1.0, min(2.5, float(self.devicePixelRatioF())))
        raw = int(max(page_width_px, page_width_px * 1.42) * dpr)
        # Quantiza em degraus de 256px para reutilizar cache ao ajustar levemente a janela
        quantized = max(768, ((raw + 255) // 256) * 256)
        return min(2304, quantized)

    def _page_cache_key(self, page: PageItem, max_side_px: int) -> tuple[object, ...]:
        return (*page.cache_key_base, max_side_px)

    def _default_ratio_for_page(self, page: PageItem) -> float:
        known = self._page_ratios.get(page.cache_key_base)
        if known is not None:
            return known
        if page.rotation in (90, 270):
            return 1.0 / _DEFAULT_A4_RATIO
        return _DEFAULT_A4_RATIO

    def _prerender_page_sync(self, index: int) -> None:
        pages = self._workspace.pages
        if not (0 <= index < len(pages)):
            return
        page = pages[index]
        src_doc = self._workspace.get_document(page.source_id)
        target_w = self._target_page_width()
        bucket = self._render_bucket_px(target_w)
        key = self._page_cache_key(page, bucket)
        if key in self._pixmap_cache:
            return
        try:
            rendered = PdfEngine.render_page(page, src_doc, max_side_px=bucket)
            pix = rendered_image_to_pixmap(rendered)
            self._store_pixmap(key, page.cache_key_base, pix)
        except Exception as exc:
            self._error_cache[key] = str(exc)

    def _store_pixmap(
        self,
        key: tuple[object, ...],
        ratio_key: tuple[object, ...],
        pix: QPixmap,
    ) -> None:
        if pix.width() > 0 and pix.height() > 0:
            self._page_ratios[ratio_key] = pix.height() / pix.width()
        self._pixmap_cache[key] = pix
        self._pixmap_cache.move_to_end(key)
        while len(self._pixmap_cache) > _MAX_CACHED_PAGES:
            self._pixmap_cache.popitem(last=False)

    def _lookup_or_schedule_page(
        self, index: int, rect: QRect
    ) -> tuple[QPixmap | None, str | None]:
        pages = self._workspace.pages
        if not (0 <= index < len(pages)):
            return None, None
        page = pages[index]
        bucket = self._render_bucket_px(max(rect.width(), rect.height()))
        key = self._page_cache_key(page, bucket)

        pix = self._pixmap_cache.get(key)
        if pix is not None:
            self._pixmap_cache.move_to_end(key)
            return pix, None

        err = self._error_cache.get(key)
        if err is not None:
            return None, err

        # Fallback: reutiliza temporariamente outra resolução já em cache da mesma página
        fallback_pix: QPixmap | None = None
        for cached_key, cached_pix in self._pixmap_cache.items():
            if cached_key[:4] == page.cache_key_base:
                fallback_pix = cached_pix
                break

        self._schedule_render(page, bucket, priority=10 if index == self._index else 0)
        return fallback_pix, None

    def _schedule_render(self, page: PageItem, max_side_px: int, priority: int = 0) -> None:
        if self._is_closing:
            return
        key = self._page_cache_key(page, max_side_px)
        if key in self._pixmap_cache or key in self._pending_keys or key in self._error_cache:
            return
        self._pending_keys.add(key)
        src_doc = self._workspace.get_document(page.source_id)
        task = _PreviewRenderTask(
            cache_key=key,
            page=page,
            source_doc=src_doc,
            max_side_px=max_side_px,
            signals=self._render_signals,
        )
        self._pool.start(task, priority=priority)

    def _prefetch_nearby_pages(self) -> None:
        pages = self._workspace.pages
        rects = self._canvas.page_rects
        if not pages or not rects:
            return
        start = max(0, self._index - 1)
        end = min(len(pages) - 1, self._index + 2)
        for idx in range(start, end + 1):
            if idx < len(rects):
                r = rects[idx]
                bucket = self._render_bucket_px(max(r.width(), r.height()))
                self._schedule_render(pages[idx], bucket, priority=5 if idx == self._index else 1)

    def _on_page_rendered(self, key: tuple[object, ...], rendered: object) -> None:
        self._pending_keys.discard(key)
        if self._is_closing:
            return
        pix = rendered_image_to_pixmap(rendered)  # type: ignore[arg-type]
        ratio_key = key[:4]
        old_ratio = self._page_ratios.get(ratio_key)
        self._store_pixmap(key, ratio_key, pix)
        new_ratio = self._page_ratios.get(ratio_key)
        if old_ratio is None or (new_ratio is not None and abs(old_ratio - new_ratio) > 0.015):
            self._rebuild_layout(preserve_scroll=True)
        else:
            self._canvas.update()

    def _on_page_render_failed(self, key: tuple[object, ...], error_msg: str) -> None:
        self._pending_keys.discard(key)
        if self._is_closing:
            return
        self._error_cache[key] = error_msg
        self._canvas.update()

    def _target_page_width(self) -> int:
        vp_w = self._scroll.viewport().width() if hasattr(self, "_scroll") else 0
        base_w = max(460, (vp_w if vp_w > 120 else self.width() - 48) - _CANVAS_PADDING_X * 2)
        return max(180, int(base_w * self._zoom))

    def _rebuild_layout(
        self,
        *,
        anchor_page: int | None = None,
        preserve_scroll: bool = False,
    ) -> None:
        pages = self._workspace.pages
        if not pages:
            self._canvas.set_layout_geometry([], QSize(0, 0))
            return

        sb_v = self._scroll.verticalScrollBar()
        anchor_idx = self._index
        anchor_offset_ratio = 0.0
        if preserve_scroll and 0 <= anchor_idx < len(self._canvas.page_rects):
            old_rect = self._canvas.page_rects[anchor_idx]
            anchor_offset_ratio = (sb_v.value() - old_rect.top()) / max(1, old_rect.height())

        target_w = self._target_page_width()
        vp_w = max(target_w + _CANVAS_PADDING_X * 2, self._scroll.viewport().width())
        canvas_w = max(vp_w, target_w + _CANVAS_PADDING_X * 2)

        rects: list[QRect] = []
        y = _CANVAS_PADDING_Y
        for page in pages:
            ratio = self._default_ratio_for_page(page)
            # Mantém largura consistente e altura proporcional à orientação da página
            page_w = target_w
            page_h = max(120, round(page_w * ratio))
            x = (canvas_w - page_w) // 2
            rects.append(QRect(x, y, page_w, page_h))
            y += page_h + _PAGE_LABEL_HEIGHT + _PAGE_GAP_PX

        total_h = max(self._scroll.viewport().height(), y - _PAGE_GAP_PX + _CANVAS_PADDING_Y)

        self._syncing_scroll = True
        try:
            self._canvas.set_layout_geometry(rects, QSize(canvas_w, total_h))
            if anchor_page is not None and 0 <= anchor_page < len(rects):
                self._scroll_to_rect(rects[anchor_page])
            elif preserve_scroll and 0 <= anchor_idx < len(rects):
                new_rect = rects[anchor_idx]
                new_y = round(new_rect.top() + anchor_offset_ratio * new_rect.height())
                sb_v.setValue(max(0, min(sb_v.maximum(), new_y)))
        finally:
            self._syncing_scroll = False

        self._prefetch_nearby_pages()

    def _jump_to_initial_page(self) -> None:
        if self._is_closing:
            return
        self._rebuild_layout(anchor_page=self._index)
        self._update_header()

    def _scroll_to_rect(self, rect: QRect) -> None:
        sb_v = self._scroll.verticalScrollBar()
        target_y = max(0, rect.top() - 16)
        sb_v.setValue(min(sb_v.maximum(), target_y))

    def scroll_to_page(self, index: int) -> None:
        """Rola diretamente para a página informada mantendo navegação contínua."""
        pages = self._workspace.pages
        if not pages:
            return
        clamped = max(0, min(index, len(pages) - 1))
        self._index = clamped
        rects = self._canvas.page_rects
        if 0 <= clamped < len(rects):
            self._syncing_scroll = True
            try:
                self._scroll_to_rect(rects[clamped])
            finally:
                self._syncing_scroll = False
        self._update_header()
        self._canvas.update()
        self._prefetch_nearby_pages()

    def _on_scroll_changed(self, _value: int) -> None:
        if self._syncing_scroll or self._is_closing:
            return
        rects = self._canvas.page_rects
        if not rects:
            return

        vp_top = self._scroll.verticalScrollBar().value()
        vp_height = max(1, self._scroll.viewport().height())
        vp_bottom = vp_top + vp_height
        vp_center = vp_top + vp_height * 0.35

        best_idx = self._index
        best_overlap = -1
        for idx, r in enumerate(rects):
            if r.bottom() < vp_top:
                continue
            if r.top() > vp_bottom:
                break
            overlap = min(r.bottom(), vp_bottom) - max(r.top(), vp_top)
            if r.top() <= vp_center <= r.bottom():
                best_idx = idx
                break
            if overlap > best_overlap:
                best_overlap = overlap
                best_idx = idx

        if best_idx != self._index:
            self._index = best_idx
            self._update_header()
            self._canvas.update()
        self._prefetch_nearby_pages()

    def _go(self, delta: int) -> None:
        new_idx = self._index + delta
        if 0 <= new_idx < self._workspace.page_count:
            self.scroll_to_page(new_idx)

    def _adjust_zoom(self, delta: float) -> None:
        new_zoom = max(0.4, min(3.0, round(self._zoom + delta, 2)))
        if new_zoom == self._zoom:
            return
        self._zoom = new_zoom
        self._zoom_lbl.setText(f"{int(self._zoom * 100)}%")
        self._rebuild_layout(preserve_scroll=True)

    def _reset_zoom(self) -> None:
        if self._zoom == 1.0:
            return
        self._zoom = 1.0
        self._zoom_lbl.setText("100%")
        self._rebuild_layout(preserve_scroll=True)

    def _rotate_current(self, delta: int = 90) -> None:
        if not (0 <= self._index < self._workspace.page_count):
            return
        self.rotate_page_requested.emit(self._index, delta)
        self._prerender_page_sync(self._index)
        self._rebuild_layout(preserve_scroll=True)
        self._update_header()
        self._canvas.update()

    def _update_header(self) -> None:
        pages = self._workspace.pages
        if not pages:
            self.accept()
            return
        self._index = max(0, min(self._index, len(pages) - 1))
        page = pages[self._index]

        self._title_lbl.setText(f"Página {self._index + 1} de {len(pages)}")
        rot_str = f" · Rotação {page.rotation}°" if page.rotation else ""
        self._sub_lbl.setText(f"{page.display_origin}{rot_str}")
        self._prev_btn.setEnabled(self._index > 0)
        self._next_btn.setEnabled(self._index < len(pages) - 1)
        self._zoom_lbl.setText(f"{int(self._zoom * 100)}%")

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._scroll.viewport() and event.type() == QEvent.Type.Wheel:
            wheel = event
            if isinstance(wheel, QWheelEvent) and (
                wheel.modifiers() & Qt.KeyboardModifier.ControlModifier
            ):
                delta = 0.15 if wheel.angleDelta().y() > 0 else -0.15
                self._adjust_zoom(delta)
                return True
        return super().eventFilter(watched, event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_canvas") and self._workspace.page_count > 0:
            self._rebuild_layout(preserve_scroll=True)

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
        mods = event.modifiers()
        ctrl_shift = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
        if (mods & ctrl_shift) == ctrl_shift:
            if event.key() == Qt.Key.Key_Right:
                self._rotate_current(90)
                event.accept()
                return
            if event.key() == Qt.Key.Key_Left:
                self._rotate_current(-90)
                event.accept()
                return
            if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                self._rotate_current(180)
                event.accept()
                return
            if event.key() == Qt.Key.Key_R:
                self._rotate_current(-90)
                event.accept()
                return

        if (mods & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_R:
            self._rotate_current(90)
            event.accept()
            return

        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_PageUp):
            self._go(-1)
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Right, Qt.Key.Key_PageDown):
            self._go(1)
            event.accept()
            return
        if event.key() == Qt.Key.Key_Home:
            self.scroll_to_page(0)
            event.accept()
            return
        if event.key() == Qt.Key.Key_End:
            self.scroll_to_page(self._workspace.page_count - 1)
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self._adjust_zoom(0.2)
            event.accept()
            return
        if event.key() == Qt.Key.Key_Minus:
            self._adjust_zoom(-0.2)
            event.accept()
            return
        if event.key() == Qt.Key.Key_0 and (mods & Qt.KeyboardModifier.ControlModifier):
            self._reset_zoom()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Space):
            self.accept()
            event.accept()
            return
        super().keyPressEvent(event)

    def done(self, result: int) -> None:
        self._is_closing = True
        with contextlib.suppress(Exception):
            self._pool.clear()
            self._pool.waitForDone(500)
        super().done(result)
