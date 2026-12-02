"""Inicialização da aplicação DV-PDF Suite com suporte a mesma instância (IPC) e splash."""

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
from dv_pdf_suite.utils import (
    AppSettings,
    SingleInstanceBridge,
    mark_patch_boot_healthy,
    parse_cli_args,
    register_context_menu,
    setup_logging,
    sort_explorer_batch,
    unregister_context_menu,
)


def _configure_windows_app_id() -> None:
    """Define AppUserModelID no Windows para ícone oficial nítido na barra de tarefas."""
    if sys.platform != "win32":
        return
    with contextlib.suppress(Exception):
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DavidAlves.DVPDFSuite.2")


def _resolve_context_menu_targets() -> tuple[Path, Path | None, Path | None]:
    """Determina executável, script (se em dev) e ícone para registro do menu de contexto."""
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        return exe, None, exe

    exe = Path(sys.executable).resolve()
    root_dir = Path(__file__).resolve().parents[2]
    main_script = root_dir / "main.py"
    icon = root_dir / "img" / "pdf.ico"
    return (
        exe,
        main_script if main_script.is_file() else None,
        icon if icon.is_file() else None,
    )


def run(argv: list[str] | None = None) -> int:
    """Ponto de entrada principal da interface gráfica."""
    setup_logging()
    _configure_windows_app_id()

    raw_args = argv if argv is not None else sys.argv
    cli = parse_cli_args(raw_args[1:])

    if cli.register_context_menu:
        exe, script_path, icon_path = _resolve_context_menu_targets()
        return 0 if register_context_menu(exe, icon_path=icon_path, script_path=script_path) else 1
    if cli.unregister_context_menu:
        return 0 if unregister_context_menu() else 1

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(raw_args)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("DavidAlves")
    app.setFont(QFont("Segoe UI", 10))

    # Se iniciado via "Abrir juntos na mesma janela", encaminha à instância ativa e encerra rápido
    bridge = SingleInstanceBridge(parent=app)
    if bridge.try_forward_or_listen(cli.files, same_instance=cli.same_instance):
        return 0
    app.aboutToQuit.connect(bridge.close)

    settings = AppSettings()
    theme_manager = ThemeManager(initial_mode=settings.theme_mode)
    theme_manager.apply()
    app.setWindowIcon(make_app_window_icon(theme_manager.palette.accent))

    splash = SplashScreen(palette=theme_manager.palette)
    window_holder: list[MainWindow] = []
    initial_files: list[Path] = list(cli.files)

    def _build_main_window() -> None:
        window_holder.append(MainWindow(theme_manager=theme_manager, settings=settings))

    def _reveal_main_window() -> None:
        if not window_holder:
            _build_main_window()
        window = window_holder[0]
        window.showMaximized()
        window.raise_()
        window.activateWindow()
        mark_patch_boot_healthy()

        def _deliver_initial_batch() -> None:
            buffered = bridge.mark_receiver_ready()
            bridge.files_received.connect(window.receive_external_files)
            combined = [*initial_files, *buffered]
            if cli.same_instance and len(combined) > 1:
                combined = sort_explorer_batch(combined)
            if combined:
                window.import_files(combined)
            window.schedule_startup_checks()

        # Em abertura simultânea pelo Explorer (--same-instance), aguarda breve janela
        # para agrupar todos os arquivos selecionados em um único lote de importação
        if cli.same_instance:
            QTimer.singleShot(220, _deliver_initial_batch)
        else:
            _deliver_initial_batch()

    splash.finished.connect(_reveal_main_window)
    splash.start()
    # Constrói a janela principal enquanto o splash já está visível (sem janelas soltas)
    QTimer.singleShot(30, _build_main_window)

    return app.exec()
