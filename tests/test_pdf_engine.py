"""Testes do motor PDF (PyMuPDF + Pillow) e cache LRU de miniaturas."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from dv_pdf_suite.core import (
    CorruptedPdfError,
    ExportOptions,
    InvalidPasswordError,
    PasswordRequiredError,
    PdfEngine,
    RenderedImage,
    ThumbnailCache,
    UnsupportedFileError,
)
from dv_pdf_suite.models import DocumentWorkspace


def test_inspect_and_render_pdf_and_image(
    sample_pdf_a: Path,
    sample_image: Path,
    tmp_path: Path,
) -> None:
    doc_pdf = PdfEngine.inspect_file(sample_pdf_a, "#E11D48")
    assert doc_pdf.page_count == 3

    doc_img = PdfEngine.inspect_file(sample_image, "#0D9488")
    assert doc_img.page_count == 1

    ws = DocumentWorkspace()
    ws.add_document(doc_pdf)
    ws.add_document(doc_img)
    ws.insert_blank_page()

    # Renderiza página PDF normal e rotacionada 90°
    rendered_normal = PdfEngine.render_page(ws.pages[0], doc_pdf, max_side_px=200)
    assert rendered_normal.height > rendered_normal.width

    rendered_rot = PdfEngine.render_page(ws.pages[0].rotated(90), doc_pdf, max_side_px=200)
    assert rendered_rot.width > rendered_rot.height

    # Renderiza imagem e página em branco
    rendered_img = PdfEngine.render_page(ws.pages[3], doc_img, max_side_px=200)
    assert rendered_img.width > 0 and rendered_img.height > 0

    rendered_blank = PdfEngine.render_page(ws.pages[4], None, max_side_px=200)
    assert rendered_blank.height > rendered_blank.width

    # Arquivo inválido / corrompido
    bad_pdf = tmp_path / "corrompido.pdf"
    bad_pdf.write_text("nao-e-um-pdf", encoding="utf-8")
    with pytest.raises(CorruptedPdfError):
        PdfEngine.inspect_file(bad_pdf, "#E11D48")

    bad_ext = tmp_path / "nota.txt"
    bad_ext.write_text("texto", encoding="utf-8")
    with pytest.raises(UnsupportedFileError):
        PdfEngine.inspect_file(bad_ext, "#E11D48")


def test_password_protected_pdf(encrypted_pdf: Path) -> None:
    with pytest.raises(PasswordRequiredError):
        PdfEngine.inspect_file(encrypted_pdf, "#E11D48")

    with pytest.raises(InvalidPasswordError):
        PdfEngine.inspect_file(encrypted_pdf, "#E11D48", password="errada")

    doc = PdfEngine.inspect_file(encrypted_pdf, "#E11D48", password="senha123")
    assert doc.page_count == 1


def test_atomic_export_merge_rotations_images_blanks_and_bookmarks(
    sample_pdf_a: Path,
    sample_pdf_b: Path,
    sample_image: Path,
    tmp_path: Path,
) -> None:
    ws = DocumentWorkspace()
    doc_a = PdfEngine.inspect_file(sample_pdf_a, "#E11D48")
    doc_b = PdfEngine.inspect_file(sample_pdf_b, "#0D9488")
    doc_img = PdfEngine.inspect_file(sample_image, "#2563EB")

    ws.add_document(doc_a)
    ws.add_document(doc_b)
    ws.add_document(doc_img)
    ws.insert_blank_page()

    # Remove página A-2 (índice 1) e rotaciona página A-1 (índice 0)
    ws.remove_pages([1])
    ws.rotate_pages([0], 90)

    progress_events: list[tuple[int, int]] = []
    out_without_ext = tmp_path / "resultado_final"
    saved = PdfEngine.export_pages(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=out_without_ext,
        options=ExportOptions(create_bookmarks=True),
        progress_cb=lambda cur, tot, _msg: progress_events.append((cur, tot)),
    )

    assert saved.suffix == ".pdf"
    assert saved.exists()
    assert len(progress_events) >= ws.page_count

    with pymupdf.open(saved) as out_doc:
        assert out_doc.page_count == 6
        assert out_doc[0].rotation == 90
        assert "A-1" in out_doc[0].get_text()
        assert "A-3" in out_doc[1].get_text()
        assert "B-1" in out_doc[2].get_text()
        toc = out_doc.get_toc()
        assert len(toc) >= 2


def test_export_overwrite_open_source_safely(sample_pdf_a: Path) -> None:
    ws = DocumentWorkspace()
    doc_a = PdfEngine.inspect_file(sample_pdf_a, "#E11D48")
    ws.add_document(doc_a)
    ws.remove_pages([2])  # Mantém 2 páginas

    saved = PdfEngine.export_pages(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=sample_pdf_a,
    )
    assert saved == sample_pdf_a.resolve()
    with pymupdf.open(sample_pdf_a) as reopened:
        assert reopened.page_count == 2


def test_export_cancellation(sample_pdf_a: Path, tmp_path: Path) -> None:
    ws = DocumentWorkspace()
    doc_a = PdfEngine.inspect_file(sample_pdf_a, "#E11D48")
    ws.add_document(doc_a)
    out = tmp_path / "cancelado.pdf"

    with pytest.raises(InterruptedError):
        PdfEngine.export_pages(
            pages=ws.pages,
            documents=ws.all_registered_documents,
            output_path=out,
            is_cancelled=lambda: True,
        )
    assert not out.exists()


def test_thumbnail_cache_lru_eviction() -> None:
    cache = ThumbnailCache(max_memory_mb=16)
    chunk = RenderedImage(
        width=100, height=100, bytes_per_line=300, data=b"\x00" * (9 * 1024 * 1024)
    )
    cache.put(("k1",), chunk)
    cache.put(("k2",), chunk)
    # 18 MB > 16 MB -> k1 deve ser removido pelo LRU
    assert cache.get(("k1",)) is None
    assert cache.get(("k2",)) is not None
    assert cache.entry_count == 1
