"""Seletor de cor frameless moderno (substitui o QColorDialog nativo antigo do Windows)."""

from __future__ import annotations

import re

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette

_HEX_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")

_QUICK_PALETTE: tuple[str, ...] = (
    "#E11D48",
    "#DC2626",
    "#EA580C",
    "#D97706",
    "#16A34A",
    "#059669",
    "#0D9488",
    "#2563EB",
    "#4F46E5",
    "#7C3AED",
    "#C026D3",
    "#DB2777",
    "#111827",
    "#374151",
    "#64748B",
    "#94A3B8",
    "#CBD5E1",
    "#FFFFFF",
)


class _SatValCanvas(QWidget):
    """Área interativa 2D de Saturação (X) e Brilho/Valor (Y)."""

    changed = Signal(float, float)  # (sat 0..1, val 0..1)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hue = 0.0
        self._sat = 0.87
        self._val = 0.88
        self.setFixedSize(296, 176)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_hsv(self, hue: float, sat: float, val: float) -> None:
        self._hue = hue % 360.0
        self._sat = max(0.0, min(1.0, sat))
        self._val = max(0.0, min(1.0, val))
        self.update()

    def _pick_at(self, pos: QPointF) -> None:
        s = max(0.0, min(1.0, pos.x() / max(1.0, self.width() - 1.0)))
        v = max(0.0, min(1.0, 1.0 - pos.y() / max(1.0, self.height() - 1.0)))
        self._sat = s
        self._val = v
        self.update()
        self.changed.emit(s, v)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pick_at(event.position())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._pick_at(event.position())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 10.0, 10.0)
        painter.setClipPath(clip)

        # Gradiente horizontal: Branco -> Cor pura no Hue atual
        pure = QColor.fromHsvF(self._hue / 360.0, 1.0, 1.0)
        h_grad = QLinearGradient(rect.topLeft(), rect.topRight())
        h_grad.setColorAt(0.0, QColor("#FFFFFF"))
        h_grad.setColorAt(1.0, pure)
        painter.fillRect(rect, h_grad)

        # Gradiente vertical: Transparente -> Preto
        v_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        v_grad.setColorAt(0.0, QColor(0, 0, 0, 0))
        v_grad.setColorAt(1.0, QColor(0, 0, 0, 255))
        painter.fillRect(rect, v_grad)

        # Indicador circular de alto contraste
        cx = self._sat * (self.width() - 1.0)
        cy = (1.0 - self._val) * (self.height() - 1.0)
        painter.setClipping(False)
        painter.setPen(QPen(QColor(0, 0, 0, 140), 3.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), 7.5, 7.5)
        painter.setPen(QPen(QColor("#FFFFFF"), 2.0))
        painter.drawEllipse(QPointF(cx, cy), 7.0, 7.0)
        painter.end()


