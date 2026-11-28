"""Suíte de testes de resiliência e stress simulando PDFs problemáticos de produção.

Cobre os cenários reais que mais costumam quebrar ferramentas de junção de PDF:
- PDFs com restrições de permissão (owner password sem senha de abertura, ex.: bancos/órgãos)
- Mistura de PDFs criptografados (AES-256 e RC4-128) + PDFs abertos
- Formulários AcroForm / widgets com campos de mesmo nome colidindo entre arquivos
- Anotações, comentários, links externos/internos e sumários (TOC) aninhados
- Rotações nativas (0°, 90°, 180°, 270°) combinadas com rotações do usuário
- Tamanhos heterogêneos (A4 retrato/paisagem, A3, Letter, cupom 80mm e CropBox customizado)
- Nomes de arquivo e conteúdo Unicode/acentos/símbolos
- PDFs truncados (sem %%EOF), 0 bytes, lixo no início/fim e corrompidos
- Arquivo fonte excluído do disco antes da exportação (sem deixar .tmp órfão)
- Fallback resiliente quando insert_pdf falha numa página específica
- Imagens em todos os modos (RGB, RGBA, CMYK, L, 1, P, WEBP, TIFF, JPEG com EXIF rotacionado)
- Teste de stress (200 páginas) + garantia de liberação de file handles no Windows
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest
from PIL import Image

from dv_pdf_suite.core import (
    CorruptedPdfError,
    ExportOptions,
    PdfEngine,
    PdfError,
)
from dv_pdf_suite.models import DocumentWorkspace


def test_merge_owner_password_restricted_pdfs(tmp_path: Path) -> None:
    """PDFs protegidos contra edição/cópia (owner_pw, user_pw vazia) comuns em órgãos/bancos."""
    p1 = tmp_path / "restrito_banco.pdf"
    d1 = pymupdf.open()
    d1.new_page().insert_text((72, 100), "Extrato Restrito")
    d1.save(
        str(p1),
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="admin_secret",
        user_pw="",
        permissions=pymupdf.PDF_PERM_PRINT,
    )
    d1.close()

    p2 = tmp_path / "normal.pdf"
    d2 = pymupdf.open()
    d2.new_page().insert_text((72, 100), "Documento Comum")
    d2.close()
    # Salva corretamente o segundo arquivo
    d2 = pymupdf.open()
    d2.new_page().insert_text((72, 100), "Documento Comum")
    d2.save(str(p2))
    d2.close()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(p1, "#E11D48"))
    ws.add_document(PdfEngine.inspect_file(p2, "#0D9488"))

    out = PdfEngine.export_pages(ws.pages, ws.all_registered_documents, tmp_path / "merged.pdf")
    with pymupdf.open(out) as merged:
        assert merged.page_count == 2
        assert "Extrato Restrito" in merged[0].get_text()
        assert "Documento Comum" in merged[1].get_text()


def test_merge_mixed_encryption_aes256_rc4_and_plain(tmp_path: Path) -> None:
    """Mescla PDF AES-256 (com senha), PDF RC4-128 (com senha) e PDF comum."""
    p_aes = tmp_path / "aes.pdf"
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "AES-256 OK")
    d.save(str(p_aes), encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="aes1", owner_pw="o1")
    d.close()

    p_rc4 = tmp_path / "rc4.pdf"
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "RC4-128 OK")
    d.save(str(p_rc4), encryption=pymupdf.PDF_ENCRYPT_RC4_128, user_pw="rc42", owner_pw="o2")
    d.close()

    p_plain = tmp_path / "plain.pdf"
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "PLAIN OK")
    d.save(str(p_plain))
    d.close()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(p_aes, "#E11D48", password="aes1"))
    ws.add_document(PdfEngine.inspect_file(p_rc4, "#0D9488", password="rc42"))
    ws.add_document(PdfEngine.inspect_file(p_plain, "#2563EB"))

    out = PdfEngine.export_pages(ws.pages, ws.all_registered_documents, tmp_path / "mix.pdf")
    with pymupdf.open(out) as merged:
        assert merged.page_count == 3
        assert "AES-256 OK" in merged[0].get_text()
        assert "RC4-128 OK" in merged[1].get_text()
        assert "PLAIN OK" in merged[2].get_text()


def test_merge_duplicate_acroform_fields_and_annotations_and_links(tmp_path: Path) -> None:
    """Mescla dois PDFs com AcroForm de mesmo nome, anotações e links (clássico no PyPDF2)."""
    paths: list[Path] = []
    for idx in (1, 2):
        path = tmp_path / f"form_{idx}.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 60), f"Formulario {idx}")

        widget = pymupdf.Widget()
        widget.field_name = "nome_servidor"  # Mesmo nome de campo nos dois arquivos!
        widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        widget.rect = pymupdf.Rect(72, 90, 300, 115)
        widget.field_value = f"David Alves {idx}"
        page.add_widget(widget)

        page.add_text_annot((100, 150), f"Anotação importante #{idx}")
        page.insert_link(
            {
                "kind": pymupdf.LINK_URI,
                "from": pymupdf.Rect(72, 180, 220, 200),
                "uri": "https://github.com/david-alvs",
            }
        )
        doc.save(str(path))
        doc.close()
        paths.append(path)

    ws = DocumentWorkspace()
    for p in paths:
        ws.add_document(PdfEngine.inspect_file(p, "#E11D48"))

    out = PdfEngine.export_pages(ws.pages, ws.all_registered_documents, tmp_path / "forms.pdf")
    with pymupdf.open(out) as merged:
        assert merged.page_count == 2
        assert "Formulario 1" in merged[0].get_text()
        assert "Formulario 2" in merged[1].get_text()


def test_merge_native_rotations_combined_with_user_rotations(tmp_path: Path) -> None:
    """Páginas já rotacionadas no PDF original (0, 90, 180, 270) + rotação extra do usuário."""
    src = tmp_path / "rotacoes.pdf"
    doc = pymupdf.open()
    for rot in (0, 90, 180, 270):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 100), f"Orig {rot}")
        page.set_rotation(rot)
    doc.save(str(src))
    doc.close()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(src, "#E11D48"))
    # Gira todas em +90° (esperado: 90, 180, 270, 0)
    ws.rotate_pages([0, 1, 2, 3], 90)

    out = PdfEngine.export_pages(ws.pages, ws.all_registered_documents, tmp_path / "rot_out.pdf")
    with pymupdf.open(out) as merged:
        assert [merged[i].rotation for i in range(4)] == [90, 180, 270, 0]


def test_merge_heterogeneous_page_sizes_and_cropbox(tmp_path: Path) -> None:
    """Preserva dimensões distintas: A4 retrato, A4 paisagem, A3, Letter, cupom 80mm e CropBox."""
    src = tmp_path / "tamanhos.pdf"
    doc = pymupdf.open()
    sizes = [
        (595, 842),  # A4 retrato
        (842, 595),  # A4 paisagem
        (842, 1191),  # A3
        (612, 792),  # Letter
        (226, 600),  # Cupom térmico 80mm
    ]
    for w, h in sizes:
        doc.new_page(width=w, height=h)

    cropped = doc.new_page(width=595, height=842)
    cropped.set_cropbox(pymupdf.Rect(50, 50, 545, 792))
    doc.save(str(src))
    doc.close()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(src, "#E11D48"))
    out = PdfEngine.export_pages(ws.pages, ws.all_registered_documents, tmp_path / "sizes_out.pdf")

    with pymupdf.open(out) as merged:
        assert merged.page_count == 6
        for idx, (w, h) in enumerate(sizes):
            assert pytest.approx(merged[idx].rect.width, abs=1.0) == w
            assert pytest.approx(merged[idx].rect.height, abs=1.0) == h
        assert pytest.approx(merged[5].rect.width, abs=1.0) == 495.0
        assert pytest.approx(merged[5].rect.height, abs=1.0) == 742.0


def test_unicode_filenames_and_portuguese_content(tmp_path: Path) -> None:
    """Arquivos com acentos, símbolos (Nº, —, parênteses) e texto em português."""
    src = tmp_path / "NOTA TÉCNICA PRODEP Nº 002 — Realocação (Cópia 100%).pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 100), "Resolução de designação e substituição — ação nº 42")
    doc.save(str(src))
    doc.close()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(src, "#E11D48"))
    out = PdfEngine.export_pages(
        ws.pages,
        ws.all_registered_documents,
        tmp_path / "Saída Final — Çãõé.pdf",
    )
    assert out.exists()
    with pymupdf.open(out) as merged:
        assert merged.page_count == 1


def test_truncated_and_corrupted_pdfs(tmp_path: Path) -> None:
    """PDF sem %%EOF (auto-reparável), PDF 0 bytes e PDF com bytes aleatórios corrompidos."""
    # 1. PDF levemente danificado (sem %%EOF no final — comum em downloads incompletos/scanners)
    valid = tmp_path / "base.pdf"
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "Recuperavel")
    d.save(str(valid))
    d.close()

    no_eof = tmp_path / "sem_eof.pdf"
    raw = valid.read_bytes().replace(b"%%EOF", b"")
    no_eof.write_bytes(raw)

    doc_rec = PdfEngine.inspect_file(no_eof, "#E11D48")
    ws = DocumentWorkspace()
    ws.add_document(doc_rec)
    out = PdfEngine.export_pages(ws.pages, ws.all_registered_documents, tmp_path / "reparado.pdf")
    with pymupdf.open(out) as merged:
        assert merged.page_count == 1

    # 2. PDF 0 bytes
    empty_pdf = tmp_path / "vazio.pdf"
    empty_pdf.write_bytes(b"")
    with pytest.raises(CorruptedPdfError):
        PdfEngine.inspect_file(empty_pdf, "#E11D48")

    # 3. PDF completamente corrompido
    garbage_pdf = tmp_path / "lixo.pdf"
    garbage_pdf.write_bytes(b"%PDF-1.7\n\x00\xff\xfeCORRUPT_STREAM_DATA")
    with pytest.raises(CorruptedPdfError):
        PdfEngine.inspect_file(garbage_pdf, "#E11D48")


def test_missing_source_file_at_export_leaves_no_temp_files(tmp_path: Path) -> None:
    """Se o usuário deletar/mover um PDF antes de salvar, erro amigável e zero .tmp órfão."""
    src = tmp_path / "temporario.pdf"
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "Ola")
    d.save(str(src))
    d.close()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(src, "#E11D48"))
    src.unlink()  # Arquivo some antes de clicar em Salvar

    out_dir = tmp_path / "saida"
    out_dir.mkdir()
    with pytest.raises(PdfError, match="não foi encontrado"):
        PdfEngine.export_pages(ws.pages, ws.all_registered_documents, out_dir / "final.pdf")

    assert list(out_dir.glob("*.tmp")) == []
    assert list(out_dir.glob(".dv_pdf_tmp_*")) == []
    assert not (out_dir / "final.pdf").exists()


def test_resilient_fallback_when_insert_pdf_fails_on_malformed_annots(tmp_path: Path) -> None:
    """Garante que o fallback em 3 níveis recupera a página quando insert_pdf padrão falha."""
    src = tmp_path / "dificil.pdf"
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "Conteudo Preservado")
    d.save(str(src))
    d.close()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(src, "#E11D48"))

    original_insert = pymupdf.Document.insert_pdf
    call_count = {"n": 0}

    def flaky_insert(self_doc: pymupdf.Document, *args: object, **kwargs: object) -> None:
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise RuntimeError("Simulated broken annotation object")
        original_insert(self_doc, *args, **kwargs)

    with patch.object(pymupdf.Document, "insert_pdf", flaky_insert):
        out = PdfEngine.export_pages(
            ws.pages, ws.all_registered_documents, tmp_path / "recuperado.pdf"
        )

    assert call_count["n"] == 2
    with pymupdf.open(out) as merged:
        assert merged.page_count == 1
        assert "Conteudo Preservado" in merged[0].get_text()


def test_all_image_color_modes_formats_and_exif_orientation(tmp_path: Path) -> None:
    """Testa RGB, RGBA, CMYK, Grayscale (L), P&B (1), Paleta (P), WEBP, TIFF e JPEG EXIF."""
    img_paths: list[Path] = []

    # RGB, RGBA, L, 1, P em PNG
    for mode, fname in [
        ("RGB", "rgb.png"),
        ("RGBA", "rgba.png"),
        ("L", "gray.png"),
        ("1", "bw.png"),
        ("P", "palette.png"),
    ]:
        p = tmp_path / fname
        Image.new(
            mode,
            (240, 320),
            128
            if mode in ("L", "P")
            else (225, 29, 72)
            if mode == "RGB"
            else (225, 29, 72, 180)
            if mode == "RGBA"
            else 1,
        ).save(p)
        img_paths.append(p)

    # CMYK em JPEG
    cmyk_path = tmp_path / "cmyk.jpg"
    Image.new("CMYK", (240, 320), (0, 200, 150, 10)).save(cmyk_path, format="JPEG")
    img_paths.append(cmyk_path)

    # WEBP e TIFF
    webp_path = tmp_path / "foto.webp"
    Image.new("RGB", (200, 260), (16, 185, 129)).save(webp_path, format="WEBP")
    img_paths.append(webp_path)

    tiff_path = tmp_path / "scan.tiff"
    Image.new("RGB", (200, 260), (37, 99, 235)).save(tiff_path, format="TIFF")
    img_paths.append(tiff_path)

    # JPEG com tag EXIF Orientation = 6 (rotacionado 90° pela câmera do celular)
    exif_path = tmp_path / "celular_exif.jpg"
    exif_img = Image.new("RGB", (400, 200), (245, 158, 11))
    exif = exif_img.getexif()
    exif[274] = 6  # Orientation: Rotate 90 CW
    exif_img.save(exif_path, format="JPEG", exif=exif)
    img_paths.append(exif_path)

    ws = DocumentWorkspace()
    for p in img_paths:
        doc = PdfEngine.inspect_file(p, "#E11D48")
        ws.add_document(doc)
        # Também valida renderização de miniatura de cada imagem
        rendered = PdfEngine.render_page(ws.pages[-1], doc, max_side_px=180)
        assert rendered.width > 0 and rendered.height > 0

    out = PdfEngine.export_pages(ws.pages, ws.all_registered_documents, tmp_path / "imagens.pdf")
    with pymupdf.open(out) as merged:
        assert merged.page_count == len(img_paths)
        # A imagem EXIF (400x200 rotacionada 90°) deve ficar em retrato (height > width)
        last_rect = merged[-1].rect
        assert last_rect.height > last_rect.width


def test_stress_200_pages_duplicate_reorder_and_windows_handle_release(tmp_path: Path) -> None:
    """Stress test: 200 páginas de 5 PDFs + duplicação + inversão + verificação de file handles."""
    src_paths: list[Path] = []
    for file_idx in range(5):
        p = tmp_path / f"lote_{file_idx}.pdf"
        doc = pymupdf.open()
        for page_idx in range(40):
            doc.new_page().insert_text((72, 100), f"Lote {file_idx} · Pag {page_idx + 1}")
        doc.save(str(p))
        doc.close()
        src_paths.append(p)

    ws = DocumentWorkspace()
    for p in src_paths:
        ws.add_document(PdfEngine.inspect_file(p, "#E11D48"))

    assert ws.page_count == 200
    ws.duplicate_pages([0, 99, 199])
    ws.reverse_order()
    assert ws.page_count == 203

    out = PdfEngine.export_pages(
        ws.pages,
        ws.all_registered_documents,
        tmp_path / "stress_203.pdf",
        options=ExportOptions(create_bookmarks=True),
    )

    with pymupdf.open(out) as merged:
        assert merged.page_count == 203

    # Verifica que nenhum file handle ficou preso (no Windows, unlink falharia com PermissionError)
    for p in src_paths:
        p.unlink()
        assert not p.exists()
