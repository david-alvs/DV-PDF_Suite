"""Inicialização da aplicação DV-PDF Suite com tela de abertura moderna."""

from __future__ import annotations

import contextlib
import ctypes
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from dv_pdf_suite import APP_NAME, __version__
from dv_pdf_suite.ui.dialogs import SplashScreen
from dv_pdf_suite.ui.icons import make_app_window_icon
from dv_pdf_suite.ui.main_window import MainWindow
from dv_pdf_suite.ui.themes import ThemeManager
from dv_pdf_suite.utils import AppSettings, setup_logging


def _configure_windows_app_id() -> None:
    """Define AppUserModelID no Windows para ícone oficial nítido na barra de tarefas."""
    if sys.platform != "win32":
        return
    with contextlib.suppress(Exception):
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DavidAlves.DVPDFSuite.2")


def run(argv: list[str] | None = None) -> int:
    """Ponto de entrada principal da interface gráfica."""
    setup_logging()
    _configure_windows_app_id()

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("DavidAlves")
    app.setFont(QFont("Segoe UI", 10))

    settings = AppSettings()
    theme_manager = ThemeManager(initial_mode=settings.theme_mode)
    theme_manager.apply()
    app.setWindowIcon(make_app_window_icon(theme_manager.palette.accent))

    cli_files = [Path(arg) for arg in app.arguments()[1:] if Path(arg).is_file()]
    splash = SplashScreen(palette=theme_manager.palette)
    window_holder: list[MainWindow] = []

    def _build_main_window() -> None:
        window_holder.append(MainWindow(theme_manager=theme_manager, settings=settings))

    def _reveal_main_window() -> None:
        if not window_holder:
            _build_main_window()
        window = window_holder[0]
        window.showMaximized()
        window.raise_()
        window.activateWindow()
        if cli_files:
            window.import_files(cli_files)

    splash.finished.connect(_reveal_main_window)
    splash.start()
    # Constrói a janela principal enquanto o splash já está visível (sem janelas soltas)
    QTimer.singleShot(30, _build_main_window)

    return app.exec()
