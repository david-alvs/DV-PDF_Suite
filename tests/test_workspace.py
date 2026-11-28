"""Testes unitários do DocumentWorkspace, operações não-destrutivas e Undo/Redo."""

from __future__ import annotations

from pathlib import Path

import pytest

from dv_pdf_suite.models import (
    DocumentWorkspace,
    PageSourceType,
    SourceDocument,
    parse_page_ranges,
)


def _fake_doc(doc_id: str, name: str, pages: int) -> SourceDocument:
    return SourceDocument(
        id=doc_id,
        path=Path(f"C:/fake/{name}"),
        source_type=PageSourceType.PDF,
        page_count=pages,
        file_size_bytes=2048,
        color_hex="#E11D48",
    )


def test_add_rotate_duplicate_remove_and_undo_redo() -> None:
    ws = DocumentWorkspace()
    doc_a = _fake_doc("a", "a.pdf", 3)
    ws.add_document(doc_a)

    assert ws.page_count == 3
    assert ws.can_undo is True
    assert ws.can_redo is False

    # Rotaciona páginas 0 e 2
    assert ws.rotate_pages([0, 2], 90) == 2
    assert [p.rotation for p in ws.pages] == [90, 0, 90]

    # Duplica página 1
    new_idxs = ws.duplicate_pages([1])
    assert new_idxs == [2]
    assert ws.page_count == 4
    assert ws.pages[1].source_page_index == ws.pages[2].source_page_index
    assert ws.pages[1].id != ws.pages[2].id

    # Remove páginas 0 e 3
    assert ws.remove_pages([0, 3]) == 2
    assert ws.page_count == 2

    # Desfaz remoção -> volta para 4 páginas
    assert ws.undo() is not None
    assert ws.page_count == 4

    # Desfaz duplicação -> volta para 3 páginas
    assert ws.undo() is not None
    assert ws.page_count == 3

    # Refaz duplicação -> volta para 4 páginas
    assert ws.redo() is not None
    assert ws.page_count == 4


def test_move_pages_single_and_multiple() -> None:
    ws = DocumentWorkspace()
    ws.add_document(_fake_doc("a", "a.pdf", 5))
    # Ordem inicial: [0, 1, 2, 3, 4]
    new_pos = ws.move_pages([0, 2], 5)
    assert new_pos == [3, 4]
    assert [p.source_page_index for p in ws.pages] == [1, 3, 4, 0, 2]

    # Mover para o início
    new_pos_start = ws.move_pages([3, 4], 0)
    assert new_pos_start == [0, 1]
    assert [p.source_page_index for p in ws.pages] == [0, 2, 1, 3, 4]


def test_blank_page_and_reverse_and_remove_document() -> None:
    ws = DocumentWorkspace()
    doc_a = _fake_doc("a", "a.pdf", 2)
    doc_b = _fake_doc("b", "b.pdf", 2)
    ws.add_document(doc_a)
    ws.add_document(doc_b)
    ws.insert_blank_page(insert_at=2)

    assert ws.page_count == 5
    assert ws.pages[2].source_type == PageSourceType.BLANK

    assert ws.reverse_order() is True
    assert ws.pages[0].source_id == "b"

    assert ws.remove_document_pages("a") == 2
    assert ws.page_count == 3
    assert [d.id for d in ws.documents] == ["b"]


def test_parse_page_ranges_valid_and_invalid() -> None:
    assert parse_page_ranges("1-3, 5, 8-10", 10) == [0, 1, 2, 4, 7, 8, 9]
    assert parse_page_ranges("5-3, 1", 10) == [0, 2, 3, 4]

    with pytest.raises(ValueError):
        parse_page_ranges("", 5)
    with pytest.raises(ValueError):
        parse_page_ranges("0-2", 5)
    with pytest.raises(ValueError):
        parse_page_ranges("1-9", 5)
    with pytest.raises(ValueError):
        parse_page_ranges("abc", 5)
