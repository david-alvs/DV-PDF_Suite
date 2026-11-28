"""Notificação Toast flutuante moderna (substitui caixas de alerta antigas do Windows)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QEnterEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette

_TONE_COLORS = {
    "success": ("#10B981", "rgba(16, 185, 129, 0.15)", "check_circle"),
    "info": ("#E11D48", "rgba(225, 29, 72, 0.14)", "info"),
    "warning": ("#F59E0B", "rgba(245, 158, 11, 0.16)", "alert_triangle"),
    "error": ("#EF4444", "rgba(239, 68, 68, 0.16)", "alert_circle"),
}


class ToastNotification(QFrame):
    """Cartão flutuante elegante no canto inferior direito com ação opcional e fade suave."""

    def __init__(self, palette: ThemePalette, parent: QWidget) -> None:
        super().__init__(parent)
        self._palette = palette
        self._action_callback: Callable[[], None] | None = None
        self._duration_ms = 5500

        self.setObjectName("ToastCard")
        self.setFixedWidth(410)
        self.hide()

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 120 if palette.is_dark else 45))
        self._shadow = shadow
        self.setGraphicsEffect(shadow)

        self._opacity = QGraphicsOpacityEffect(self)
        self._fade_anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade_anim.setDuration(220)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

        root = QHBoxLayout(self)
        root.setContentsMargins(14, 12, 12, 12)
        root.setSpacing(12)

        self._icon_box = QLabel()
        self._icon_box.setFixedSize(36, 36)
        self._icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self._icon_box, alignment=Qt.AlignmentFlag.AlignTop)

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(4)

        self._title_lbl = QLabel()
        self._title_lbl.setStyleSheet("font-size: 13px; font-weight: 700;")
        self._title_lbl.setWordWrap(True)
        content.addWidget(self._title_lbl)

        self._msg_lbl = QLabel()
        self._msg_lbl.setObjectName("MutedLabel")
        self._msg_lbl.setWordWrap(True)
        content.addWidget(self._msg_lbl)

        actions_row = QHBoxLayout()
        actions_row.setContentsMargins(0, 4, 0, 0)
        actions_row.setSpacing(8)

        self._action_btn = QPushButton()
        self._action_btn.setObjectName("PrimaryButton")
        self._action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._action_btn.setFixedHeight(30)
        self._action_btn.clicked.connect(self._on_action_clicked)
        self._action_btn.hide()
        actions_row.addWidget(self._action_btn)
        actions_row.addStretch()
        content.addLayout(actions_row)

        root.addLayout(content, stretch=1)

        self._close_btn = QPushButton()
        self._close_btn.setObjectName("IconButton")
        self._close_btn.setFixedSize(26, 26)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.clicked.connect(self.dismiss)
        root.addWidget(self._close_btn, alignment=Qt.AlignmentFlag.AlignTop)

        self.apply_theme(palette)

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._close_btn.setIcon(svg_icon("x", palette.text_muted, size=14))
        self._shadow.setColor(QColor(0, 0, 0, 120 if palette.is_dark else 45))

    def show_toast(
        self,
        title: str,
        message: str,
        tone: str = "success",
        action_label: str | None = None,
        action_icon: str = "folder_open",
        action_callback: Callable[[], None] | None = None,
        duration_ms: int = 6000,
    ) -> None:
        color, bg_soft, icon_name = _TONE_COLORS.get(tone, _TONE_COLORS["info"])
        self._icon_box.setStyleSheet(f"background-color: {bg_soft}; border-radius: 10px;")
        self._icon_box.setPixmap(render_svg_pixmap(icon_name, color, size=19, stroke_width=2.2))

        self._title_lbl.setText(title)
        self._msg_lbl.setText(message)
        self._msg_lbl.setVisible(bool(message))

        self._action_callback = action_callback
        if action_label and action_callback is not None:
            self._action_btn.setText(action_label)
            self._action_btn.setIcon(svg_icon(action_icon, "#FFFFFF", size=14))
            self._action_btn.show()
        else:
            self._action_btn.hide()

        self._duration_ms = duration_ms
        self.adjustSize()
        self.reposition()
        self.raise_()
        self.show()

        self._hide_timer.start(self._duration_ms)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        margin_x = 20
        margin_bottom = 52
        x = max(12, parent.width() - self.width() - margin_x)
        y = max(64, parent.height() - self.height() - margin_bottom)
        self.move(x, y)

    def dismiss(self) -> None:
        self._hide_timer.stop()
        self.hide()

    def _on_action_clicked(self) -> None:
        cb = self._action_callback
        self.dismiss()
        if cb is not None:
            cb()

    def enterEvent(self, event: QEnterEvent) -> None:
        self._hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event: object) -> None:
        if self.isVisible():
            self._hide_timer.start(2600)
        super().leaveEvent(event)  # type: ignore[arg-type]
