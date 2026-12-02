"""Grade virtualizada de miniaturas com reordenação dinâmica em tempo real e Drag & Drop."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import (
    QAbstractListModel,
    QEvent,
    QItemSelectionModel,
    QMimeData,
    QModelIndex,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDrag,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QListView,
    QMenu,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from dv_pdf_suite.models.document import PageItem
from dv_pdf_suite.models.workspace import DocumentWorkspace
from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette
from dv_pdf_suite.utils.natural_sort import sort_explorer_batch
from dv_pdf_suite.workers.thumbnail_worker import ThumbnailManager

PAGE_MIME_TYPE = "application/x-dv-pdf-suite-pages"
ROLE_PAGE_ITEM = Qt.ItemDataRole.UserRole + 1
ROLE_IS_DRAG_PLACEHOLDER = Qt.ItemDataRole.UserRole + 2


class ThumbnailListModel(QAbstractListModel):
    """Modelo leve conectado ao DocumentWorkspace com suporte a reordenação ao vivo."""

    external_files_dropped = Signal(list, int)  # (paths, insert_at)

    def __init__(
        self,
        workspace: DocumentWorkspace,
        thumbnails: ThumbnailManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._workspace = workspace
        self._thumbnails = thumbnails
        self._pages: list[PageItem] = workspace.pages
        self._key_to_rows: dict[tuple[object, ...], list[int]] = {}
        self._drag_origin_pages: list[PageItem] | None = None
        self._dragging_ids: set[str] = set()
        self._rebuild_key_index()
        self._thumbnails.thumbnail_ready.connect(self._on_thumbnail_ready)

    def _rebuild_key_index(self) -> None:
        """Mantém índice O(1) de cache_key_base -> linhas para PDFs com 500+ páginas."""
        index: dict[tuple[object, ...], list[int]] = {}
        for row, page in enumerate(self._pages):
            index.setdefault(page.cache_key_base, []).append(row)
        self._key_to_rows = index

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008
        if parent.isValid():
            return 0
        return len(self._pages)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid() or not (0 <= index.row() < len(self._pages)):
            return None
        page = self._pages[index.row()]
        if role == ROLE_PAGE_ITEM:
            return page
        if role == ROLE_IS_DRAG_PLACEHOLDER:
            return page.id in self._dragging_ids
        if role == Qt.ItemDataRole.DisplayRole:
            return page.display_origin
        if role == Qt.ItemDataRole.ToolTipRole:
            rot_info = f" · Rotação {page.rotation}°" if page.rotation else ""
            return f"Página {index.row() + 1}\n{page.display_origin}{rot_info}"
        return None

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.isValid():
            return base | Qt.ItemFlag.ItemIsDragEnabled
        return base | Qt.ItemFlag.ItemIsDropEnabled

    def supportedDropActions(self) -> Qt.DropAction:
        return Qt.DropAction.MoveAction | Qt.DropAction.CopyAction

    def mimeTypes(self) -> list[str]:
        return [PAGE_MIME_TYPE, "text/uri-list"]

    def mimeData(self, indexes: list[QModelIndex]) -> QMimeData:
        mime = QMimeData()
        rows = sorted({idx.row() for idx in indexes if idx.isValid()})
        mime.setData(PAGE_MIME_TYPE, json.dumps(rows).encode("utf-8"))
        return mime

    # --- Reordenação Dinâmica em Tempo Real (Live Drag) ---
    @property
    def is_live_dragging(self) -> bool:
        return self._drag_origin_pages is not None

    def begin_live_drag(self, rows: list[int]) -> list[str]:
        valid = sorted({r for r in rows if 0 <= r < len(self._pages)})
        if not valid:
            return []
        self._drag_origin_pages = list(self._pages)
        ids = [self._pages[r].id for r in valid]
        self._dragging_ids = set(ids)
        if self._pages:
            self.dataChanged.emit(self.index(0), self.index(len(self._pages) - 1))
        return ids

    def update_live_drag(self, target_index: int) -> bool:
        """Reorganiza dinamicamente as páginas enquanto o usuário arrasta o card."""
        if not self._dragging_ids:
            return False

        moving = [p for p in self._pages if p.id in self._dragging_ids]
        remaining = [p for p in self._pages if p.id not in self._dragging_ids]
        if not moving:
            return False

        insert_pos = max(0, min(target_index, len(remaining)))
        new_order = remaining[:insert_pos] + moving + remaining[insert_pos:]
        if new_order == self._pages:
            return False

        self.layoutAboutToBeChanged.emit()
        self._pages = new_order
        self._rebuild_key_index()
        self.layoutChanged.emit()
        return True

    def finish_live_drag(self, commit: bool) -> tuple[list[PageItem] | None, list[int]]:
        """Finaliza o arrasto retornando a nova ordem (se commit=True) e os novos índices."""
        if self._drag_origin_pages is None:
            return None, []

        dragged_ids = set(self._dragging_ids)
        origin = self._drag_origin_pages
        final_pages = list(self._pages)

        self._drag_origin_pages = None
        self._dragging_ids.clear()

        if not commit:
            self.layoutAboutToBeChanged.emit()
            self._pages = origin
            self._rebuild_key_index()
            self.layoutChanged.emit()
            return None, []

        new_rows = [i for i, p in enumerate(final_pages) if p.id in dragged_ids]
        if final_pages:
            self.dataChanged.emit(self.index(0), self.index(len(final_pages) - 1))
        return final_pages, new_rows

    def sync_from_workspace(self) -> None:
        self._drag_origin_pages = None
        self._dragging_ids.clear()
        self.beginResetModel()
        self._pages = self._workspace.pages
        self._rebuild_key_index()
        self.endResetModel()

    def _on_thumbnail_ready(self, cache_key: tuple[object, ...]) -> None:
        base_key = cache_key[:4]
        rows = self._key_to_rows.get(base_key)
        if not rows:
            return
        total = len(self._pages)
        for row in rows:
            if 0 <= row < total:
                idx = self.index(row)
                self.dataChanged.emit(idx, idx)


class ThumbnailDelegate(QStyledItemDelegate):
    """Pinta cada miniatura como um cartão moderno com checkbox e botões rápidos em hover."""

    HEADER_HEIGHT = 28
    FOOTER_HEIGHT = 28
    CARD_PADDING = 10
    OUTER_MARGIN = 8
    BTN_SIZE = 22
    BTN_GAP = 4

    def __init__(
        self,
        workspace: DocumentWorkspace,
        thumbnails: ThumbnailManager,
        palette: ThemePalette,
        card_width: int = 170,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._workspace = workspace
        self._thumbnails = thumbnails
        self._palette = palette
        self._card_width = card_width
        self._hovered_row: int = -1
        self._hovered_action: str | None = None
        self._rebuild_action_pixmaps()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._rebuild_action_pixmaps()

    def set_card_width(self, width: int) -> None:
        self._card_width = max(120, min(260, width))

    @property
    def card_width(self) -> int:
        return self._card_width

    def set_hover_state(self, row: int, action: str | None) -> None:
        self._hovered_row = row
        self._hovered_action = action

    def _rebuild_action_pixmaps(self) -> None:
        p = self._palette
        self._pix_preview = render_svg_pixmap("eye", p.text, size=13, stroke_width=2.0)
        self._pix_rotate = render_svg_pixmap("rotate_cw", p.text, size=13, stroke_width=2.0)
        self._pix_delete = render_svg_pixmap("x", p.danger, size=13, stroke_width=2.2)

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        w = self._card_width + self.OUTER_MARGIN * 2
        thumb_h = round(self._card_width * 1.26)
        h = (
            self.OUTER_MARGIN * 2
            + self.CARD_PADDING * 2
            + self.HEADER_HEIGHT
            + thumb_h
            + self.FOOTER_HEIGHT
        )
        return QSize(w, h)

    def action_rects(self, item_rect: QRect) -> dict[str, QRect]:
        """Retorna os retângulos clicáveis dos 3 botões rápidos no topo direito do cartão."""
        card = item_rect.adjusted(
            self.OUTER_MARGIN, self.OUTER_MARGIN, -self.OUTER_MARGIN, -self.OUTER_MARGIN
        )
        top = card.top() + self.CARD_PADDING
        right = card.right() - self.CARD_PADDING
        s = self.BTN_SIZE
        g = self.BTN_GAP

        del_rect = QRect(right - s + 1, top, s, s)
        rot_rect = QRect(del_rect.left() - g - s, top, s, s)
        prev_rect = QRect(rot_rect.left() - g - s, top, s, s)
        return {"preview": prev_rect, "rotate": rot_rect, "delete": del_rect}

    def hit_test_action(self, item_rect: QRect, pos: QPoint) -> str | None:
        for name, rect in self.action_rects(item_rect).items():
            if rect.contains(pos):
                return name
        return None

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex,
    ) -> None:
        page = index.data(ROLE_PAGE_ITEM)
        if not isinstance(page, PageItem):
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        p = self._palette
        is_placeholder = bool(index.data(ROLE_IS_DRAG_PLACEHOLDER))

        card_rect = QRectF(
            option.rect.adjusted(
                self.OUTER_MARGIN,
                self.OUTER_MARGIN,
                -self.OUTER_MARGIN,
                -self.OUTER_MARGIN,
            )
        )

        # Espaço de destino dinâmico enquanto o usuário arrasta a página
        if is_placeholder:
            slot_path = QPainterPath()
            slot_path.addRoundedRect(card_rect, 12.0, 12.0)
            fill = QColor(p.accent)
            fill.setAlpha(36 if p.is_dark else 26)
            painter.fillPath(slot_path, fill)
            dash_pen = QPen(QColor(p.accent), 2.0, Qt.PenStyle.DashLine)
            painter.setPen(dash_pen)
            painter.drawPath(slot_path)

            num_font = QFont(option.font)
            num_font.setPixelSize(12)
            num_font.setBold(True)
            painter.setFont(num_font)
            painter.setPen(QColor(p.accent))
            painter.drawText(
                card_rect,
                Qt.AlignmentFlag.AlignCenter,
                f"Posição {index.row() + 1}",
            )
            painter.restore()
            return

        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hovered = index.row() == self._hovered_row

        # Halo suave de seleção (Vermelho PDF)
        if is_selected:
            glow_rect = card_rect.adjusted(-2.5, -2.5, 2.5, 2.5)
            glow_path = QPainterPath()
            glow_path.addRoundedRect(glow_rect, 14.0, 14.0)
            glow_color = QColor(p.accent)
            glow_color.setAlpha(68 if p.is_dark else 48)
            painter.fillPath(glow_path, glow_color)

        # Fundo do cartão
        card_path = QPainterPath()
        card_path.addRoundedRect(card_rect, 12.0, 12.0)
        painter.fillPath(card_path, QColor(p.surface))

        # Borda do cartão
        border_color = (
            QColor(p.accent)
            if is_selected
            else (QColor(p.border_strong) if is_hovered else QColor(p.border))
        )
        border_w = 1.8 if is_selected else 1.0
        painter.setPen(QPen(border_color, border_w))
        painter.drawPath(card_path)

        # --- Cabeçalho: Checkbox (esquerda) + Botões rápidos (direita em hover/seleção) ---
        cb_size = 18
        cb_rect = QRectF(
            card_rect.left() + self.CARD_PADDING,
            card_rect.top() + self.CARD_PADDING + 2,
            cb_size,
            cb_size,
        )
        cb_path = QPainterPath()
        cb_path.addRoundedRect(cb_rect, 5.0, 5.0)
        if is_selected:
            painter.fillPath(cb_path, QColor(p.accent))
            check_pen = QPen(
                QColor("#FFFFFF"),
                2.0,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            painter.setPen(check_pen)
            cx, cy = cb_rect.left(), cb_rect.top()
            painter.drawLine(QPointF(cx + 4.5, cy + 9.2), QPointF(cx + 7.8, cy + 12.5))
            painter.drawLine(QPointF(cx + 7.8, cy + 12.5), QPointF(cx + 13.8, cy + 5.8))
        else:
            painter.fillPath(cb_path, QColor(p.surface_alt))
            painter.setPen(QPen(QColor(p.border_strong if is_hovered else p.border), 1.2))
            painter.drawPath(cb_path)

        # Botões rápidos ao passar o mouse ou selecionar
        if is_hovered or is_selected:
            rects = self.action_rects(option.rect)
            icons = {
                "preview": self._pix_preview,
                "rotate": self._pix_rotate,
                "delete": self._pix_delete,
            }
            for act_name, r in rects.items():
                rf = QRectF(r)
                if is_hovered and self._hovered_action == act_name:
                    bg = QColor(p.danger_soft if act_name == "delete" else p.hover)
                    btn_path = QPainterPath()
                    btn_path.addRoundedRect(rf, 6.0, 6.0)
                    painter.fillPath(btn_path, bg)
                pix = icons[act_name]
                logical_w = pix.width() / pix.devicePixelRatio()
                logical_h = pix.height() / pix.devicePixelRatio()
                px_x = rf.left() + (rf.width() - logical_w) / 2
                px_y = rf.top() + (rf.height() - logical_h) / 2
                painter.drawPixmap(QPointF(px_x, px_y), pix)

        # --- Área da Miniatura ---
        thumb_area = QRectF(
            card_rect.left() + self.CARD_PADDING,
            card_rect.top() + self.CARD_PADDING + self.HEADER_HEIGHT,
            card_rect.width() - self.CARD_PADDING * 2,
            card_rect.height() - self.CARD_PADDING * 2 - self.HEADER_HEIGHT - self.FOOTER_HEIGHT,
        )
        area_path = QPainterPath()
        area_path.addRoundedRect(thumb_area, 8.0, 8.0)
        painter.fillPath(area_path, QColor(p.surface_alt))

        inner_box = thumb_area.adjusted(8, 8, -8, -8)
        device = painter.device()
        dpr = max(1.25, min(2.5, float(device.devicePixelRatioF()) if device is not None else 1.5))
        target_px = int(max(inner_box.width(), inner_box.height()) * dpr)
        src_doc = self._workspace.get_document(page.source_id)
        pixmap = self._thumbnails.get_pixmap(page, src_doc, target_px)

        if pixmap is not None and not pixmap.isNull():
            scale = min(
                inner_box.width() / max(1, pixmap.width()),
                inner_box.height() / max(1, pixmap.height()),
            )
            draw_w = pixmap.width() * scale
            draw_h = pixmap.height() * scale
            draw_rect = QRectF(
                inner_box.center().x() - draw_w / 2,
                inner_box.center().y() - draw_h / 2,
                draw_w,
                draw_h,
            )

            shadow_rect = draw_rect.translated(0, 2)
            painter.fillRect(shadow_rect, QColor(0, 0, 0, 40 if p.is_dark else 20))
            painter.drawPixmap(draw_rect, pixmap, QRectF(pixmap.rect()))
            painter.setPen(QPen(QColor(p.paper_border), 1.0))
            painter.drawRect(draw_rect)

            if page.rotation:
                badge_rect = QRectF(
                    thumb_area.right() - 36,
                    thumb_area.bottom() - 22,
                    30,
                    16,
                )
                bp = QPainterPath()
                bp.addRoundedRect(badge_rect, 5.0, 5.0)
                badge_bg = QColor(p.accent)
                badge_bg.setAlpha(220)
                painter.fillPath(bp, badge_bg)
                painter.setPen(QColor("#FFFFFF"))
                badge_font = QFont(option.font)
                badge_font.setPixelSize(10)
                badge_font.setBold(True)
                painter.setFont(badge_font)
                painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, f"{page.rotation}°")
        else:
            ph_w = min(inner_box.width() * 0.72, inner_box.height() * 0.7)
            ph_h = min(inner_box.height() * 0.9, ph_w * 1.38)
            ph_rect = QRectF(
                inner_box.center().x() - ph_w / 2,
                inner_box.center().y() - ph_h / 2,
                ph_w,
                ph_h,
            )
            ph_path = QPainterPath()
            ph_path.addRoundedRect(ph_rect, 4.0, 4.0)
            painter.fillPath(ph_path, QColor(p.surface))
            painter.setPen(QPen(QColor(p.border), 1.0))
            painter.drawPath(ph_path)
            painter.setPen(QColor(p.text_muted))
            small_font = QFont(option.font)
            small_font.setPixelSize(11)
            painter.setFont(small_font)
            painter.drawText(ph_rect, Qt.AlignmentFlag.AlignCenter, "...")

        # --- Rodapé: Bolinha colorida do arquivo + Nome truncado + Pill com nº da página ---
        footer_top = thumb_area.bottom() + 6
        footer_h = self.FOOTER_HEIGHT - 6

        num_text = str(index.row() + 1)
        num_font = QFont(option.font)
        num_font.setPixelSize(11)
        num_font.setBold(True)
        num_fm = QFontMetrics(num_font)
        pill_w = max(24, num_fm.horizontalAdvance(num_text) + 12)
        pill_rect = QRectF(
            card_rect.right() - self.CARD_PADDING - pill_w,
            footer_top,
            pill_w,
            footer_h,
        )
        pill_path = QPainterPath()
        pill_path.addRoundedRect(pill_rect, 6.0, 6.0)
        painter.fillPath(
            pill_path,
            QColor(p.accent if is_selected else p.surface_alt),
        )
        painter.setFont(num_font)
        painter.setPen(QColor("#FFFFFF" if is_selected else p.text))
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, num_text)

        dot_size = 7.0
        dot_x = card_rect.left() + self.CARD_PADDING
        dot_y = footer_top + (footer_h - dot_size) / 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(page.color_hex))
        painter.drawEllipse(QRectF(dot_x, dot_y, dot_size, dot_size))

        label_left = dot_x + dot_size + 6
        label_w = max(10.0, pill_rect.left() - label_left - 6)
        label_rect = QRectF(label_left, footer_top, label_w, footer_h)
        label_font = QFont(option.font)
        label_font.setPixelSize(11)
        painter.setFont(label_font)
        painter.setPen(QColor(p.text_muted))
        elided = QFontMetrics(label_font).elidedText(
            page.display_origin, Qt.TextElideMode.ElideMiddle, int(label_w)
        )
        painter.drawText(
            label_rect,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            elided,
        )

        painter.restore()


class ThumbnailGridView(QListView):
    """Grade virtualizada com reordenação dinâmica em tempo real, zoom fluido e hover actions."""

    selection_changed_rows = Signal(list)
    preview_requested = Signal(int)
    rotate_requested = Signal(list, int)
    duplicate_requested = Signal(list)
    delete_requested = Signal(list)
    extract_requested = Signal(list)
    export_images_requested = Signal(list)
    insert_blank_requested = Signal(int)
    live_reorder_committed = Signal(list, list)  # (new_pages, selected_rows)
    external_files_dropped = Signal(list, int)
    zoom_delta_requested = Signal(int)

    def __init__(
        self,
        workspace: DocumentWorkspace,
        thumbnails: ThumbnailManager,
        palette: ThemePalette,
        initial_card_width: int = 170,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._workspace = workspace
        self._thumbnails = thumbnails
        self._live_drop_accepted = False

        self.setObjectName("ThumbnailGrid")
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Snap)
        self.setUniformItemSizes(True)
        self.setSpacing(4)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionRectVisible(True)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)  # O placeholder vivo substitui o indicador padrão
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)

        self._model = ThumbnailListModel(workspace, thumbnails, self)
        self._model.external_files_dropped.connect(self.external_files_dropped.emit)
        self.setModel(self._model)

        self._delegate = ThumbnailDelegate(
            workspace=workspace,
            thumbnails=thumbnails,
            palette=palette,
            card_width=initial_card_width,
            parent=self,
        )
        self.setItemDelegate(self._delegate)
        self._apply_grid_metrics()

        self.selectionModel().selectionChanged.connect(self._emit_selection)
        self.doubleClicked.connect(self._on_double_clicked)

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._delegate.set_palette(palette)
        self.viewport().update()

    def set_card_width(self, width: int) -> None:
        self._delegate.set_card_width(width)
        self._apply_grid_metrics()
        self.scheduleDelayedItemsLayout()
        self.viewport().update()

    def _apply_grid_metrics(self) -> None:
        hint = self._delegate.sizeHint(QStyleOptionViewItem(), QModelIndex())
        self.setGridSize(hint)

    def sync_workspace(self, select_rows: list[int] | None = None) -> None:
        self._model.sync_from_workspace()
        if select_rows:
            self.select_rows(select_rows)
        else:
            self._emit_selection()

    def selected_rows(self) -> list[int]:
        return sorted({idx.row() for idx in self.selectionModel().selectedIndexes()})

    def select_rows(self, rows: list[int]) -> None:
        sel = self.selectionModel()
        sel.clearSelection()
        count = self._model.rowCount()
        for r in rows:
            if 0 <= r < count:
                sel.select(
                    self._model.index(r),
                    QItemSelectionModel.SelectionFlag.Select,
                )
        self._emit_selection()

    def _emit_selection(self) -> None:
        self.selection_changed_rows.emit(self.selected_rows())

    def _on_double_clicked(self, index: QModelIndex) -> None:
        if index.isValid():
            self.preview_requested.emit(index.row())

    # --- Criação do Ghost Translúcido e Início do Live Drag ---
    def _build_drag_pixmap(self, rows: list[int]) -> QPixmap:
        first_idx = self._model.index(rows[0])
        hint = self._delegate.sizeHint(QStyleOptionViewItem(), first_idx)
        w = int(hint.width() * 0.78)
        h = int(hint.height() * 0.78)
        dpr = max(1.0, min(2.5, float(self.devicePixelRatioF())))
        pix = QPixmap(round(w * dpr), round(h * dpr))
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(0.88)

        p = self._palette
        card = QRectF(4, 4, w - 8, h - 8)
        path = QPainterPath()
        path.addRoundedRect(card, 11.0, 11.0)
        painter.fillPath(path, QColor(p.surface))
        painter.setPen(QPen(QColor(p.accent), 2.0))
        painter.drawPath(path)

        page = first_idx.data(ROLE_PAGE_ITEM)
        if isinstance(page, PageItem):
            src_doc = self._workspace.get_document(page.source_id)
            thumb = self._thumbnails.get_pixmap(page, src_doc, int(max(w, h) * dpr))
            if thumb is not None and not thumb.isNull():
                box = card.adjusted(10, 12, -10, -24)
                scale = min(
                    box.width() / max(1, thumb.width()), box.height() / max(1, thumb.height())
                )
                dw, dh = thumb.width() * scale, thumb.height() * scale
                dr = QRectF(box.center().x() - dw / 2, box.center().y() - dh / 2, dw, dh)
                painter.drawPixmap(dr, thumb, QRectF(thumb.rect()))

        if len(rows) > 1:
            badge = QRectF(card.right() - 34, card.top() + 8, 26, 22)
            bp = QPainterPath()
            bp.addRoundedRect(badge, 8.0, 8.0)
            painter.fillPath(bp, QColor(p.accent))
            painter.setPen(QColor("#FFFFFF"))
            f = QFont(self.font())
            f.setBold(True)
            f.setPixelSize(11)
            painter.setFont(f)
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, f"{len(rows)}")

        painter.end()
        return pix

    def startDrag(self, supported_actions: Qt.DropAction) -> None:
        rows = self.selected_rows()
        if not rows:
            return

        self._live_drop_accepted = False
        drag_pixmap = self._build_drag_pixmap(rows)
        mime = self._model.mimeData([self._model.index(r) for r in rows])

        self._delegate.set_hover_state(-1, None)
        self._model.begin_live_drag(rows)

        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(drag_pixmap)
        dpr = max(1.0, drag_pixmap.devicePixelRatio())
        drag.setHotSpot(
            QPoint(int(drag_pixmap.width() / (2 * dpr)), int(drag_pixmap.height() / (2 * dpr)))
        )

        drag.exec(Qt.DropAction.MoveAction)

        if self._model.is_live_dragging:
            if self._live_drop_accepted:
                final_pages, new_rows = self._model.finish_live_drag(commit=True)
                if final_pages is not None:
                    self.live_reorder_committed.emit(final_pages, new_rows)
            else:
                self._model.finish_live_drag(commit=False)

    def _compute_live_target(self, pos: QPoint) -> int:
        """Calcula o índice de destino baseado na grade mesmo entre espaços de cartões."""
        count = self._model.rowCount()
        if count <= 1:
            return 0

        grid = self.gridSize()
        cell_w = max(1, grid.width())
        cell_h = max(1, grid.height())
        viewport_w = max(cell_w, self.viewport().width())
        cols = max(1, viewport_w // cell_w)

        scroll_y = self.verticalScrollBar().value()
        col = max(0, min(cols - 1, pos.x() // cell_w))
        row_band = max(0, (pos.y() + scroll_y) // cell_h)
        target = row_band * cols + col
        return max(0, min(target, count - 1))

    # --- Mouse hover & clique nos botões rápidos do card ---
    def _update_hover_state(self, new_row: int, new_action: str | None) -> None:
        old_row = self._delegate._hovered_row
        old_action = self._delegate._hovered_action
        if old_row == new_row and old_action == new_action:
            return

        self._delegate.set_hover_state(new_row, new_action)
        self.viewport().setCursor(
            Qt.CursorShape.PointingHandCursor if new_action else Qt.CursorShape.ArrowCursor
        )
        # Repinta apenas os cartões afetados em vez da viewport inteira (economia enorme de CPU)
        vp = self.viewport()
        count = self._model.rowCount()
        for r in {old_row, new_row}:
            if 0 <= r < count:
                rect = self.visualRect(self._model.index(r))
                if rect.isValid():
                    vp.update(rect.adjusted(-4, -4, 4, 4))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        index = self.indexAt(pos)
        if index.isValid():
            action = self._delegate.hit_test_action(self.visualRect(index), pos)
            self._update_hover_state(index.row(), action)
        else:
            self._update_hover_state(-1, None)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._update_hover_state(-1, None)
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            index = self.indexAt(pos)
            if index.isValid():
                action = self._delegate.hit_test_action(self.visualRect(index), pos)
                if action == "preview":
                    self.preview_requested.emit(index.row())
                    return
                if action == "rotate":
                    self.rotate_requested.emit([index.row()], 90)
                    return
                if action == "delete":
                    self.delete_requested.emit([index.row()])
                    return
        super().mousePressEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = 14 if event.angleDelta().y() > 0 else -14
            self.zoom_delta_requested.emit(delta)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        mods = event.modifiers()
        ctrl_shift = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
        if (mods & ctrl_shift) == ctrl_shift and event.key() in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
        ):
            rows = self.selected_rows()
            if rows:
                delta = (
                    90
                    if event.key() == Qt.Key.Key_Right
                    else (-90 if event.key() == Qt.Key.Key_Left else 180)
                )
                self.rotate_requested.emit(rows, delta)
            event.accept()
            return

        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            rows = self.selected_rows()
            if rows:
                self.preview_requested.emit(rows[0])
                event.accept()
                return
            current = self.currentIndex()
            if current.isValid():
                self.preview_requested.emit(current.row())
                event.accept()
                return
        elif event.key() == Qt.Key.Key_Escape:
            self.clearSelection()
            event.accept()
            return
        super().keyPressEvent(event)

    # --- Drag & Drop (Reordenação Dinâmica + Arquivos Externos) ---
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasFormat(PAGE_MIME_TYPE) or event.mimeData().hasUrls():
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if event.mimeData().hasFormat(PAGE_MIME_TYPE) and self._model.is_live_dragging:
            pos = event.position().toPoint()
            target = self._compute_live_target(pos)
            if self._model.update_live_drag(target):
                self.viewport().update()

            # Auto-scroll suave perto das bordas superior e inferior
            vh = self.viewport().height()
            sb = self.verticalScrollBar()
            if pos.y() < 42:
                sb.setValue(sb.value() - 18)
            elif pos.y() > vh - 42:
                sb.setValue(sb.value() + 18)

            event.acceptProposedAction()
            return

        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        mime = event.mimeData()
        if mime.hasFormat(PAGE_MIME_TYPE) and self._model.is_live_dragging:
            self._live_drop_accepted = True
            event.acceptProposedAction()
            return

        if mime.hasUrls():
            drop_pos = event.position().toPoint()
            index = self.indexAt(drop_pos)
            if index.isValid():
                rect = self.visualRect(index)
                target = index.row() if drop_pos.x() < rect.center().x() else index.row() + 1
            else:
                target = self._model.rowCount()
            paths = sort_explorer_batch(
                [Path(u.toLocalFile()) for u in mime.urls() if u.isLocalFile()]
            )
            if paths:
                self.external_files_dropped.emit(paths, target)
                event.acceptProposedAction()
                return

        super().dropEvent(event)

    # --- Menu de Contexto (botão direito) ---
    def _open_context_menu(self, pos: QPoint) -> None:
        index = self.indexAt(pos)
        rows = self.selected_rows()
        if index.isValid() and index.row() not in rows:
            self.select_rows([index.row()])
            rows = [index.row()]

        menu = QMenu(self)
        p = self._palette

        if rows:
            act_preview = menu.addAction(svg_icon("eye", p.text, 15), "Visualizar página (Espaço)")
            act_preview.triggered.connect(lambda: self.preview_requested.emit(rows[0]))
            menu.addSeparator()

            act_cw = menu.addAction(
                svg_icon("rotate_cw", p.text, 15), "Girar 90° horário (Ctrl+Shift+→)"
            )
            act_cw.triggered.connect(lambda: self.rotate_requested.emit(rows, 90))

            act_ccw = menu.addAction(
                svg_icon("rotate_ccw", p.text, 15), "Girar 90° anti-horário (Ctrl+Shift+←)"
            )
            act_ccw.triggered.connect(lambda: self.rotate_requested.emit(rows, -90))

            act_dup = menu.addAction(svg_icon("copy", p.text, 15), "Duplicar selecionadas (Ctrl+D)")
            act_dup.triggered.connect(lambda: self.duplicate_requested.emit(rows))

            act_ext = menu.addAction(
                svg_icon("extract", p.text, 15), "Extrair selecionadas como PDF..."
            )
            act_ext.triggered.connect(lambda: self.extract_requested.emit(rows))

            act_img = menu.addAction(
                svg_icon("image", p.text, 15), "Exportar selecionadas como imagens..."
            )
            act_img.triggered.connect(lambda: self.export_images_requested.emit(rows))

            menu.addSeparator()

            insert_pos = rows[-1] + 1
            act_blank = menu.addAction(
                svg_icon("file_plus", p.text, 15), "Inserir página em branco após"
            )
            act_blank.triggered.connect(lambda: self.insert_blank_requested.emit(insert_pos))

            menu.addSeparator()

            act_del = menu.addAction(
                svg_icon("trash", p.danger, 15), "Excluir selecionadas (Delete)"
            )
            act_del.triggered.connect(lambda: self.delete_requested.emit(rows))
        else:
            act_blank = menu.addAction(
                svg_icon("file_plus", p.text, 15), "Inserir página em branco"
            )
            act_blank.triggered.connect(
                lambda: self.insert_blank_requested.emit(self._model.rowCount())
            )

        menu.exec(self.viewport().mapToGlobal(pos))
