"""Diálogos modais modernos e frameless do DV-PDF Suite."""

from dv_pdf_suite.ui.dialogs.about_dialog import AboutDialog
from dv_pdf_suite.ui.dialogs.modern_dialog import (
    FramelessDialogBase,
    ModernAlertDialog,
    ModernTextInputDialog,
)
from dv_pdf_suite.ui.dialogs.password_dialog import PasswordDialog
from dv_pdf_suite.ui.dialogs.preview_dialog import PreviewDialog
from dv_pdf_suite.ui.dialogs.progress_dialog import ExportProgressDialog
from dv_pdf_suite.ui.dialogs.splash_screen import SplashScreen

__all__ = [
    "AboutDialog",
    "ExportProgressDialog",
    "FramelessDialogBase",
    "ModernAlertDialog",
    "ModernTextInputDialog",
    "PasswordDialog",
    "PreviewDialog",
    "SplashScreen",
]
