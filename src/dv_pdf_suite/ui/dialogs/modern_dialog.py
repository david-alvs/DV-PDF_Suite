"""Base frameless moderna para diálogos + alertas e prompts estilizados (zero QMessageBox)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette

_ALERT_STYLES = {
    "info": ("#E11D48", "rgba(225, 29, 72, 0.14)", "info"),
    "success": ("#10B981", "rgba(16, 185, 129, 0.15)", "check_circle"),
    "warning": ("#F59E0B", "rgba(245, 158, 11, 0.16)", "alert_triangle"),
    "error": ("#EF4444", "rgba(239, 68, 68, 0.16)", "alert_circle"),
}


class FramelessDialogBase(QDialog):
    """Base de diálogo sem moldura do Windows, com cartão arredondado, sombra e arrasto."""

    def __init__(
        self,
        title: str,
        palette: ThemePalette,
        parent: QWidget | None = None,
        show_close_button: bool = True,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._drag_pos: QPoint | None = None

        self.setWindowTitle(title)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowSystemMenuHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)

        self._card = QFrame()
        self._card.setObjectName("ModernDialogCard")
        shadow = QGraphicsDropShadowEffect(self._card)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 130 if palette.is_dark else 50))
        self._card.setGraphicsEffect(shadow)
        outer.addWidget(self._card)

        self._card_layout = QVBoxLayout(self._card)
        self._card_layout.setContentsMargins(0, 0, 0, 0)
        self._card_layout.setSpacing(0)

        # Cabeçalho arrastável próprio
        self._header = QFrame()
        self._header.setObjectName("TopBar")
        self._header.setStyleSheet(
            f"QFrame#TopBar {{ border-top-left-radius: 15px; border-top-right-radius: 15px; "
            f"background-color: {palette.surface}; border-bottom: 1px solid {palette.border}; }}"
        )
        h_layout = QHBoxLayout(self._header)
        h_layout.setContentsMargins(18, 12, 12, 12)

        self._header_title = QLabel(title)
        self._header_title.setStyleSheet("font-size: 13px; font-weight: 700;")
        h_layout.addWidget(self._header_title, stretch=1)

        if show_close_button:
            close_btn = QPushButton()
            close_btn.setObjectName("WindowCloseBtn")
            close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            close_btn.setIcon(svg_icon("x", palette.text_muted, size=14))
            close_btn.clicked.connect(self.reject)
            h_layout.addWidget(close_btn)

        self._card_layout.addWidget(self._header)

        self.body_widget = QWidget()
        self.body_layout = QVBoxLayout(self.body_widget)
        self.body_layout.setContentsMargins(22, 18, 22, 20)
        self.body_layout.setSpacing(14)
        self._card_layout.addWidget(self.body_widget, stretch=1)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._header.geometry().contains(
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


class ModernAlertDialog(FramelessDialogBase):
    """Diálogo moderno de confirmação ou aviso com visual limpo e botões consistentes."""

    def __init__(
        self,
        title: str,
        message: str,
        palette: ThemePalette,
        tone: str = "info",
        confirm_text: str = "OK",
        cancel_text: str | None = None,
        destructive: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title=title, palette=palette, parent=parent)
        self.setFixedWidth(460)

        color, bg_soft, icon_name = _ALERT_STYLES.get(tone, _ALERT_STYLES["info"])

        row = QHBoxLayout()
        row.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(42, 42)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet(f"background-color: {bg_soft}; border-radius: 12px;")
        icon_lbl.setPixmap(render_svg_pixmap(icon_name, color, size=22, stroke_width=2.1))
        row.addWidget(icon_lbl, alignment=Qt.AlignmentFlag.AlignTop)

        msg_lbl = QLabel(message)
        msg_lbl.setWordWrap(True)
        msg_lbl.setStyleSheet("font-size: 13px; line-height: 1.4;")
        row.addWidget(msg_lbl, stretch=1)
        self.body_layout.addLayout(row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        if cancel_text:
            cancel_btn = QPushButton(cancel_text)
            cancel_btn.setObjectName("SecondaryButton")
            cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            cancel_btn.clicked.connect(self.reject)
            btn_row.addWidget(cancel_btn)

        ok_btn = QPushButton(confirm_text)
        ok_btn.setObjectName("PrimaryButton" if not destructive else "PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)

        self.body_layout.addLayout(btn_row)


class ModernTextInputDialog(FramelessDialogBase):
    """Diálogo frameless moderno para entrada de texto (ex.: seleção por intervalo)."""

    def __init__(
        self,
        title: str,
        label: str,
        placeholder: str,
        palette: ThemePalette,
        confirm_text: str = "Aplicar",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title=title, palette=palette, parent=parent)
        self.setFixedWidth(430)

        lbl = QLabel(label)
        lbl.setWordWrap(True)
        self.body_layout.addWidget(lbl)

        self._input = QLineEdit()
        self._input.setPlaceholderText(placeholder)
        self._input.returnPressed.connect(self.accept)
        self.body_layout.addWidget(self._input)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        ok_btn = QPushButton(confirm_text)
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        self.body_layout.addLayout(btn_row)

        self._input.setFocus()

    @property
    def text_value(self) -> str:
        return self._input.text().strip()
