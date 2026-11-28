"""Motor PDF puro (sem dependência de PySide6)."""

from dv_pdf_suite.core.cache import RenderedImage, ThumbnailCache
from dv_pdf_suite.core.exceptions import (
    CorruptedPdfError,
    InvalidPasswordError,
    PasswordRequiredError,
    PdfError,
    UnsupportedFileError,
)
from dv_pdf_suite.core.pdf_engine import (
    SUPPORTED_IMAGE_EXTENSIONS,
    SUPPORTED_PDF_EXTENSIONS,
    ExportOptions,
    PdfEngine,
)

__all__ = [
    "CorruptedPdfError",
    "ExportOptions",
    "InvalidPasswordError",
    "PasswordRequiredError",
    "PdfEngine",
    "PdfError",
    "RenderedImage",
    "SUPPORTED_IMAGE_EXTENSIONS",
    "SUPPORTED_PDF_EXTENSIONS",
    "ThumbnailCache",
    "UnsupportedFileError",
]
