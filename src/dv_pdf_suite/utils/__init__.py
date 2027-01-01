"""Utilitários da aplicação (configurações persistentes, logging, Win32, IPC e atualizações)."""

from dv_pdf_suite.utils.logger import get_logger, setup_logging
from dv_pdf_suite.utils.natural_sort import (
    compare_explorer_names,
    natural_sort_key,
    sort_explorer_batch,
)
from dv_pdf_suite.utils.settings import AppSettings, ThemeMode, default_documents_directory
from dv_pdf_suite.utils.single_instance import (
    CliLaunchArgs,
    SingleInstanceBridge,
    parse_cli_args,
)
from dv_pdf_suite.utils.updater import (
    UPDATE_CHECK_INTERVAL_SECONDS,
    UpdateCheckResult,
    UpdateInfo,
    UpdateStrategy,
    check_for_updates,
    mark_patch_boot_healthy,
    parse_version,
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
    reveal_in_file_manager,
    unregister_context_menu,
)

__all__ = [
    "APPLIES_TO_QUERY",
    "CONTEXT_MENU_EXTENSIONS",
    "UPDATE_CHECK_INTERVAL_SECONDS",
    "AppSettings",
    "CliLaunchArgs",
    "SelectionOrderTracker",
    "SingleInstanceBridge",
    "ThemeMode",
    "UpdateCheckResult",
    "UpdateInfo",
    "UpdateStrategy",
    "check_for_updates",
    "compare_explorer_names",
    "default_documents_directory",
    "enable_frameless_aero_snap",
    "get_logger",
    "handle_frameless_native_event",
    "mark_patch_boot_healthy",
    "natural_sort_key",
    "open_files_in_selection_order",
    "parse_cli_args",
    "parse_version",
    "register_context_menu",
    "reveal_in_file_manager",
    "set_dwm_dark_mode",
    "setup_logging",
    "sort_explorer_batch",
    "unregister_context_menu",
]
