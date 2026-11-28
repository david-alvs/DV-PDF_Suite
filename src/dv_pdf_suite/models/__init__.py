"""Modelos de domínio do DV-PDF Suite."""

from dv_pdf_suite.models.document import PageItem, PageSourceType, SourceDocument
from dv_pdf_suite.models.workspace import (
    DocumentWorkspace,
    parse_page_ranges,
    parse_split_ranges,
)

__all__ = [
    "DocumentWorkspace",
    "PageItem",
    "PageSourceType",
    "SourceDocument",
    "parse_page_ranges",
    "parse_split_ranges",
]
