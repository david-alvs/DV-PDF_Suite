"""Tela de abertura moderna (Splash Screen) com carregamento fluido e fade-out."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite import __version__
from dv_pdf_suite.ui.icons.svg_icons import make_app_logo_pixmap
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class SplashScreen(QWidget):
    """Splash screen frameless moderno com barra de progresso animada e passos de carga."""

    finished = Signal()

    _STEPS: tuple[tuple[int, str], ...] = (
        (22, "Inicializando motor PyMuPDF..."),
        (54, "Carregando interface e ícones vetoriais..."),
        (84, "Preparando área de trabalho visual..."),
        (100, "Pronto!"),
    )

    def __init__(self, palette: ThemePalette) -> None:
        super().__init__(None)
        self._palette = palette
        self._step_idx = 0

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(460, 270)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)

        card = QFrame()
        card.setObjectName("SplashCard")
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(32)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 145 if palette.is_dark else 55))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 30, 32, 26)
        layout.setSpacing(12)

        # Topo: Logo + Nome + Versão
        brand_row = QHBoxLayout()
        brand_row.setSpacing(14)

        logo = QLabel()
        logo.setPixmap(make_app_logo_pixmap(palette.accent, size=54))
        brand_row.addWidget(logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_lbl = QLabel(
            f"<span style='font-weight:800; color:{palette.text};'>DV-PDF</span> "
            f"<span style='font-weight:400; color:{palette.text_muted};'>Suite</span>"
        )
        name_lbl.setTextFormat(Qt.TextFormat.RichText)
        name_lbl.setStyleSheet("font-size: 21px; letter-spacing: -0.3px;")
        name_row.addWidget(name_lbl)

        badge = QLabel("v2.0")
        badge.setObjectName("VersionBadge")
        name_row.addWidget(badge, alignment=Qt.AlignmentFlag.AlignVCenter)
        name_row.addStretch()
        title_col.addLayout(name_row)

        tagline = QLabel("Suíte moderna, leve e 100% offline para PDFs")
        tagline.setObjectName("MutedLabel")
        title_col.addWidget(tagline)
        brand_row.addLayout(title_col, stretch=1)
        layout.addLayout(brand_row)

        layout.addStretch()

        # Barra de progresso elegante
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(6)
        layout.addWidget(self._progress)

        footer = QHBoxLayout()
        self._status_lbl = QLabel("Iniciando...")
        self._status_lbl.setObjectName("MutedLabel")
        footer.addWidget(self._status_lbl)
        footer.addStretch()

        ver_lbl = QLabel(f"v{__version__}")
        ver_lbl.setObjectName("MutedLabel")
        footer.addWidget(ver_lbl)
        layout.addLayout(footer)

        self._bar_anim = QPropertyAnimation(self._progress, b"value", self)
        self._bar_anim.setDuration(110)
        self._bar_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(150)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._timer = QTimer(self)
        self._timer.setInterval(110)
        self._timer.timeout.connect(self._advance_step)

        self._center_on_screen()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )

    def start(self) -> None:
        """Exibe o splash limpo (sem piscar janela vazia) e inicia o progresso de abertura."""
        self.show()
        self._advance_step()
        self._timer.start()

    def _advance_step(self) -> None:
        if self._step_idx >= len(self._STEPS):
            self._timer.stop()
            self._fade_out_and_finish()
            return

        target_val, message = self._STEPS[self._step_idx]
        self._step_idx += 1
        self._status_lbl.setText(message)
        self._bar_anim.stop()
        self._bar_anim.setStartValue(self._progress.value())
        self._bar_anim.setEndValue(target_val)
        self._bar_anim.start()

    def _fade_out_and_finish(self) -> None:
        self._fade_anim.stop()
        self._fade_anim.setStartValue(1.0)
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.finished.connect(self._on_faded_out)
        self._fade_anim.start()

    def _on_faded_out(self) -> None:
        self.close()
        self.finished.emit()
