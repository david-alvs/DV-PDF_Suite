"""Utilitários da aplicação (configurações persistentes, logging, Win32 e IPC)."""

from dv_pdf_suite.utils.logger import get_logger, setup_logging
from dv_pdf_suite.utils.settings import AppSettings, ThemeMode
from dv_pdf_suite.utils.single_instance import (
    CliLaunchArgs,
    SingleInstanceBridge,
    parse_cli_args,
)
from dv_pdf_suite.utils.win32_file_dialog import (
    SelectionOrderTracker,
    open_files_in_selection_order,
)
from dv_pdf_suite.utils.win32_window import (
    enable_frameless_aero_snap,
    handle_frameless_native_event,
    set_dwm_dark_mode,
)
from dv_pdf_suite.utils.windows_integration import (
    APPLIES_TO_QUERY,
    CONTEXT_MENU_EXTENSIONS,
    register_context_menu,
    unregister_context_menu,
)

__all__ = [
    "APPLIES_TO_QUERY",
    "CONTEXT_MENU_EXTENSIONS",
    "AppSettings",
    "CliLaunchArgs",
    "SelectionOrderTracker",
    "SingleInstanceBridge",
    "ThemeMode",
    "enable_frameless_aero_snap",
    "get_logger",
    "handle_frameless_native_event",
    "open_files_in_selection_order",
    "parse_cli_args",
    "register_context_menu",
    "set_dwm_dark_mode",
    "setup_logging",
    "unregister_context_menu",
]
