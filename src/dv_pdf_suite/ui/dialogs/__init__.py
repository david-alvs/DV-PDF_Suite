"""Diálogos modais modernos e frameless do DV-PDF Suite."""

from dv_pdf_suite.ui.dialogs.about_dialog import AboutDialog
from dv_pdf_suite.ui.dialogs.color_picker_dialog import ModernColorPickerDialog
from dv_pdf_suite.ui.dialogs.compress_dialog import CompressDialog
from dv_pdf_suite.ui.dialogs.export_images_dialog import ExportImagesDialog
from dv_pdf_suite.ui.dialogs.metadata_dialog import MetadataDialog
from dv_pdf_suite.ui.dialogs.modern_dialog import (
    FramelessDialogBase,
    ModernAlertDialog,
    ModernTextInputDialog,
)
from dv_pdf_suite.ui.dialogs.page_number_dialog import PageNumberDialog
from dv_pdf_suite.ui.dialogs.password_dialog import PasswordDialog
from dv_pdf_suite.ui.dialogs.preview_dialog import PreviewDialog
from dv_pdf_suite.ui.dialogs.progress_dialog import ExportProgressDialog
from dv_pdf_suite.ui.dialogs.protect_dialog import ProtectDialog
from dv_pdf_suite.ui.dialogs.shortcuts_dialog import ShortcutsDialog
from dv_pdf_suite.ui.dialogs.splash_screen import SplashScreen
from dv_pdf_suite.ui.dialogs.split_dialog import SplitDialog
from dv_pdf_suite.ui.dialogs.update_dialog import UpdateDialog
from dv_pdf_suite.ui.dialogs.watermark_dialog import WatermarkDialog
from dv_pdf_suite.ui.dialogs.whats_new_dialog import WhatsNewDialog

__all__ = [
    "AboutDialog",
    "CompressDialog",
    "ExportImagesDialog",
    "ExportProgressDialog",
    "FramelessDialogBase",
    "MetadataDialog",
    "ModernAlertDialog",
    "ModernColorPickerDialog",
    "ModernTextInputDialog",
    "PageNumberDialog",
    "PasswordDialog",
    "PreviewDialog",
    "ProtectDialog",
    "ShortcutsDialog",
    "SplashScreen",
    "SplitDialog",
    "UpdateDialog",
    "WatermarkDialog",
    "WhatsNewDialog",
]
