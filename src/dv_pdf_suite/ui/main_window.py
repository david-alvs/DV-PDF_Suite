"""Janela principal frameless moderna do DV-PDF Suite v2.0."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtCore import QByteArray, QEvent, QPoint, Qt, QTimer
from PySide6.QtGui import (
    QCloseEvent,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QKeySequence,
    QMouseEvent,
    QResizeEvent,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QSlider,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite import APP_NAME, __version__
from dv_pdf_suite.core.exceptions import (
    CorruptedPdfError,
    InvalidPasswordError,
    UnsupportedFileError,
)
from dv_pdf_suite.core.pdf_engine import (
    ExportOptions,
    ImageExportOptions,
    PdfEngine,
    SplitOptions,
)
from dv_pdf_suite.core.pdf_tools import (
    CompressionOptions,
    CompressionResult,
    PageNumberOptions,
    PdfMetadataUpdate,
    SecurityOptions,
    WatermarkOptions,
    apply_page_numbers_workspace,
    apply_watermark_workspace,
    compress_workspace,
    export_with_metadata,
    format_file_size,
    inspect_workspace_metadata,
    protect_workspace,
    unlock_workspace,
)
from dv_pdf_suite.models.document import PageItem
from dv_pdf_suite.models.workspace import DocumentWorkspace, parse_page_ranges
from dv_pdf_suite.ui.dialogs import (
    AboutDialog,
    CompressDialog,
    ExportImagesDialog,
    ExportProgressDialog,
    MetadataDialog,
    ModernAlertDialog,
    ModernTextInputDialog,
    PageNumberDialog,
    PasswordDialog,
    PreviewDialog,
    ProtectDialog,
    ShortcutsDialog,
    SplitDialog,
    UpdateDialog,
    WatermarkDialog,
    WhatsNewDialog,
)
from dv_pdf_suite.ui.icons.svg_icons import (
    make_app_logo_pixmap,
    make_app_window_icon,
    svg_icon,
)
from dv_pdf_suite.ui.themes.theme_manager import ThemeManager, ThemePalette
from dv_pdf_suite.ui.widgets import (
    EmptyStateWidget,
    FilesSidebar,
    SelectionActionBar,
    ThumbnailGridView,
    ToastNotification,
)
from dv_pdf_suite.utils.logger import get_logger
from dv_pdf_suite.utils.natural_sort import sort_explorer_batch
from dv_pdf_suite.utils.settings import AppSettings
from dv_pdf_suite.utils.updater import (
    UPDATE_CHECK_INTERVAL_SECONDS,
    UpdateCheckResult,
    UpdateInfo,
)
from dv_pdf_suite.utils.win32_file_dialog import open_files_in_selection_order
from dv_pdf_suite.utils.win32_window import (
    enable_frameless_aero_snap,
    handle_frameless_native_event,
    set_dwm_dark_mode,
)
from dv_pdf_suite.workers import (
    ExportImagesWorker,
    ExportWorker,
    ImportBatchResult,
    ImportWorker,
    PdfToolWorker,
    SplitWorker,
    ThumbnailManager,
    UpdateCheckWorker,
)

_log = get_logger("main_window")
_RESIZE_BORDER_PX = 6


class _FramelessTitleBar(QFrame):
    """Barra superior integrada com arrasto nativo da janela e duplo clique para maximizar."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self._window = window
        self._fallback_drag_pos: QPoint | None = None
        self.setObjectName("TopBar")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            child = self.childAt(event.position().toPoint())
            if not isinstance(child, (QPushButton, QToolButton)):
                handle = self._window.windowHandle()
                if handle is not None and handle.startSystemMove():
                    event.accept()
                    return
                self._fallback_drag_pos = (
                    event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
                )
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._fallback_drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._window.move(event.globalPosition().toPoint() - self._fallback_drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._fallback_drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            child = self.childAt(event.position().toPoint())
            if not isinstance(child, (QPushButton, QToolButton)):
                self._window.toggle_maximize_restore()
                event.accept()
                return
        super().mouseDoubleClickEvent(event)


class MainWindow(QMainWindow):
    """Janela principal frameless com moldura própria, reordenação ao vivo e Toast moderno."""

    def __init__(
        self,
        theme_manager: ThemeManager,
        settings: AppSettings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme = theme_manager
        self._settings = settings
        self._workspace = DocumentWorkspace()
        self._thumbnails = ThumbnailManager(max_memory_mb=180, parent=self)
        self._export_worker: (
            ExportWorker | SplitWorker | ExportImagesWorker | PdfToolWorker | None
        ) = None
        self._progress_dialog: ExportProgressDialog | None = None
        self._win32_snap_configured: bool = False
        self._toolbar_tier: int = 0
        self._available_update: UpdateInfo | None = None
        self._update_check_worker: UpdateCheckWorker | None = None
        self._manual_update_check: bool = False

        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
        )
        self.setWindowIcon(make_app_window_icon(self._theme.palette.accent))
        self.setMinimumSize(600, 460)
        self.resize(1220, 760)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._reset_status_message)

        self._build_ui()
        self._toast = ToastNotification(self._theme.palette, parent=self)
        self._setup_shortcuts()
        self._theme.theme_changed.connect(self._apply_theme)
        self._apply_theme(self._theme.palette)

        saved_geom = self._settings.window_geometry
        if saved_geom is not None:
            self.restoreGeometry(saved_geom)

        self._sync_ui()
        self._update_maximize_icon()

    def _build_ui(self) -> None:
        self._shell = QFrame()
        self._shell.setObjectName("WindowShell")
        self._shell.setProperty("windowMaximized", False)
        self._shell.setMouseTracking(True)
        self.setCentralWidget(self._shell)

        root = QVBoxLayout(self._shell)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Barra Superior Própria (Title Bar + Toolbar Integrada) ---
        root.addWidget(self._build_top_bar())

        # --- Corpo Principal (Empty State <-> Workspace com Miniaturas) ---
        self._stack = QStackedWidget()

        self._empty_state = EmptyStateWidget(self._theme.palette)
        self._empty_state.open_files_requested.connect(self.open_files_dialog)
        self._stack.addWidget(self._empty_state)

        workspace_page = QWidget(self._stack)
        ws_row = QHBoxLayout(workspace_page)
        ws_row.setContentsMargins(0, 0, 0, 0)
        ws_row.setSpacing(0)

        self._sidebar = FilesSidebar(self._theme.palette, parent=workspace_page)
        self._sidebar.remove_document_requested.connect(self._remove_document)
        self._sidebar.select_document_requested.connect(self._select_document_pages)
        self._sidebar.select_all_requested.connect(self._toggle_select_all)
        self._sidebar.clear_all_requested.connect(self._clear_workspace)
        ws_row.addWidget(self._sidebar)
        self._sidebar.setVisible(self._settings.sidebar_visible)

        right_col = QWidget()
        right_layout = QVBoxLayout(right_col)
        right_layout.setContentsMargins(16, 14, 16, 12)
        right_layout.setSpacing(10)

        self._selection_bar = SelectionActionBar(self._theme.palette)
        self._selection_bar.rotate_cw_requested.connect(lambda: self._rotate_selected(90))
        self._selection_bar.rotate_ccw_requested.connect(lambda: self._rotate_selected(-90))
        self._selection_bar.duplicate_requested.connect(self._duplicate_selected)
        self._selection_bar.extract_requested.connect(self._extract_selected)
        self._selection_bar.export_images_requested.connect(
            lambda: self.open_export_images_dialog(prefer_selected=True)
        )
        self._selection_bar.delete_requested.connect(self._delete_selected)
        self._selection_bar.clear_selection_requested.connect(self._clear_selection)
        right_layout.addWidget(self._selection_bar)

        self._grid = ThumbnailGridView(
            workspace=self._workspace,
            thumbnails=self._thumbnails,
            palette=self._theme.palette,
            initial_card_width=self._settings.thumbnail_size,
        )
        self._grid.selection_changed_rows.connect(self._on_selection_changed)
        self._grid.preview_requested.connect(self._open_preview)
        self._grid.rotate_requested.connect(self._rotate_rows)
        self._grid.duplicate_requested.connect(self._duplicate_rows)
        self._grid.delete_requested.connect(self._delete_rows)
        self._grid.extract_requested.connect(self._extract_rows)
        self._grid.export_images_requested.connect(
            lambda _rows: self.open_export_images_dialog(prefer_selected=True)
        )
        self._grid.insert_blank_requested.connect(self._insert_blank_page)
        self._grid.live_reorder_committed.connect(self._commit_live_reorder)
        self._grid.external_files_dropped.connect(self.import_files)
        self._grid.zoom_delta_requested.connect(self._nudge_zoom)
        right_layout.addWidget(self._grid, stretch=1)

        ws_row.addWidget(right_col, stretch=1)
        self._stack.addWidget(workspace_page)
        root.addWidget(self._stack, stretch=1)

        # --- Status Bar Inferior ---
        root.addWidget(self._build_status_bar())

    def _build_top_bar(self) -> QFrame:
        bar = _FramelessTitleBar(self)
        self._title_bar = bar
        layout = QHBoxLayout(bar)
        self._top_bar_layout = layout
        layout.setContentsMargins(12, 8, 8, 8)
        layout.setSpacing(8)

        # Botão recolher/expandir painel lateral
        self._sidebar_btn = QPushButton()
        self._sidebar_btn.setObjectName("IconButton")
        self._sidebar_btn.setFixedSize(34, 34)
        self._sidebar_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sidebar_btn.setAccessibleName("Alternar painel de arquivos")
        self._sidebar_btn.setToolTip("Mostrar ou ocultar painel de arquivos (Ctrl+B)")
        self._sidebar_btn.clicked.connect(self._toggle_sidebar)
        layout.addWidget(self._sidebar_btn)

        # Marca (Estilo D: DV-PDF negrito + Suite leve + badge v2.0)
        self._logo_lbl = QLabel()
        self._logo_lbl.setFixedSize(30, 30)
        layout.addWidget(self._logo_lbl)

        self._brand_lbl = QLabel()
        self._brand_lbl.setObjectName("BrandTitle")
        self._brand_lbl.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self._brand_lbl)

        self._ver_badge = QLabel(f"v{'.'.join(__version__.split('.')[:2])}")
        self._ver_badge.setObjectName("VersionBadge")
        layout.addWidget(self._ver_badge)

        layout.addSpacing(8)

        # Botão Adicionar Arquivos
        self._add_btn = QPushButton("Adicionar")
        self._add_btn.setObjectName("PrimaryButton")
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.setToolTip("Adicionar PDFs ou imagens (Ctrl+O)")
        self._add_btn.clicked.connect(self.open_files_dialog)
        layout.addWidget(self._add_btn)

        sep1 = QFrame()
        sep1.setObjectName("SeparatorV")
        sep1.setFixedHeight(22)
        layout.addWidget(sep1)

        # Desfazer / Refazer (ícones simétricos)
        self._undo_btn = QPushButton()
        self._undo_btn.setObjectName("IconButton")
        self._undo_btn.setFixedSize(34, 34)
        self._undo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._undo_btn.setAccessibleName("Desfazer")
        self._undo_btn.setToolTip("Desfazer última ação (Ctrl+Z)")
        self._undo_btn.clicked.connect(self.undo)
        layout.addWidget(self._undo_btn)

        self._redo_btn = QPushButton()
        self._redo_btn.setObjectName("IconButton")
        self._redo_btn.setFixedSize(34, 34)
        self._redo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._redo_btn.setAccessibleName("Refazer")
        self._redo_btn.setToolTip("Refazer (Ctrl+Y)")
        self._redo_btn.clicked.connect(self.redo)
        layout.addWidget(self._redo_btn)

        sep2 = QFrame()
        sep2.setObjectName("SeparatorV")
        sep2.setFixedHeight(22)
        layout.addWidget(sep2)

        # Seleção rápida
        self._select_menu_btn = QToolButton()
        self._select_menu_btn.setObjectName("GhostButton")
        self._select_menu_btn.setText("Selecionar  ")
        self._select_menu_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._select_menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._select_menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._select_menu_btn.setToolTip("Seleção rápida (Todas, Ímpares, Pares ou Intervalo)")
        self._select_menu = QMenu(self._select_menu_btn)
        self._select_menu_btn.setMenu(self._select_menu)
        layout.addWidget(self._select_menu_btn)

        # Dividir, Imagens e Menu de Ferramentas Avançadas (Fases 3 e 4)
        self._split_btn = QPushButton("Dividir")
        self._split_btn.setObjectName("GhostButton")
        self._split_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._split_btn.setToolTip("Dividir PDF em múltiplos arquivos (Ctrl+Shift+S)")
        self._split_btn.clicked.connect(self.open_split_dialog)
        layout.addWidget(self._split_btn)

        self._images_btn = QPushButton("Imagens")
        self._images_btn.setObjectName("GhostButton")
        self._images_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._images_btn.setToolTip("Exportar páginas como imagens PNG ou JPEG (Ctrl+E)")
        self._images_btn.clicked.connect(lambda: self.open_export_images_dialog(False))
        layout.addWidget(self._images_btn)

        self._tools_menu_btn = QToolButton()
        self._tools_menu_btn.setObjectName("GhostButton")
        self._tools_menu_btn.setText("Ferramentas  ")
        self._tools_menu_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._tools_menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._tools_menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tools_menu_btn.setToolTip(
            "Comprimir, Proteger AES-256, Desbloquear, Marca d'Água, Numeração e Metadados"
        )
        self._tools_menu = QMenu(self._tools_menu_btn)
        self._tools_menu_btn.setMenu(self._tools_menu)
        layout.addWidget(self._tools_menu_btn)

        layout.addStretch()

        # Sobre + Tema + Salvar PDF
        self._about_btn = QPushButton()
        self._about_btn.setObjectName("IconButton")
        self._about_btn.setFixedSize(34, 34)
        self._about_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._about_btn.setAccessibleName("Sobre e atalhos")
        self._about_btn.setToolTip("Sobre o DV-PDF Suite e atalhos (F1)")
        self._about_btn.clicked.connect(self._open_about)
        layout.addWidget(self._about_btn)

        self._theme_btn = QPushButton()
        self._theme_btn.setObjectName("IconButton")
        self._theme_btn.setFixedSize(34, 34)
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_btn.setAccessibleName("Alternar tema")
        self._theme_btn.setToolTip("Alternar entre Tema Claro e Tema Escuro")
        self._theme_btn.clicked.connect(self._toggle_theme)
        layout.addWidget(self._theme_btn)

        self._save_btn = QPushButton("Salvar PDF")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_btn.setToolTip("Salvar / Mesclar todas as páginas do workspace (Ctrl+S)")
        self._save_btn.clicked.connect(self.save_workspace_pdf)
        layout.addWidget(self._save_btn)

        sep3 = QFrame()
        sep3.setObjectName("SeparatorV")
        sep3.setFixedHeight(22)
        layout.addWidget(sep3)

        # Controles Próprios da Janela (Minimizar / Maximizar / Fechar)
        self._min_btn = QPushButton()
        self._min_btn.setObjectName("WindowControlBtn")
        self._min_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._min_btn.setAccessibleName("Minimizar janela")
        self._min_btn.setToolTip("Minimizar")
        self._min_btn.clicked.connect(self.showMinimized)
        layout.addWidget(self._min_btn)

        self._max_btn = QPushButton()
        self._max_btn.setObjectName("WindowControlBtn")
        self._max_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._max_btn.setAccessibleName("Maximizar ou restaurar janela")
        self._max_btn.setToolTip("Maximizar / Restaurar")
        self._max_btn.clicked.connect(self.toggle_maximize_restore)
        layout.addWidget(self._max_btn)

        self._close_btn = QPushButton()
        self._close_btn.setObjectName("WindowCloseBtn")
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setAccessibleName("Fechar aplicação")
        self._close_btn.setToolTip("Fechar")
        self._close_btn.clicked.connect(self.close)
        layout.addWidget(self._close_btn)

        return bar

    def _build_status_bar(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("StatusBarFrame")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 7, 16, 7)
        layout.setSpacing(10)

        self._count_lbl = QLabel("Nenhuma página carregada")
        self._count_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        layout.addWidget(self._count_lbl)

        sep = QLabel("·")
        sep.setObjectName("MutedLabel")
        layout.addWidget(sep)

        self._status_lbl = QLabel("Pronto (100% Offline)")
        self._status_lbl.setObjectName("MutedLabel")
        layout.addWidget(self._status_lbl, stretch=1)

        self._update_pill_btn = QPushButton()
        self._update_pill_btn.setObjectName("UpdatePillButton")
        self._update_pill_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_pill_btn.setToolTip("Clique para ver as novidades e baixar a nova versão")
        self._update_pill_btn.setVisible(False)
        self._update_pill_btn.clicked.connect(self._open_update_dialog)
        layout.addWidget(self._update_pill_btn)

        zoom_lbl = QLabel("Miniaturas")
        zoom_lbl.setObjectName("MutedLabel")
        layout.addWidget(zoom_lbl)

        self._zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self._zoom_slider.setRange(120, 260)
        self._zoom_slider.setValue(self._settings.thumbnail_size)
        self._zoom_slider.setFixedWidth(128)
        self._zoom_slider.setToolTip("Ajustar tamanho das miniaturas (Ctrl + Scroll)")
        self._zoom_slider.valueChanged.connect(self._on_zoom_changed)
        layout.addWidget(self._zoom_slider)

        return frame

    def _rebuild_select_menu(self, palette: ThemePalette) -> None:
        self._select_menu.clear()
        self._select_menu.addAction(
            svg_icon("check_square", palette.text, 15),
            "Selecionar todas (Ctrl+A)",
            self._select_all,
        )
        self._select_menu.addAction(
            "Selecionar páginas ímpares", lambda: self._select_parity(odd=True)
        )
        self._select_menu.addAction(
            "Selecionar páginas pares", lambda: self._select_parity(odd=False)
        )
        self._select_menu.addAction("Selecionar por intervalo...", self._select_by_range_dialog)
        self._select_menu.addSeparator()
        self._select_menu.addAction("Inverter seleção", self._invert_selection)
        self._select_menu.addAction("Limpar seleção (Esc)", self._clear_selection)

    def _rebuild_tools_menu(self, palette: ThemePalette) -> None:
        self._tools_menu.clear()
        self._tools_menu.addAction(
            svg_icon("minimize_2", palette.text, 15),
            "Comprimir e otimizar PDF...",
            self.open_compress_dialog,
        )
        self._tools_menu.addAction(
            svg_icon("lock", palette.text, 15),
            "Proteger com senha (AES-256)...",
            self.open_protect_dialog,
        )
        self._tools_menu.addAction(
            svg_icon("unlock", palette.text, 15),
            "Desbloquear PDF (remover senha)...",
            self.unlock_workspace_pdf,
        )
        self._tools_menu.addSeparator()
        self._tools_menu.addAction(
            svg_icon("droplet", palette.text, 15),
            "Aplicar marca d'água...",
            self.open_watermark_dialog,
        )
        self._tools_menu.addAction(
            svg_icon("hash", palette.text, 15),
            "Numerar páginas...",
            self.open_page_number_dialog,
        )
        self._tools_menu.addAction(
            svg_icon("tag", palette.text, 15),
            "Metadados e propriedades...",
            self.open_metadata_dialog,
        )
        self._tools_menu.addSeparator()
        self._tools_menu.addAction(
            svg_icon("file_plus", palette.text, 15),
            "Inserir página em branco A4",
            lambda: self._insert_blank_page(None),
        )
        self._reverse_action = self._tools_menu.addAction(
            svg_icon("arrows_reverse", palette.text, 15),
            "Inverter ordem das páginas",
            self._reverse_order,
        )
        self._reverse_action.setEnabled(self._workspace.page_count > 1)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence.StandardKey.Open, self, activated=self.open_files_dialog)
        QShortcut(QKeySequence.StandardKey.Save, self, activated=self.save_workspace_pdf)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=self.open_split_dialog)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self.open_export_images_dialog)
        QShortcut(QKeySequence.StandardKey.Undo, self, activated=self.undo)
        QShortcut(QKeySequence.StandardKey.Redo, self, activated=self.redo)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, activated=self.redo)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=lambda: self._rotate_selected(90))
        QShortcut(QKeySequence("Ctrl+Shift+R"), self, activated=lambda: self._rotate_selected(-90))
        QShortcut(
            QKeySequence("Ctrl+Shift+Right"), self, activated=lambda: self._rotate_selected(90)
        )
        QShortcut(
            QKeySequence("Ctrl+Shift+Left"), self, activated=lambda: self._rotate_selected(-90)
        )
        QShortcut(QKeySequence("Ctrl+Shift+Up"), self, activated=lambda: self._rotate_selected(180))
        QShortcut(
            QKeySequence("Ctrl+Shift+Down"), self, activated=lambda: self._rotate_selected(180)
        )
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self._duplicate_selected)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, activated=self._delete_selected)
        QShortcut(QKeySequence.StandardKey.SelectAll, self, activated=self._select_all)
        QShortcut(QKeySequence("Ctrl+I"), self, activated=self._invert_selection)
        QShortcut(QKeySequence("Ctrl+B"), self, activated=self._toggle_sidebar)
        QShortcut(QKeySequence("Ctrl++"), self, activated=lambda: self._nudge_zoom(18))
        QShortcut(QKeySequence("Ctrl+="), self, activated=lambda: self._nudge_zoom(18))
        QShortcut(QKeySequence("Ctrl+-"), self, activated=lambda: self._nudge_zoom(-18))
        QShortcut(QKeySequence("Ctrl+0"), self, activated=self._reset_zoom)
        QShortcut(QKeySequence(Qt.Key.Key_F1), self, activated=self._open_shortcuts)

    def _apply_theme(self, palette: ThemePalette) -> None:
        self._logo_lbl.setPixmap(make_app_logo_pixmap(palette.accent, size=30))
        self._brand_lbl.setText(
            f"<span style='font-weight:800; color:{palette.text};'>DV-PDF</span> "
            f"<span style='font-weight:400; color:{palette.text_muted};'>Suite</span>"
        )
        self._sidebar_btn.setIcon(svg_icon("sidebar", palette.text, size=17))
        self._add_btn.setIcon(svg_icon("plus", "#FFFFFF", size=15, stroke_width=2.4))
        self._undo_btn.setIcon(svg_icon("undo", palette.text, size=16))
        self._redo_btn.setIcon(svg_icon("redo", palette.text, size=16))
        self._select_menu_btn.setIcon(svg_icon("check_square", palette.text, size=15))
        self._split_btn.setIcon(svg_icon("scissors", palette.text, size=15))
        self._images_btn.setIcon(svg_icon("image", palette.text, size=15))
        self._tools_menu_btn.setIcon(svg_icon("sliders", palette.text, size=15))
        self._about_btn.setIcon(svg_icon("info", palette.text, size=17))
        self._theme_btn.setIcon(
            svg_icon("sun" if palette.is_dark else "moon", palette.text, size=17)
        )
        self._save_btn.setIcon(svg_icon("save", "#FFFFFF", size=15, stroke_width=2.1))
        self._min_btn.setIcon(svg_icon("win_minimize", palette.text_muted, size=14))
        self._close_btn.setIcon(svg_icon("x", palette.text_muted, size=14))
        self._update_pill_btn.setIcon(
            svg_icon("download", palette.accent, size=12, stroke_width=2.2)
        )
        self._update_maximize_icon()

        self._rebuild_select_menu(palette)
        self._rebuild_tools_menu(palette)
        self._empty_state.apply_theme(palette)
        self._sidebar.apply_theme(palette)
        self._selection_bar.apply_theme(palette)
        self._grid.apply_theme(palette)
        self._toast.apply_theme(palette)
        if self._win32_snap_configured:
            set_dwm_dark_mode(int(self.winId()), palette.is_dark)

    # --- Controles de Janela Frameless & Redimensionamento pelas Bordas ---
    def toggle_maximize_restore(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _update_maximize_icon(self) -> None:
        is_max = self.isMaximized()
        icon_name = "win_restore" if is_max else "win_maximize"
        self._max_btn.setIcon(svg_icon(icon_name, self._theme.palette.text_muted, size=13))
        self._shell.setProperty("windowMaximized", is_max)
        self._shell.style().unpolish(self._shell)
        self._shell.style().polish(self._shell)

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.WindowStateChange:
            self._update_maximize_icon()
        super().changeEvent(event)

    def showEvent(self, event: QEvent) -> None:
        super().showEvent(event)  # type: ignore[arg-type]
        if not self._win32_snap_configured:
            hwnd = int(self.winId())
            self._win32_snap_configured = enable_frameless_aero_snap(hwnd)
            if self._win32_snap_configured:
                set_dwm_dark_mode(hwnd, self._theme.palette.is_dark)
        self._update_maximize_icon()
        self._update_responsive_toolbar()

    def _is_title_bar_caption_point(self, lx: float, ly: float) -> bool:
        """Retorna True se a posição lógica estiver na área livre da barra superior."""
        if not hasattr(self, "_title_bar"):
            return False
        pt_win = QPoint(round(lx), round(ly))
        pt_bar = self._title_bar.mapFrom(self, pt_win)
        if not self._title_bar.rect().contains(pt_bar):
            return False
        child = self._title_bar.childAt(pt_bar)
        while child is not None and child is not self._title_bar:
            if isinstance(child, (QAbstractButton, QSlider)):
                return False
            child = child.parentWidget()
        return True

    def nativeEvent(self, eventType: QByteArray | bytes, message: int) -> tuple[bool, int]:
        raw_type = bytes(eventType) if isinstance(eventType, QByteArray) else eventType
        handled = handle_frameless_native_event(
            raw_type,
            message,
            dpr=float(self.devicePixelRatioF()),
            resize_border_px=_RESIZE_BORDER_PX,
            is_caption_point=self._is_title_bar_caption_point,
        )
        if handled is not None:
            return handled
        return super().nativeEvent(eventType, message)

    def _update_responsive_toolbar(self) -> None:
        """Adapta a barra superior para dividir a tela (Win+Setas) sem cortar botões."""
        if not hasattr(self, "_title_bar"):
            return
        w = self.width()
        tier = 2 if w < 860 else (1 if w < 1020 else 0)
        if tier == self._toolbar_tier:
            return
        self._toolbar_tier = tier

        self._ver_badge.setVisible(tier == 0)
        self._brand_lbl.setVisible(tier == 0)

        if tier == 2:
            self._top_bar_layout.setSpacing(4)
            self._add_btn.setText("")
            self._select_menu_btn.setText("")
            self._select_menu_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            self._split_btn.setText("")
            self._images_btn.setText("")
            self._tools_menu_btn.setText("")
            self._tools_menu_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            self._save_btn.setText("Salvar")
        else:
            self._top_bar_layout.setSpacing(6 if tier == 1 else 8)
            self._add_btn.setText("Adicionar")
            self._select_menu_btn.setText("Selecionar  ")
            self._select_menu_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self._split_btn.setText("Dividir")
            self._images_btn.setText("Imagens")
            self._tools_menu_btn.setText("Ferramentas  ")
            self._tools_menu_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self._save_btn.setText("Salvar PDF")

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if (
            hasattr(self, "_shell")
            and bool(self._shell.property("windowMaximized")) != self.isMaximized()
        ):
            self._update_maximize_icon()
        self._update_responsive_toolbar()
        if hasattr(self, "_toast"):
            self._toast.reposition()

    def _edges_at(self, pos: QPoint) -> Qt.Edge:
        if self.isMaximized():
            return Qt.Edge(0)
        edges = Qt.Edge(0)
        m = _RESIZE_BORDER_PX
        if pos.x() <= m:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= self.width() - m:
            edges |= Qt.Edge.RightEdge
        if pos.y() <= m:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= self.height() - m:
            edges |= Qt.Edge.BottomEdge
        return edges

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        edges = self._edges_at(event.position().toPoint())
        if edges in (
            Qt.Edge.LeftEdge | Qt.Edge.TopEdge,
            Qt.Edge.RightEdge | Qt.Edge.BottomEdge,
        ):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edges in (
            Qt.Edge.RightEdge | Qt.Edge.TopEdge,
            Qt.Edge.LeftEdge | Qt.Edge.BottomEdge,
        ):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif edges in (Qt.Edge.LeftEdge, Qt.Edge.RightEdge):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edges in (Qt.Edge.TopEdge, Qt.Edge.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            edges = self._edges_at(event.position().toPoint())
            if edges != Qt.Edge(0):
                handle = self.windowHandle()
                if handle is not None and handle.startSystemResize(edges):
                    event.accept()
                    return
        super().mousePressEvent(event)

    # --- Sincronização de Estado da UI ---
    def _sync_ui(self, select_rows: list[int] | None = None) -> None:
        has_pages = self._workspace.page_count > 0
        self._stack.setCurrentIndex(1 if has_pages else 0)
        self._grid.sync_workspace(select_rows=select_rows)

        docs = self._workspace.documents
        sidebar_items = [(d, self._workspace.page_count_for_document(d.id)) for d in docs]
        self._sidebar.update_documents(sidebar_items)

        self._undo_btn.setEnabled(self._workspace.can_undo)
        self._redo_btn.setEnabled(self._workspace.can_redo)
        self._save_btn.setEnabled(has_pages)
        self._split_btn.setEnabled(has_pages)
        self._images_btn.setEnabled(has_pages)
        self._tools_menu_btn.setEnabled(has_pages)
        self._select_menu_btn.setEnabled(has_pages)
        if hasattr(self, "_reverse_action"):
            self._reverse_action.setEnabled(self._workspace.page_count > 1)

        if has_pages:
            p_word = "página" if self._workspace.page_count == 1 else "páginas"
            d_word = "arquivo" if len(docs) == 1 else "arquivos"
            self._count_lbl.setText(f"{self._workspace.page_count} {p_word} · {len(docs)} {d_word}")
        else:
            self._count_lbl.setText("Nenhuma página carregada")
            self._selection_bar.set_selection_count(0)

    def _show_status(self, message: str, duration_ms: int = 3200) -> None:
        self._status_lbl.setText(message)
        self._toast_timer.start(duration_ms)

    def _reset_status_message(self) -> None:
        self._status_lbl.setText("Pronto (100% Offline)")

    # --- Importação de Arquivos (Botão, IPC e Drag & Drop) ---
    def open_files_dialog(self) -> None:
        files = open_files_in_selection_order(
            self,
            "Adicionar PDFs ou Imagens",
            self._settings.last_directory,
            [
                ("Documentos e Imagens", "*.pdf;*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tif;*.tiff"),
                ("Arquivos PDF", "*.pdf"),
                ("Imagens", "*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tif;*.tiff"),
            ],
        )
        if files:
            self._settings.last_directory = Path(files[0])
            self.import_files([Path(f) for f in files])

    def receive_external_files(self, paths: list[Path]) -> None:
        """Recebe arquivos enviados por outra instância (--same-instance) e foca a janela."""
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        if paths:
            self.import_files(paths)

    def import_files(self, paths: list[Path], insert_at: int | None = None) -> None:
        """Importa múltiplos PDFs/imagens em background com progresso real etapa a etapa."""
        clean_paths = [Path(p) for p in paths]
        if not clean_paths:
            return

        total = len(clean_paths)
        colors = [self._workspace.next_color() for _ in clean_paths]
        title = "Abrindo arquivo..." if total == 1 else f"Abrindo {total} arquivos..."

        progress_dlg = ExportProgressDialog(
            palette=self._theme.palette,
            title=title,
            initial_status=f"Preparando leitura de {total} arquivo(s)...",
            parent=self,
        )
        worker = ImportWorker(paths=clean_paths, colors=colors, parent=self)
        result_holder: list[ImportBatchResult] = []

        def _on_completed(result: ImportBatchResult) -> None:
            result_holder.append(result)
            progress_dlg.accept()

        progress_dlg.cancel_requested.connect(worker.cancel)
        worker.progress.connect(progress_dlg.update_progress)
        worker.completed.connect(_on_completed)

        worker.start()
        progress_dlg.exec()
        worker.wait()
        worker.deleteLater()
        progress_dlg.deleteLater()

        if not result_holder:
            return

        batch = result_holder[0]
        errors = list(batch.errors)
        added_pages_count = 0
        added_files_count = 0
        cursor = insert_at

        for doc in batch.documents:
            inserted = self._workspace.add_document(doc, insert_at=cursor)
            added_pages_count += len(inserted)
            added_files_count += 1
            if cursor is not None:
                cursor += len(inserted)

        # Solicita senha na thread da UI para eventuais PDFs criptografados
        for enc_path in batch.password_required:
            password: str | None = None
            err_msg: str | None = None
            while True:
                dlg = PasswordDialog(
                    enc_path.name,
                    palette=self._theme.palette,
                    error_message=err_msg,
                    parent=self,
                )
                if dlg.exec() != dlg.DialogCode.Accepted:
                    break
                password = dlg.password
                try:
                    doc = PdfEngine.inspect_file(
                        enc_path,
                        color_hex=self._workspace.next_color(),
                        password=password,
                    )
                    inserted = self._workspace.add_document(doc, insert_at=cursor)
                    added_pages_count += len(inserted)
                    added_files_count += 1
                    if cursor is not None:
                        cursor += len(inserted)
                    break
                except InvalidPasswordError:
                    err_msg = "Senha incorreta. Tente novamente."
                except (UnsupportedFileError, CorruptedPdfError, OSError) as exc:
                    errors.append(f"• {enc_path.name}: {exc}")
                    _log.warning("Erro ao importar '%s': %s", enc_path, exc)
                    break

        if added_pages_count > 0:
            self._sync_ui()
            p_word = "página" if added_pages_count == 1 else "páginas"
            f_word = "arquivo" if added_files_count == 1 else "arquivos"
            msg = f"{added_files_count} {f_word} carregado(s) ({added_pages_count} {p_word})."
            if batch.cancelled:
                msg = f"Abertura interrompida · {msg}"
            self._show_status(msg, duration_ms=4500)
        elif batch.cancelled:
            self._show_status("Abertura de arquivos cancelada.")

        if errors:
            ModernAlertDialog(
                title="Alguns arquivos não puderam ser abertos",
                message="Não foi possível importar os seguintes arquivos:\n\n" + "\n".join(errors),
                palette=self._theme.palette,
                tone="warning",
                confirm_text="Entendi",
                parent=self,
            ).exec()

    # --- Operações sobre Páginas ---
    def _on_selection_changed(self, rows: list[int]) -> None:
        self._selection_bar.set_selection_count(len(rows))

    def _select_all(self) -> None:
        if self._workspace.page_count > 0:
            self._grid.select_rows(list(range(self._workspace.page_count)))

    def _toggle_select_all(self) -> None:
        if len(self._grid.selected_rows()) == self._workspace.page_count:
            self._grid.clearSelection()
        else:
            self._select_all()

    def _clear_selection(self) -> None:
        self._grid.clearSelection()

    def _select_parity(self, odd: bool) -> None:
        rows = [i for i in range(self._workspace.page_count) if ((i + 1) % 2 == 1) == odd]
        self._grid.select_rows(rows)
        label = "ímpares" if odd else "pares"
        self._show_status(f"{len(rows)} página(s) {label} selecionada(s).")

    def _select_by_range_dialog(self) -> None:
        total = self._workspace.page_count
        if total == 0:
            return
        dlg = ModernTextInputDialog(
            title="Selecionar por intervalo",
            label=f"Informe as páginas ou intervalos (1 a {total}):",
            placeholder="Ex.: 1-3, 5, 8-10",
            palette=self._theme.palette,
            confirm_text="Selecionar",
            parent=self,
        )
        if dlg.exec() != dlg.DialogCode.Accepted or not dlg.text_value:
            return
        try:
            rows = parse_page_ranges(dlg.text_value, total)
        except ValueError as exc:
            self._toast.show_toast(
                title="Intervalo inválido",
                message=str(exc),
                tone="warning",
                duration_ms=4200,
            )
            return
        self._grid.select_rows(rows)
        self._show_status(f"{len(rows)} página(s) selecionada(s).")

    def _invert_selection(self) -> None:
        current = set(self._grid.selected_rows())
        inverted = [i for i in range(self._workspace.page_count) if i not in current]
        self._grid.select_rows(inverted)

    def _select_document_pages(self, doc_id: str) -> None:
        rows = [i for i, p in enumerate(self._workspace.pages) if p.source_id == doc_id]
        self._grid.select_rows(rows)

    def _rotate_selected(self, delta: int) -> None:
        self._rotate_rows(self._grid.selected_rows(), delta)

    def _rotate_rows(self, rows: list[int], delta: int) -> None:
        if not rows:
            return
        count = self._workspace.rotate_pages(rows, delta)
        if count:
            self._sync_ui(select_rows=rows)
            self._show_status(f"{count} página(s) girada(s) em {delta:+d}°.")

    def _duplicate_selected(self) -> None:
        self._duplicate_rows(self._grid.selected_rows())

    def _duplicate_rows(self, rows: list[int]) -> None:
        if not rows:
            return
        new_rows = self._workspace.duplicate_pages(rows)
        if new_rows:
            self._sync_ui(select_rows=new_rows)
            self._show_status(f"{len(new_rows)} página(s) duplicada(s).")

    def _delete_selected(self) -> None:
        self._delete_rows(self._grid.selected_rows())

    def _delete_rows(self, rows: list[int]) -> None:
        if not rows:
            return
        removed = self._workspace.remove_pages(rows)
        if removed:
            self._sync_ui()
            self._show_status(f"{removed} página(s) removida(s) · Ctrl+Z para desfazer.")

    def _remove_document(self, doc_id: str) -> None:
        doc = self._workspace.get_document(doc_id)
        removed = self._workspace.remove_document_pages(doc_id)
        if removed:
            if doc is not None:
                PdfEngine.release_cached_handles(doc.path)
            self._sync_ui()
            self._show_status(f"{removed} página(s) do arquivo removida(s).")

    def _commit_live_reorder(self, new_pages: list[PageItem], selected_rows: list[int]) -> None:
        changed = self._workspace.apply_reordered_pages(new_pages)
        self._sync_ui(select_rows=selected_rows)
        if changed:
            self._show_status("Ordem das páginas atualizada.")

    def _insert_blank_page(self, insert_at: int | None) -> None:
        self._workspace.insert_blank_page(insert_at=insert_at)
        new_idx = (
            self._workspace.page_count - 1
            if insert_at is None
            else min(insert_at, self._workspace.page_count - 1)
        )
        self._sync_ui(select_rows=[new_idx])
        self._show_status("Página em branco A4 inserida.")

    def _reverse_order(self) -> None:
        if self._workspace.reverse_order():
            self._sync_ui()
            self._show_status("Ordem das páginas invertida.")

    def _clear_workspace(self) -> None:
        if self._workspace.page_count == 0:
            return
        dlg = ModernAlertDialog(
            title="Limpar área de trabalho",
            message=(
                "Deseja remover todas as páginas da área de trabalho?\n\n"
                "Os arquivos originais no seu computador não serão alterados."
            ),
            palette=self._theme.palette,
            tone="warning",
            confirm_text="Sim, limpar",
            cancel_text="Cancelar",
            destructive=True,
            parent=self,
        )
        if dlg.exec() == dlg.DialogCode.Accepted and self._workspace.clear():
            self._sync_ui()
            self._show_status("Área de trabalho limpa · Ctrl+Z para desfazer.")

    def undo(self) -> None:
        desc = self._workspace.undo()
        if desc is not None:
            self._sync_ui()
            self._show_status(f"Desfeito: {desc}")

    def redo(self) -> None:
        desc = self._workspace.redo()
        if desc is not None:
            self._sync_ui()
            self._show_status(f"Refeito: {desc}")

    # --- Preview Rápido ---
    def _open_preview(self, row: int) -> None:
        if not (0 <= row < self._workspace.page_count):
            return
        dlg = PreviewDialog(self._workspace, row, self._theme.palette, parent=self)
        dlg.rotate_page_requested.connect(lambda idx, deg: self._rotate_rows([idx], deg))
        dlg.exec()

    # --- Exportação / Mesclagem / Extração Atômica ---
    def save_workspace_pdf(self) -> None:
        if self._workspace.page_count == 0:
            return
        self._start_export(
            pages=self._workspace.pages,
            dialog_title="Salvar PDF",
            default_name="documento_final.pdf",
            mark_saved=True,
        )

    def _extract_selected(self) -> None:
        self._extract_rows(self._grid.selected_rows())

    def _extract_rows(self, rows: list[int]) -> None:
        if not rows:
            return
        all_pages = self._workspace.pages
        subset = [all_pages[i] for i in rows if 0 <= i < len(all_pages)]
        if not subset:
            return
        self._start_export(
            pages=subset,
            dialog_title="Extrair Páginas Selecionadas",
            default_name="paginas_extraidas.pdf",
            mark_saved=False,
        )

    def _start_export(
        self,
        pages: list[PageItem],
        dialog_title: str,
        default_name: str,
        mark_saved: bool,
    ) -> None:
        suggested = str(Path(self._settings.last_directory) / default_name)
        chosen, _ = QFileDialog.getSaveFileName(
            self,
            dialog_title,
            suggested,
            "Arquivo PDF (*.pdf)",
        )
        if not chosen.strip():
            return

        dest_path = PdfEngine.ensure_pdf_extension(chosen).resolve()
        self._settings.last_directory = dest_path.parent

        open_paths = {d.path.resolve() for d in self._workspace.documents}
        if dest_path in open_paths:
            dlg = ModernAlertDialog(
                title="Substituir arquivo original?",
                message=(
                    f"O arquivo de destino '{dest_path.name}' está aberto nesta sessão.\n\n"
                    "Deseja realmente substituí-lo com gravação segura?"
                ),
                palette=self._theme.palette,
                tone="warning",
                confirm_text="Sim, substituir",
                cancel_text="Cancelar",
                parent=self,
            )
            if dlg.exec() != dlg.DialogCode.Accepted:
                return

        self._progress_dialog = ExportProgressDialog(
            palette=self._theme.palette,
            title=dialog_title,
            parent=self,
        )
        self._export_worker = ExportWorker(
            pages=pages,
            documents=self._workspace.all_registered_documents,
            output_path=dest_path,
            options=ExportOptions(create_bookmarks=True),
            parent=self,
        )
        self._progress_dialog.cancel_requested.connect(self._export_worker.cancel)
        self._export_worker.progress.connect(self._progress_dialog.update_progress)
        self._export_worker.succeeded.connect(
            lambda saved_path: self._on_export_succeeded(saved_path, mark_saved)
        )
        self._export_worker.cancelled.connect(self._on_export_cancelled)
        self._export_worker.failed.connect(
            lambda msg: self._on_export_failed(msg, title="Erro ao salvar PDF")
        )
        self._export_worker.finished.connect(self._cleanup_export_worker)

        self._export_worker.start()
        self._progress_dialog.exec()

    def _on_export_succeeded(self, saved_path: Path, mark_saved: bool) -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.accept()
        if mark_saved:
            self._workspace.mark_saved()
        self._show_status(f"Salvo com sucesso: {saved_path.name}", duration_ms=5000)

        self._toast.show_toast(
            title="PDF salvo com sucesso!",
            message=str(saved_path),
            tone="success",
            action_label="Abrir pasta",
            action_icon="folder_open",
            action_callback=lambda p=saved_path: self._reveal_in_explorer(p),
            duration_ms=7000,
        )

    def _on_export_cancelled(self) -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.reject()
        self._toast.show_toast(
            title="Exportação cancelada",
            message="Nenhum arquivo foi alterado.",
            tone="info",
            duration_ms=3500,
        )

    def _on_export_failed(self, error_msg: str, title: str = "Erro na exportação") -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.reject()
        ModernAlertDialog(
            title=title,
            message=f"Não foi possível concluir a operação:\n\n{error_msg}",
            palette=self._theme.palette,
            tone="error",
            confirm_text="Fechar",
            parent=self,
        ).exec()

    def _cleanup_export_worker(self) -> None:
        if self._export_worker is not None:
            self._export_worker.deleteLater()
            self._export_worker = None
        if self._progress_dialog is not None:
            self._progress_dialog.deleteLater()
            self._progress_dialog = None

    # --- Dividir PDF & Exportar Páginas como Imagens (Fase 3) ---
    def _default_output_prefix(self, fallback: str) -> str:
        docs = self._workspace.documents
        if docs:
            return PdfEngine.sanitize_filename_prefix(docs[0].path.stem, fallback)
        return fallback

    def open_split_dialog(self) -> None:
        """Abre o diálogo moderno para dividir o workspace em múltiplos arquivos PDF."""
        if self._workspace.page_count == 0:
            return

        dlg = SplitDialog(
            total_pages=self._workspace.page_count,
            initial_dir=self._settings.last_directory,
            default_prefix=self._default_output_prefix("documento"),
            palette=self._theme.palette,
            parent=self,
        )
        if dlg.exec() != dlg.DialogCode.Accepted:
            return

        out_dir = dlg.output_dir
        self._settings.last_directory = out_dir
        self._start_split(output_dir=out_dir, options=dlg.split_options)

    def _start_split(self, output_dir: Path, options: SplitOptions) -> None:
        self._progress_dialog = ExportProgressDialog(
            palette=self._theme.palette,
            title="Dividindo PDF...",
            initial_status="Preparando divisão dos arquivos...",
            parent=self,
        )
        self._export_worker = SplitWorker(
            pages=self._workspace.pages,
            documents=self._workspace.all_registered_documents,
            output_dir=output_dir,
            options=options,
            parent=self,
        )
        self._progress_dialog.cancel_requested.connect(self._export_worker.cancel)
        self._export_worker.progress.connect(self._progress_dialog.update_progress)
        self._export_worker.succeeded.connect(
            lambda files: self._on_batch_export_succeeded(
                files=files,
                output_dir=output_dir,
                title="PDF dividido com sucesso!",
                unit_singular="arquivo PDF gerado",
                unit_plural="arquivos PDF gerados",
            )
        )
        self._export_worker.cancelled.connect(self._on_export_cancelled)
        self._export_worker.failed.connect(
            lambda msg: self._on_export_failed(msg, title="Erro ao dividir PDF")
        )
        self._export_worker.finished.connect(self._cleanup_export_worker)

        self._export_worker.start()
        self._progress_dialog.exec()

    def open_export_images_dialog(self, prefer_selected: bool = False) -> None:
        """Abre o diálogo moderno para exportar páginas como PNG ou JPEG."""
        if self._workspace.page_count == 0:
            return

        selected_rows = self._grid.selected_rows()
        dlg = ExportImagesDialog(
            total_pages=self._workspace.page_count,
            selected_count=len(selected_rows),
            initial_dir=self._settings.last_directory,
            default_prefix=self._default_output_prefix("pagina"),
            palette=self._theme.palette,
            prefer_selected=prefer_selected,
            parent=self,
        )
        if dlg.exec() != dlg.DialogCode.Accepted:
            return

        out_dir = dlg.output_dir
        self._settings.last_directory = out_dir

        all_pages = self._workspace.pages
        if dlg.use_selected_only:
            target_pages = [all_pages[i] for i in selected_rows if 0 <= i < len(all_pages)]
        else:
            target_pages = all_pages

        if not target_pages:
            return

        self._start_export_images(
            pages=target_pages,
            output_dir=out_dir,
            options=dlg.image_options,
        )

    def _start_export_images(
        self,
        pages: list[PageItem],
        output_dir: Path,
        options: ImageExportOptions,
    ) -> None:
        self._progress_dialog = ExportProgressDialog(
            palette=self._theme.palette,
            title="Exportando Imagens...",
            initial_status="Preparando renderização das páginas...",
            parent=self,
        )
        self._export_worker = ExportImagesWorker(
            pages=pages,
            documents=self._workspace.all_registered_documents,
            output_dir=output_dir,
            options=options,
            parent=self,
        )
        self._progress_dialog.cancel_requested.connect(self._export_worker.cancel)
        self._export_worker.progress.connect(self._progress_dialog.update_progress)
        self._export_worker.succeeded.connect(
            lambda files: self._on_batch_export_succeeded(
                files=files,
                output_dir=output_dir,
                title="Imagens exportadas com sucesso!",
                unit_singular="imagem exportada",
                unit_plural="imagens exportadas",
            )
        )
        self._export_worker.cancelled.connect(self._on_export_cancelled)
        self._export_worker.failed.connect(
            lambda msg: self._on_export_failed(msg, title="Erro ao exportar imagens")
        )
        self._export_worker.finished.connect(self._cleanup_export_worker)

        self._export_worker.start()
        self._progress_dialog.exec()

    def _on_batch_export_succeeded(
        self,
        files: list[Path],
        output_dir: Path,
        title: str,
        unit_singular: str,
        unit_plural: str,
    ) -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.accept()

        self._settings.last_directory = output_dir
        count = len(files)
        unit = unit_singular if count == 1 else unit_plural
        self._show_status(f"{count} {unit} em {output_dir.name}", duration_ms=5000)

        reveal_target = files[0] if files else output_dir
        self._toast.show_toast(
            title=title,
            message=f"{count} {unit} em:\n{output_dir}",
            tone="success",
            action_label="Abrir pasta",
            action_icon="folder_open",
            action_callback=lambda p=reveal_target: self._reveal_in_explorer(p),
            duration_ms=7000,
        )

    # --- Ferramentas Avançadas: Compressão, Segurança, Marca d'Água, Numeração, Metadados ---
    def _prompt_save_pdf_destination(self, dialog_title: str, default_name: str) -> Path | None:
        suggested = str(Path(self._settings.last_directory) / default_name)
        chosen, _ = QFileDialog.getSaveFileName(
            self,
            dialog_title,
            suggested,
            "Arquivo PDF (*.pdf)",
        )
        if not chosen.strip():
            return None

        dest_path = PdfEngine.ensure_pdf_extension(chosen).resolve()
        self._settings.last_directory = dest_path.parent

        open_paths = {d.path.resolve() for d in self._workspace.documents}
        if dest_path in open_paths:
            dlg = ModernAlertDialog(
                title="Substituir arquivo original?",
                message=(
                    f"O arquivo de destino '{dest_path.name}' está aberto nesta sessão.\n\n"
                    "Deseja realmente substituí-lo com gravação segura?"
                ),
                palette=self._theme.palette,
                tone="warning",
                confirm_text="Sim, substituir",
                cancel_text="Cancelar",
                parent=self,
            )
            if dlg.exec() != dlg.DialogCode.Accepted:
                return None

        return dest_path

    def _run_tool_worker(
        self,
        *,
        progress_title: str,
        initial_status: str,
        error_title: str,
        task: object,
        on_success: object,
    ) -> None:
        self._progress_dialog = ExportProgressDialog(
            palette=self._theme.palette,
            title=progress_title,
            initial_status=initial_status,
            parent=self,
        )
        self._export_worker = PdfToolWorker(task=task, parent=self)  # type: ignore[arg-type]
        self._progress_dialog.cancel_requested.connect(self._export_worker.cancel)
        self._export_worker.progress.connect(self._progress_dialog.update_progress)
        self._export_worker.succeeded.connect(on_success)  # type: ignore[arg-type]
        self._export_worker.cancelled.connect(self._on_export_cancelled)
        self._export_worker.failed.connect(
            lambda msg: self._on_export_failed(msg, title=error_title)
        )
        self._export_worker.finished.connect(self._cleanup_export_worker)

        self._export_worker.start()
        self._progress_dialog.exec()

    def open_compress_dialog(self) -> None:
        if self._workspace.page_count == 0:
            return
        total_size = sum(d.file_size_bytes for d in self._workspace.documents)
        dlg = CompressDialog(
            total_pages=self._workspace.page_count,
            total_size_bytes=total_size,
            palette=self._theme.palette,
            parent=self,
        )
        if dlg.exec() != dlg.DialogCode.Accepted:
            return

        prefix = self._default_output_prefix("documento")
        dest = self._prompt_save_pdf_destination(
            "Salvar PDF Comprimido", f"{prefix}_comprimido.pdf"
        )
        if dest is None:
            return
        self._start_compress(dest, dlg.compression_options)

    def _start_compress(self, dest_path: Path, options: CompressionOptions) -> None:
        pages = self._workspace.pages
        docs = self._workspace.all_registered_documents

        def _on_done(result: CompressionResult) -> None:
            if self._progress_dialog is not None:
                self._progress_dialog.accept()
            before = format_file_size(result.original_bytes)
            after = format_file_size(result.compressed_bytes)
            pct = result.saved_percent
            summary = (
                f"{before} → {after} ({pct:.1f}% menor)"
                if pct >= 0.1
                else f"Tamanho final: {after}"
            )
            self._show_status(f"PDF comprimido: {summary}", duration_ms=6000)
            self._toast.show_toast(
                title="PDF comprimido com sucesso!",
                message=f"{summary}\n{result.output_path}",
                tone="success",
                action_label="Abrir pasta",
                action_icon="folder_open",
                action_callback=lambda p=result.output_path: self._reveal_in_explorer(p),
                duration_ms=8000,
            )

        self._run_tool_worker(
            progress_title="Comprimindo PDF...",
            initial_status="Analisando páginas e imagens...",
            error_title="Erro ao comprimir PDF",
            task=lambda cb, cancel: compress_workspace(
                pages=pages,
                documents=docs,
                output_path=dest_path,
                options=options,
                progress_cb=cb,
                is_cancelled=cancel,
            ),
            on_success=_on_done,
        )

    def open_protect_dialog(self) -> None:
        if self._workspace.page_count == 0:
            return
        dlg = ProtectDialog(palette=self._theme.palette, parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return

        prefix = self._default_output_prefix("documento")
        dest = self._prompt_save_pdf_destination("Salvar PDF Protegido", f"{prefix}_protegido.pdf")
        if dest is None:
            return
        self._start_protect(dest, dlg.security_options)

    def _start_protect(self, dest_path: Path, options: SecurityOptions) -> None:
        pages = self._workspace.pages
        docs = self._workspace.all_registered_documents

        def _on_done(saved_path: Path) -> None:
            if self._progress_dialog is not None:
                self._progress_dialog.accept()
            self._show_status(f"PDF protegido (AES-256): {saved_path.name}", duration_ms=5500)
            self._toast.show_toast(
                title="PDF protegido com AES-256!",
                message=str(saved_path),
                tone="success",
                action_label="Abrir pasta",
                action_icon="folder_open",
                action_callback=lambda p=saved_path: self._reveal_in_explorer(p),
                duration_ms=7000,
            )

        self._run_tool_worker(
            progress_title="Protegendo PDF (AES-256)...",
            initial_status="Aplicando criptografia AES-256...",
            error_title="Erro ao proteger PDF",
            task=lambda cb, cancel: protect_workspace(
                pages=pages,
                documents=docs,
                output_path=dest_path,
                options=options,
                progress_cb=cb,
                is_cancelled=cancel,
            ),
            on_success=_on_done,
        )

    def unlock_workspace_pdf(self) -> None:
        if self._workspace.page_count == 0:
            return
        prefix = self._default_output_prefix("documento")
        dest = self._prompt_save_pdf_destination(
            "Salvar PDF Desbloqueado (Sem Senha)", f"{prefix}_desbloqueado.pdf"
        )
        if dest is None:
            return
        self._start_unlock(dest)

    def _start_unlock(self, dest_path: Path) -> None:
        pages = self._workspace.pages
        docs = self._workspace.all_registered_documents

        def _on_done(saved_path: Path) -> None:
            if self._progress_dialog is not None:
                self._progress_dialog.accept()
            self._show_status(f"PDF desbloqueado: {saved_path.name}", duration_ms=5500)
            self._toast.show_toast(
                title="PDF desbloqueado com sucesso!",
                message=f"Proteção removida em:\n{saved_path}",
                tone="success",
                action_label="Abrir pasta",
                action_icon="folder_open",
                action_callback=lambda p=saved_path: self._reveal_in_explorer(p),
                duration_ms=7000,
            )

        self._run_tool_worker(
            progress_title="Desbloqueando PDF...",
            initial_status="Removendo criptografia e restrições...",
            error_title="Erro ao desbloquear PDF",
            task=lambda cb, cancel: unlock_workspace(
                pages=pages,
                documents=docs,
                output_path=dest_path,
                progress_cb=cb,
                is_cancelled=cancel,
            ),
            on_success=_on_done,
        )

    def open_watermark_dialog(self) -> None:
        if self._workspace.page_count == 0:
            return
        pages = self._workspace.pages
        dlg = WatermarkDialog(
            preview_page=pages[0],
            documents=self._workspace.all_registered_documents,
            total_pages=len(pages),
            selected_rows=self._grid.selected_rows(),
            palette=self._theme.palette,
            parent=self,
        )
        if dlg.exec() != dlg.DialogCode.Accepted:
            return

        prefix = self._default_output_prefix("documento")
        dest = self._prompt_save_pdf_destination(
            "Salvar PDF com Marca d'Água", f"{prefix}_marca_dagua.pdf"
        )
        if dest is None:
            return
        self._start_watermark(dest, dlg.watermark_options)

    def _start_watermark(self, dest_path: Path, options: WatermarkOptions) -> None:
        pages = self._workspace.pages
        docs = self._workspace.all_registered_documents

        def _on_done(saved_path: Path) -> None:
            if self._progress_dialog is not None:
                self._progress_dialog.accept()
            self._show_status(f"Marca d'água aplicada: {saved_path.name}", duration_ms=5500)
            self._toast.show_toast(
                title="Marca d'água aplicada com sucesso!",
                message=str(saved_path),
                tone="success",
                action_label="Abrir pasta",
                action_icon="folder_open",
                action_callback=lambda p=saved_path: self._reveal_in_explorer(p),
                duration_ms=7000,
            )

        self._run_tool_worker(
            progress_title="Aplicando Marca d'Água...",
            initial_status="Inserindo marca d'água nas páginas...",
            error_title="Erro ao aplicar marca d'água",
            task=lambda cb, cancel: apply_watermark_workspace(
                pages=pages,
                documents=docs,
                output_path=dest_path,
                options=options,
                progress_cb=cb,
                is_cancelled=cancel,
            ),
            on_success=_on_done,
        )

    def open_page_number_dialog(self) -> None:
        if self._workspace.page_count == 0:
            return
        pages = self._workspace.pages
        dlg = PageNumberDialog(
            preview_page=pages[0],
            documents=self._workspace.all_registered_documents,
            total_pages=len(pages),
            palette=self._theme.palette,
            parent=self,
        )
        if dlg.exec() != dlg.DialogCode.Accepted:
            return

        prefix = self._default_output_prefix("documento")
        dest = self._prompt_save_pdf_destination("Salvar PDF Numerado", f"{prefix}_numerado.pdf")
        if dest is None:
            return
        self._start_page_numbers(dest, dlg.page_number_options)

    def _start_page_numbers(self, dest_path: Path, options: PageNumberOptions) -> None:
        pages = self._workspace.pages
        docs = self._workspace.all_registered_documents

        def _on_done(saved_path: Path) -> None:
            if self._progress_dialog is not None:
                self._progress_dialog.accept()
            self._show_status(f"Páginas numeradas: {saved_path.name}", duration_ms=5500)
            self._toast.show_toast(
                title="Páginas numeradas com sucesso!",
                message=str(saved_path),
                tone="success",
                action_label="Abrir pasta",
                action_icon="folder_open",
                action_callback=lambda p=saved_path: self._reveal_in_explorer(p),
                duration_ms=7000,
            )

        self._run_tool_worker(
            progress_title="Numerando Páginas...",
            initial_status="Inserindo numeração nas páginas...",
            error_title="Erro ao numerar páginas",
            task=lambda cb, cancel: apply_page_numbers_workspace(
                pages=pages,
                documents=docs,
                output_path=dest_path,
                options=options,
                progress_cb=cb,
                is_cancelled=cancel,
            ),
            on_success=_on_done,
        )

    def open_metadata_dialog(self) -> None:
        if self._workspace.page_count == 0:
            return
        info = inspect_workspace_metadata(self._workspace.pages, self._workspace.documents)
        dlg = MetadataDialog(info=info, palette=self._theme.palette, parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return

        prefix = self._default_output_prefix("documento")
        suffix = "sem_metadados" if dlg.metadata_update.clear_all else "metadados"
        dest = self._prompt_save_pdf_destination(
            "Salvar PDF com Metadados Atualizados", f"{prefix}_{suffix}.pdf"
        )
        if dest is None:
            return
        self._start_metadata_export(dest, dlg.metadata_update)

    def _start_metadata_export(self, dest_path: Path, update: PdfMetadataUpdate) -> None:
        pages = self._workspace.pages
        docs = self._workspace.all_registered_documents

        def _on_done(saved_path: Path) -> None:
            if self._progress_dialog is not None:
                self._progress_dialog.accept()
            title = (
                "Metadados limpos com sucesso!"
                if update.clear_all
                else "Metadados atualizados com sucesso!"
            )
            self._show_status(f"{title} ({saved_path.name})", duration_ms=5500)
            self._toast.show_toast(
                title=title,
                message=str(saved_path),
                tone="success",
                action_label="Abrir pasta",
                action_icon="folder_open",
                action_callback=lambda p=saved_path: self._reveal_in_explorer(p),
                duration_ms=7000,
            )

        self._run_tool_worker(
            progress_title="Atualizando Metadados...",
            initial_status="Gravando propriedades do documento...",
            error_title="Erro ao atualizar metadados",
            task=lambda cb, cancel: export_with_metadata(
                pages=pages,
                documents=docs,
                output_path=dest_path,
                update=update,
                progress_cb=cb,
                is_cancelled=cancel,
            ),
            on_success=_on_done,
        )

    @staticmethod
    def _reveal_in_explorer(path: Path) -> None:
        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", f"/select,{path}"])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(path)])
            else:
                os.startfile(str(path.parent))  # type: ignore[attr-defined]
        except OSError:
            pass

    # --- UI Auxiliares ---
    def _toggle_sidebar(self) -> None:
        visible = self._sidebar.isHidden()
        self._sidebar.setVisible(visible)
        self._settings.sidebar_visible = visible

    def _toggle_theme(self) -> None:
        mode = self._theme.toggle_light_dark()
        self._settings.theme_mode = mode
        self._show_status("Tema Escuro ativado" if self._theme.is_dark else "Tema Claro ativado")

    def _on_zoom_changed(self, value: int) -> None:
        self._grid.set_card_width(value)
        self._settings.thumbnail_size = value

    def _nudge_zoom(self, delta: int) -> None:
        clamped = max(
            self._zoom_slider.minimum(),
            min(self._zoom_slider.maximum(), self._zoom_slider.value() + delta),
        )
        self._zoom_slider.setValue(clamped)

    def _reset_zoom(self) -> None:
        self._zoom_slider.setValue(170)

    def _open_about(self) -> None:
        AboutDialog(
            self._theme.palette,
            parent=self,
            settings=self._settings,
            on_check_updates=lambda: self.check_for_updates_async(interactive=True),
        ).exec()

    def _open_shortcuts(self) -> None:
        ShortcutsDialog(self._theme.palette, parent=self).exec()

    # --- Tela de Novidades e Verificação de Atualizações (GitHub Releases) ---
    def schedule_startup_checks(self) -> None:
        """Exibe novidades na primeira abertura da versão e agenda checagem silenciosa."""
        last_seen = self._settings.last_seen_version
        if last_seen != __version__:
            is_first_install = not last_seen
            self._settings.last_seen_version = __version__
            QTimer.singleShot(
                180,
                lambda first=is_first_install: self.show_whats_new_dialog(is_first_install=first),
            )

        QTimer.singleShot(1400, self._maybe_auto_check_updates)

    def show_whats_new_dialog(self, *, is_first_install: bool = False) -> None:
        """Abre a tela moderna 'Novidades da versão'."""
        WhatsNewDialog(
            self._theme.palette,
            version=__version__,
            is_first_install=is_first_install,
            parent=self,
        ).exec()

    def _maybe_auto_check_updates(self) -> None:
        if not self._settings.auto_check_updates:
            return
        elapsed = time.time() - self._settings.last_update_check_ts
        if self._settings.last_update_check_ts > 0 and elapsed < UPDATE_CHECK_INTERVAL_SECONDS:
            return
        self.check_for_updates_async(interactive=False)

    def check_for_updates_async(self, *, interactive: bool = True) -> None:
        """Verifica atualizações no GitHub em segundo plano sem travar a interface."""
        if self._update_check_worker is not None and self._update_check_worker.isRunning():
            if interactive:
                self._show_status("Verificando atualizações no GitHub...")
            return

        self._manual_update_check = interactive
        if interactive:
            self._show_status("Verificando atualizações no GitHub...")

        worker = UpdateCheckWorker(timeout=6.0, parent=self)
        worker.checked.connect(self._on_update_checked)
        worker.failed.connect(self._on_update_check_failed)
        worker.finished.connect(self._cleanup_update_check_worker)
        self._update_check_worker = worker
        worker.start()

    def _on_update_checked(self, result: UpdateCheckResult) -> None:
        self._settings.last_update_check_ts = time.time()
        interactive = self._manual_update_check

        if result.update_available and result.info is not None:
            self._available_update = result.info
            skipped = self._settings.skipped_update_version
            if interactive or skipped != result.info.version:
                self._set_update_badge(result.info)
            if interactive:
                self._open_update_dialog()
            return

        self._available_update = None
        self._update_pill_btn.setVisible(False)
        if interactive:
            self._toast.show_toast(
                title="Você já está atualizado!",
                message=f"{APP_NAME} v{__version__} é a versão mais recente.",
                tone="success",
                duration_ms=4200,
            )

    def _on_update_check_failed(self, error_msg: str) -> None:
        _log.debug("Checagem de atualização não concluída: %s", error_msg)
        if self._manual_update_check:
            self._toast.show_toast(
                title="Não foi possível verificar atualizações",
                message=error_msg,
                tone="warning",
                duration_ms=5000,
            )

    def _cleanup_update_check_worker(self) -> None:
        if self._update_check_worker is not None:
            self._update_check_worker.deleteLater()
            self._update_check_worker = None

    def _set_update_badge(self, info: UpdateInfo) -> None:
        self._update_pill_btn.setText(f"Nova versão v{info.version}")
        self._update_pill_btn.setVisible(True)

    def _open_update_dialog(self) -> None:
        if self._available_update is None:
            return
        info = self._available_update
        dlg = UpdateDialog(info, self._theme.palette, parent=self)
        dlg.exec()
        if dlg.skip_requested:
            self._settings.skipped_update_version = info.version
            self._update_pill_btn.setVisible(False)
        elif dlg.restart_requested or dlg.installer_launched:
            self.close()

    # --- Drag & Drop na Janela Principal ---
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            self._empty_state.set_drag_active(True)
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._empty_state.set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._empty_state.set_drag_active(False)
        if event.mimeData().hasUrls():
            paths = sort_explorer_batch(
                [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
            )
            if paths:
                self.import_files(paths)
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    # --- Encerramento Seguro (RN-008 e RN-014) ---
    def closeEvent(self, event: QCloseEvent) -> None:
        if self._workspace.is_dirty:
            dlg = ModernAlertDialog(
                title="Alterações não salvas",
                message=(
                    "Você tem alterações pendentes na área de trabalho.\n\n"
                    "Deseja sair sem salvar o PDF final?"
                ),
                palette=self._theme.palette,
                tone="warning",
                confirm_text="Sair sem salvar",
                cancel_text="Continuar editando",
                destructive=True,
                parent=self,
            )
            if dlg.exec() != dlg.DialogCode.Accepted:
                event.ignore()
                return

        if self._update_check_worker is not None and self._update_check_worker.isRunning():
            self._update_check_worker.wait(500)
        self._settings.window_geometry = self.saveGeometry()
        self._thumbnails.shutdown()
        super().closeEvent(event)