class _HueBar(QWidget):
    """Barra vertical de matiz (Hue 0°..360°) com arrasto suave."""

    changed = Signal(float)  # hue 0..359.9

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hue = 0.0
        self.setFixedSize(24, 176)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_hue(self, hue: float) -> None:
        self._hue = hue % 360.0
        self.update()

    def _pick_at(self, y: float) -> None:
        ratio = max(0.0, min(1.0, y / max(1.0, self.height() - 1.0)))
        self._hue = min(359.9, ratio * 360.0)
        self.update()
        self.changed.emit(self._hue)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pick_at(event.position().y())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._pick_at(event.position().y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bar_rect = QRectF(3.0, 1.0, self.width() - 6.0, self.height() - 2.0)
        clip = QPainterPath()
        clip.addRoundedRect(bar_rect, 9.0, 9.0)
        painter.setClipPath(clip)

        grad = QLinearGradient(bar_rect.topLeft(), bar_rect.bottomLeft())
        for stop in range(7):
            frac = stop / 6.0
            grad.setColorAt(frac, QColor.fromHsvF(min(0.9999, frac), 1.0, 1.0))
        painter.fillRect(bar_rect, grad)

        painter.setClipping(False)
        cy = (self._hue / 360.0) * (self.height() - 10.0) + 5.0
        knob = QRectF(1.0, cy - 4.5, self.width() - 2.0, 9.0)
        painter.setPen(QPen(QColor(0, 0, 0, 150), 1.5))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawRoundedRect(knob, 4.5, 4.5)
        painter.end()


class ModernColorPickerDialog(FramelessDialogBase):
    """Diálogo frameless moderno de seleção de cor (100% pt-BR, Light/Dark)."""

    def __init__(
        self,
        initial_hex: str,
        palette: ThemePalette,
        title: str = "Escolher cor",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title=title, palette=palette, parent=parent)
        self.setFixedWidth(404)

        initial = QColor(initial_hex)
        if not initial.isValid():
            initial = QColor("#E11D48")

        h, s, v, _ = initial.getHsvF()
        self._hue = 0.0 if h < 0 else h * 360.0
        self._sat = max(0.0, s)
        self._val = max(0.0, v)

        # --- Área HSV Interativa ---
        picker_row = QHBoxLayout()
        picker_row.setSpacing(12)

        self._sv_canvas = _SatValCanvas()
        self._sv_canvas.changed.connect(self._on_sv_changed)
        picker_row.addWidget(self._sv_canvas)

        self._hue_bar = _HueBar()
        self._hue_bar.changed.connect(self._on_hue_changed)
        picker_row.addWidget(self._hue_bar)
        self.body_layout.addLayout(picker_row)

        # --- Prévia + Código Hex + RGB ---
        info_card = QFrame()
        info_card.setObjectName("OptionCard")
        info_row = QHBoxLayout(info_card)
        info_row.setContentsMargins(12, 10, 12, 10)
        info_row.setSpacing(10)

        self._swatch_preview = QFrame()
        self._swatch_preview.setFixedSize(40, 32)
        info_row.addWidget(self._swatch_preview)

        hex_lbl = QLabel("Hex:")
        hex_lbl.setObjectName("MutedLabel")
        info_row.addWidget(hex_lbl)

        self._hex_input = QLineEdit()
        self._hex_input.setFixedWidth(96)
        self._hex_input.setPlaceholderText("#E11D48")
        self._hex_input.textEdited.connect(self._on_hex_edited)
        info_row.addWidget(self._hex_input)

        self._rgb_lbl = QLabel()
        self._rgb_lbl.setObjectName("MutedLabel")
        self._rgb_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        info_row.addWidget(self._rgb_lbl, stretch=1)
        self.body_layout.addWidget(info_card)

        # --- Paleta Rápida ---
        pal_card = QFrame()
        pal_card.setObjectName("OptionCard")
        pal_layout = QVBoxLayout(pal_card)
        pal_layout.setContentsMargins(12, 10, 12, 10)
        pal_layout.setSpacing(8)

        pal_heading = QLabel("CORES RÁPIDAS")
        pal_heading.setObjectName("SectionHeading")
        pal_layout.addWidget(pal_heading)

        grid = QGridLayout()
        grid.setSpacing(7)
        for idx, hex_col in enumerate(_QUICK_PALETTE):
            btn = QPushButton()
            btn.setFixedSize(26, 26)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(hex_col)
            btn.setStyleSheet(
                f"background-color: {hex_col}; border-radius: 7px; "
                f"border: 1px solid {palette.border_strong};"
            )
            btn.clicked.connect(lambda _=False, hx=hex_col: self._apply_color_hex(hx))
            grid.addWidget(btn, idx // 9, idx % 9)
        pal_layout.addLayout(grid)
        self.body_layout.addWidget(pal_card)

        # --- Rodapé ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        ok_btn = QPushButton("Aplicar cor")
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        self.body_layout.addLayout(btn_row)

        self._sync_ui(update_hex=True)

    @property
    def selected_color(self) -> QColor:
        return QColor.fromHsvF(
            max(0.0, min(0.9999, self._hue / 360.0)),
            max(0.0, min(1.0, self._sat)),
            max(0.0, min(1.0, self._val)),
        )

    @property
    def selected_hex(self) -> str:
        return self.selected_color.name().upper()

    def _on_sv_changed(self, sat: float, val: float) -> None:
        self._sat = sat
        self._val = val
        self._sync_ui(update_hex=True)

    def _on_hue_changed(self, hue: float) -> None:
        self._hue = hue
        self._sync_ui(update_hex=True)

    def _on_hex_edited(self, text: str) -> None:
        cleaned = text.strip()
        if not _HEX_RE.match(cleaned):
            return
        if not cleaned.startswith("#"):
            cleaned = f"#{cleaned}"
        self._apply_color_hex(cleaned, update_hex=False)

    def _apply_color_hex(self, hex_col: str, update_hex: bool = True) -> None:
        color = QColor(hex_col)
        if not color.isValid():
            return
        h, s, v, _ = color.getHsvF()
        if h >= 0:
            self._hue = h * 360.0
        self._sat = max(0.0, s)
        self._val = max(0.0, v)
        self._sync_ui(update_hex=update_hex)

    def _sync_ui(self, update_hex: bool) -> None:
        self._sv_canvas.set_hsv(self._hue, self._sat, self._val)
        self._hue_bar.set_hue(self._hue)

        col = self.selected_color
        hex_str = col.name().upper()
        self._swatch_preview.setStyleSheet(
            f"background-color: {hex_str}; border-radius: 8px; "
            f"border: 1px solid {self._palette.border_strong};"
        )
        if update_hex:
            self._hex_input.blockSignals(True)
            self._hex_input.setText(hex_str)
            self._hex_input.blockSignals(False)
        self._rgb_lbl.setText(f"RGB({col.red()}, {col.green()}, {col.blue()})")
