"""Tokens de design e gerador QSS modular para Tema Claro e Tema Escuro (Vermelho PDF)."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication

from dv_pdf_suite.utils.settings import ThemeMode


@dataclass(frozen=True, slots=True)
class ThemePalette:
    """Tokens semânticos de cor da interface."""

    is_dark: bool
    bg: str
    surface: str
    surface_alt: str
    border: str
    border_strong: str
    text: str
    text_muted: str
    hover: str
    pressed: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    accent_ring: str
    danger: str
    danger_soft: str
    paper: str
    paper_border: str
    shadow: str


LIGHT_PALETTE = ThemePalette(
    is_dark=False,
    bg="#F6F7F9",
    surface="#FFFFFF",
    surface_alt="#F1F3F6",
    border="#E2E6ED",
    border_strong="#CBD2DE",
    text="#111827",
    text_muted="#6B7280",
    hover="#EEF1F6",
    pressed="#E2E7F0",
    accent="#E11D48",
    accent_hover="#BE123C",
    accent_pressed="#9F1239",
    accent_soft="#FCE7EC",
    accent_ring="rgba(225, 29, 72, 0.28)",
    danger="#DC2626",
    danger_soft="#FEE2E2",
    paper="#FFFFFF",
    paper_border="#E5E7EB",
    shadow="rgba(15, 23, 42, 0.08)",
)

DARK_PALETTE = ThemePalette(
    is_dark=True,
    bg="#111318",
    surface="#181B22",
    surface_alt="#20242E",
    border="#2B313E",
    border_strong="#3D4556",
    text="#F3F4F6",
    text_muted="#9CA3AF",
    hover="#252A36",
    pressed="#2E3544",
    accent="#E11D48",
    accent_hover="#F43F5E",
    accent_pressed="#BE123C",
    accent_soft="#3A1520",
    accent_ring="rgba(225, 29, 72, 0.42)",
    danger="#F87171",
    danger_soft="#3B181C",
    paper="#FFFFFF",
    paper_border="#374151",
    shadow="rgba(0, 0, 0, 0.42)",
)


def build_stylesheet(p: ThemePalette) -> str:
    """Compila a folha de estilos QSS limpa e moderna a partir dos tokens do tema."""
    return f"""
    QMainWindow, QDialog {{
        background-color: {p.bg};
        color: {p.text};
    }}

    QWidget {{
        color: {p.text};
        font-family: "Segoe UI Variable", "Segoe UI", "Inter", sans-serif;
        font-size: 13px;
    }}

    QFrame#TopBar {{
        background-color: {p.surface};
        border-bottom: 1px solid {p.border};
    }}

    QFrame#WindowShell {{
        background-color: {p.bg};
        border: 1px solid {p.border_strong};
    }}

    QFrame#WindowShell[windowMaximized="true"] {{
        border: none;
    }}

    QFrame#ModernDialogCard, QFrame#SplashCard {{
        background-color: {p.surface};
        border: 1px solid {p.border_strong};
        border-radius: 16px;
    }}

    QFrame#ToastCard {{
        background-color: {p.surface};
        border: 1px solid {p.border_strong};
        border-radius: 14px;
    }}

    QPushButton#WindowControlBtn {{
        background-color: transparent;
        border: none;
        border-radius: 7px;
        min-width: 34px;
        max-width: 34px;
        min-height: 28px;
        max-height: 28px;
    }}
    QPushButton#WindowControlBtn:hover {{
        background-color: {p.hover};
    }}
    QPushButton#WindowControlBtn:pressed {{
        background-color: {p.pressed};
    }}

    QPushButton#WindowCloseBtn {{
        background-color: transparent;
        border: none;
        border-radius: 7px;
        min-width: 34px;
        max-width: 34px;
        min-height: 28px;
        max-height: 28px;
    }}
    QPushButton#WindowCloseBtn:hover {{
        background-color: {p.accent};
    }}
    QPushButton#WindowCloseBtn:pressed {{
        background-color: {p.accent_pressed};
    }}

    QToolButton#GhostButton::menu-indicator {{
        subcontrol-position: right center;
        subcontrol-origin: padding;
        width: 10px;
        height: 10px;
        right: 4px;
    }}

    QFrame#SidebarPanel {{
        background-color: {p.surface};
        border-right: 1px solid {p.border};
    }}

    QFrame#SelectionBar {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}

    QFrame#StatusBarFrame {{
        background-color: {p.surface};
        border-top: 1px solid {p.border};
    }}

    QFrame#EmptyDropCard {{
        background-color: {p.surface};
        border: 2px dashed {p.border_strong};
        border-radius: 18px;
    }}

    QFrame#EmptyDropCard[dragActive="true"] {{
        border: 2px dashed {p.accent};
        background-color: {p.accent_soft};
    }}

    QFrame#FileCard {{
        background-color: {p.surface_alt};
        border: 1px solid {p.border};
        border-radius: 10px;
    }}

    QFrame#FileCard:hover {{
        border-color: {p.border_strong};
    }}

    QFrame#SeparatorV {{
        background-color: {p.border};
        max-width: 1px;
        min-width: 1px;
    }}

    QLabel#BrandTitle {{
        font-size: 15px;
        font-weight: 700;
        color: {p.text};
    }}

    QLabel#VersionBadge {{
        background-color: {p.accent_soft};
        color: {p.accent};
        font-size: 11px;
        font-weight: 700;
        padding: 2px 7px;
        border-radius: 6px;
    }}

    QPushButton#UpdatePillButton {{
        background-color: {p.accent_soft};
        color: {p.accent};
        border: 1px solid {p.accent};
        border-radius: 10px;
        padding: 2px 10px;
        font-size: 11px;
        font-weight: 700;
    }}
    QPushButton#UpdatePillButton:hover {{
        background-color: {p.accent};
        color: #FFFFFF;
    }}

    QLabel#SectionHeading {{
        font-size: 11px;
        font-weight: 700;
        color: {p.text_muted};
        letter-spacing: 0.5px;
    }}

    QLabel#MutedLabel {{
        color: {p.text_muted};
        font-size: 12px;
    }}

    QLabel#SelectionBadge {{
        background-color: {p.accent_soft};
        color: {p.accent};
        font-size: 12px;
        font-weight: 700;
        padding: 3px 10px;
        border-radius: 8px;
    }}

    QLabel#EmptyTitle {{
        font-size: 18px;
        font-weight: 700;
        color: {p.text};
    }}

    QLabel#EmptySubtitle {{
        font-size: 13px;
        color: {p.text_muted};
    }}

    QLabel#FormatPill {{
        background-color: {p.surface_alt};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 3px 8px;
        color: {p.text_muted};
        font-size: 11px;
        font-weight: 600;
    }}

    /* Botão Primário (Vermelho PDF) */
    QPushButton#PrimaryButton {{
        background-color: {p.accent};
        color: #FFFFFF;
        border: none;
        border-radius: 9px;
        padding: 7px 14px;
        font-weight: 600;
        font-size: 13px;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {p.accent_hover};
    }}
    QPushButton#PrimaryButton:pressed {{
        background-color: {p.accent_pressed};
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: {p.border};
        color: {p.text_muted};
    }}

    /* Botão Secundário / Contorno */
    QPushButton#SecondaryButton {{
        background-color: {p.surface_alt};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 9px;
        padding: 7px 13px;
        font-weight: 600;
    }}
    QPushButton#SecondaryButton:hover {{
        background-color: {p.hover};
        border-color: {p.border_strong};
    }}
    QPushButton#SecondaryButton:disabled {{
        color: {p.text_muted};
        border-color: {p.border};
    }}

    /* Botão Fantasma (Toolbar) */
    QPushButton#GhostButton, QToolButton#GhostButton {{
        background-color: transparent;
        color: {p.text};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 6px 10px;
        font-weight: 500;
    }}
    QPushButton#GhostButton:hover, QToolButton#GhostButton:hover {{
        background-color: {p.hover};
    }}
    QPushButton#GhostButton:pressed, QToolButton#GhostButton:pressed {{
        background-color: {p.pressed};
    }}
    QPushButton#GhostButton:disabled, QToolButton#GhostButton:disabled {{
        color: {p.text_muted};
    }}

    /* Botão de Perigo (Excluir) */
    QPushButton#DangerButton {{
        background-color: transparent;
        color: {p.danger};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 6px 10px;
        font-weight: 600;
    }}
    QPushButton#DangerButton:hover {{
        background-color: {p.danger_soft};
    }}

    /* Botão Apenas Ícone */
    QPushButton#IconButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 6px;
    }}
    QPushButton#IconButton:hover {{
        background-color: {p.hover};
    }}

    /* Lista / Grade de Miniaturas */
    QListView#ThumbnailGrid {{
        background-color: {p.bg};
        border: none;
        outline: none;
    }}

    /* Campos de Texto e Controles de Formulário */
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {p.surface_alt};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 6px 10px;
        selection-background-color: {p.accent};
        selection-color: #FFFFFF;
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 1.5px solid {p.accent};
    }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        color: {p.text_muted};
        background-color: {p.bg};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border_strong};
        border-radius: 8px;
        padding: 4px;
        selection-background-color: {p.accent_soft};
        selection-color: {p.accent};
        outline: none;
    }}

    QRadioButton, QCheckBox {{
        spacing: 8px;
        color: {p.text};
        font-weight: 500;
    }}
    QRadioButton:disabled, QCheckBox:disabled {{
        color: {p.text_muted};
    }}
    QRadioButton::indicator {{
        width: 15px;
        height: 15px;
        border-radius: 8px;
        border: 1.5px solid {p.border_strong};
        background-color: {p.surface};
    }}
    QRadioButton::indicator:hover {{
        border-color: {p.accent};
    }}
    QRadioButton::indicator:checked {{
        width: 8px;
        height: 8px;
        border-radius: 9px;
        border: 5px solid {p.accent};
        background-color: #FFFFFF;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 5px;
        border: 1.5px solid {p.border_strong};
        background-color: {p.surface};
    }}
    QCheckBox::indicator:hover {{
        border-color: {p.accent};
    }}
    QCheckBox::indicator:checked {{
        border: 1.5px solid {p.accent};
        background-color: {p.accent};
    }}

    QFrame#OptionCard {{
        background-color: {p.bg};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}

    QFrame#PreviewBanner {{
        background-color: {p.accent_soft};
        border: 1px solid {p.accent_ring};
        border-radius: 10px;
    }}
    QFrame#PreviewBanner[tone="error"] {{
        background-color: {p.danger_soft};
        border: 1px solid {p.danger};
    }}

    /* Slider de Zoom */
    QSlider::groove:horizontal {{
        height: 4px;
        background: {p.border_strong};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {p.accent};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: {p.accent};
        border: 2px solid {p.surface};
        width: 14px;
        height: 14px;
        margin: -6px 0;
        border-radius: 8px;
    }}
    QSlider::handle:horizontal:hover {{
        background: {p.accent_hover};
    }}

    /* Barra de Progresso */
    QProgressBar {{
        background-color: {p.surface_alt};
        border: 1px solid {p.border};
        border-radius: 6px;
        height: 10px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background-color: {p.accent};
        border-radius: 5px;
    }}

    /* Menus Contextuais */
    QMenu {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 6px;
    }}
    QMenu::item {{
        padding: 7px 16px;
        border-radius: 6px;
    }}
    QMenu::item:selected {{
        background-color: {p.hover};
    }}
    QMenu::separator {{
        height: 1px;
        background: {p.border};
        margin: 4px 8px;
    }}

    /* Scrollbars Minimalistas */
    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border_strong};
        border-radius: 5px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p.text_muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {p.border_strong};
        border-radius: 5px;
        min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {p.text_muted};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    /* Tooltips */
    QToolTip {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border_strong};
        border-radius: 6px;
        padding: 5px 8px;
        font-size: 12px;
    }}

    QScrollArea {{
        background: transparent;
        border: none;
    }}
    """


class ThemeManager(QObject):
    """Gerencia o tema ativo (Claro/Escuro/Auto-Windows) e notifica widgets interessados."""

    theme_changed = Signal(object)  # Emite ThemePalette

    def __init__(self, initial_mode: ThemeMode = ThemeMode.AUTO) -> None:
        super().__init__()
        self._mode = initial_mode
        self._palette = self._resolve_palette(initial_mode)

        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(self._on_system_scheme_changed)

    @property
    def mode(self) -> ThemeMode:
        return self._mode

    @property
    def palette(self) -> ThemePalette:
        return self._palette

    @property
    def is_dark(self) -> bool:
        return self._palette.is_dark

    @staticmethod
    def _detect_system_is_dark() -> bool:
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorScheme"):
            scheme = hints.colorScheme()
            if scheme == Qt.ColorScheme.Dark:
                return True
            if scheme == Qt.ColorScheme.Light:
                return False
        # Fallback pela luminosidade da janela padrão do sistema
        app = QApplication.instance()
        if isinstance(app, QApplication):
            bg = app.palette().color(QPalette.ColorRole.Window)
            return bg.lightness() < 128
        return False

    def _resolve_palette(self, mode: ThemeMode) -> ThemePalette:
        if mode == ThemeMode.DARK:
            return DARK_PALETTE
        if mode == ThemeMode.LIGHT:
            return LIGHT_PALETTE
        return DARK_PALETTE if self._detect_system_is_dark() else LIGHT_PALETTE

    def apply(self, mode: ThemeMode | None = None) -> None:
        """Aplica o tema especificado (ou reaplica o atual) na QApplication."""
        if mode is not None:
            self._mode = mode
        self._palette = self._resolve_palette(self._mode)

        app = QApplication.instance()
        if isinstance(app, QApplication):
            qpal = QPalette()
            qpal.setColor(QPalette.ColorRole.Window, QColor(self._palette.bg))
            qpal.setColor(QPalette.ColorRole.WindowText, QColor(self._palette.text))
            qpal.setColor(QPalette.ColorRole.Base, QColor(self._palette.surface))
            qpal.setColor(QPalette.ColorRole.AlternateBase, QColor(self._palette.surface_alt))
            qpal.setColor(QPalette.ColorRole.Text, QColor(self._palette.text))
            qpal.setColor(QPalette.ColorRole.Button, QColor(self._palette.surface))
            qpal.setColor(QPalette.ColorRole.ButtonText, QColor(self._palette.text))
            qpal.setColor(QPalette.ColorRole.Highlight, QColor(self._palette.accent))
            qpal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
            app.setPalette(qpal)
            app.setStyleSheet(build_stylesheet(self._palette))

        self.theme_changed.emit(self._palette)

    def toggle_light_dark(self) -> ThemeMode:
        """Alterna rapidamente entre Claro e Escuro com base no estado visual atual."""
        next_mode = ThemeMode.LIGHT if self._palette.is_dark else ThemeMode.DARK
        self.apply(next_mode)
        return next_mode

    def _on_system_scheme_changed(self, _scheme: object) -> None:
        if self._mode == ThemeMode.AUTO:
            self.apply(ThemeMode.AUTO)
