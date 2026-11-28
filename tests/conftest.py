"""Fixtures compartilhadas para criação de PDFs e imagens temporárias nos testes."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest
from PIL import Image


def create_sample_pdf(
    path: Path,
    page_texts: list[str],
    password: str | None = None,
) -> Path:
    """Cria um PDF real no disco com textos distintos por página."""
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 100), text, fontsize=20)

    if password:
        doc.save(
            str(path),
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=f"{password}_owner",
        )
    else:
        doc.save(str(path))
    doc.close()
    return path


@pytest.fixture
def sample_pdf_a(tmp_path: Path) -> Path:
    return create_sample_pdf(tmp_path / "doc_a.pdf", ["A-1", "A-2", "A-3"])


@pytest.fixture
def sample_pdf_b(tmp_path: Path) -> Path:
    return create_sample_pdf(tmp_path / "doc_b.pdf", ["B-1", "B-2"])


@pytest.fixture
def encrypted_pdf(tmp_path: Path) -> Path:
    return create_sample_pdf(tmp_path / "secret.pdf", ["TOP-SECRET"], password="senha123")


@pytest.fixture
def sample_image(tmp_path: Path) -> Path:
    path = tmp_path / "capa.png"
    img = Image.new("RGBA", (300, 420), (225, 29, 72, 255))
    img.save(path)
    return path
