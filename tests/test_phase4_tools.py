"""Testes da Fase 4: Compressão, Segurança AES-256, Marca d'Água, Numeração e Metadados."""

from __future__ import annotations

import io
import os
from pathlib import Path

import pymupdf
import pytest
from PIL import Image
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from dv_pdf_suite.core import (
    CompressionOptions,
    CompressionProfile,
    PageNumberOptions,
    PageNumberPosition,
    PdfEngine,
    PdfError,
    PdfMetadataUpdate,
    SecurityOptions,
    WatermarkOptions,
    WatermarkPosition,
    WatermarkType,
    apply_page_numbers_workspace,
    apply_watermark_workspace,
    compress_workspace,
    export_with_metadata,
    format_file_size,
    inspect_workspace_metadata,
    protect_workspace,
    render_page_number_preview,
    render_watermark_preview,
    unlock_workspace,
)
from dv_pdf_suite.models import DocumentWorkspace
from dv_pdf_suite.ui.dialogs import (
    CompressDialog,
    MetadataDialog,
    ModernColorPickerDialog,
    PageNumberDialog,
    ProtectDialog,
    WatermarkDialog,
)
from dv_pdf_suite.ui.main_window import MainWindow
from dv_pdf_suite.ui.themes import ThemeManager
from dv_pdf_suite.utils import AppSettings, ThemeMode


def _create_heavy_photo_pdf(path: Path) -> Path:
    """Cria PDF com texto selecionável + foto grande em alta resolução para testar compressão."""
    doc = pymupdf.open()
    doc.set_metadata({"title": "Relatório Original", "author": "João Silva", "creator": "Word"})
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 60), "Texto vetorial preservado", fontsize=18)

    # Imagem fotográfica grande (1800x1200) salva em PNG sem perda -> pesada no PDF
    raw = os.urandom(900 * 600 * 3)
    img = Image.frombytes("RGB", (900, 600), raw).resize((1800, 1200), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    page.insert_image(pymupdf.Rect(50, 100, 545, 430), stream=buf.getvalue())

    doc.save(str(path), deflate=False, garbage=0)
    doc.close()
    return path


# ---------------------------------------------------------------------------
# 1. Compressão e Otimização (RF-05.1, RF-05.2)
# ---------------------------------------------------------------------------
def test_compress_workspace_profiles_and_savings(tmp_path: Path) -> None:
    heavy = _create_heavy_photo_pdf(tmp_path / "pesado.pdf")
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(heavy, "#E11D48"))

    # Perfil Leve (sem perda)
    res_light = compress_workspace(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=tmp_path / "leve.pdf",
        options=CompressionOptions(profile=CompressionProfile.LIGHT),
    )
    assert res_light.output_path.exists()
    assert res_light.compressed_bytes <= res_light.original_bytes

    # Perfil Máximo + limpeza de metadados
    res_max = compress_workspace(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=tmp_path / "maximo.pdf",
        options=CompressionOptions(profile=CompressionProfile.MAXIMUM, strip_metadata=True),
    )
    assert res_max.output_path.exists()
    assert res_max.images_recompressed >= 1
    assert res_max.compressed_bytes < res_max.original_bytes
    assert res_max.saved_percent > 30.0

    with pymupdf.open(res_max.output_path) as out_doc:
        assert "Texto vetorial preservado" in out_doc[0].get_text()
        assert (out_doc.metadata or {}).get("author", "") == ""

    assert format_file_size(512) == "512 B"
    assert "KB" in format_file_size(4096)
    assert "MB" in format_file_size(3 * 1024 * 1024)


def test_compress_cancellation_leaves_no_file(sample_pdf_a: Path, tmp_path: Path) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))
    out = tmp_path / "cancel_comp.pdf"
    with pytest.raises(InterruptedError):
        compress_workspace(
            pages=ws.pages,
            documents=ws.all_registered_documents,
            output_path=out,
            is_cancelled=lambda: True,
        )
    assert not out.exists()


# ---------------------------------------------------------------------------
# 2. Segurança AES-256 e Desbloqueio (RF-07.1, RF-07.2)
# ---------------------------------------------------------------------------
def test_protect_aes256_permissions_and_unlock(sample_pdf_a: Path, tmp_path: Path) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))

    with pytest.raises(PdfError):
        protect_workspace(
            pages=ws.pages,
            documents=ws.all_registered_documents,
            output_path=tmp_path / "sem_senha.pdf",
            options=SecurityOptions(),
        )

    protected = protect_workspace(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=tmp_path / "protegido.pdf",
        options=SecurityOptions(
            user_password="abrir123",
            owner_password="dono456",
            allow_print=True,
            allow_copy=False,
            allow_modify=False,
            allow_annotate=False,
        ),
    )
    assert protected.exists()

    with pymupdf.open(protected) as enc_doc:
        assert bool(enc_doc.needs_pass) is True
        assert enc_doc.authenticate("errada") == 0
        assert enc_doc.authenticate("abrir123") > 0
        assert bool(enc_doc.permissions & pymupdf.PDF_PERM_PRINT) is True
        assert bool(enc_doc.permissions & pymupdf.PDF_PERM_COPY) is False
        assert bool(enc_doc.permissions & pymupdf.PDF_PERM_MODIFY) is False
        assert "A-1" in enc_doc[0].get_text()

    # Reabre com senha no workspace e desbloqueia
    ws_enc = DocumentWorkspace()
    ws_enc.add_document(PdfEngine.inspect_file(protected, "#E11D48", password="abrir123"))
    unlocked = unlock_workspace(
        pages=ws_enc.pages,
        documents=ws_enc.all_registered_documents,
        output_path=tmp_path / "desbloqueado.pdf",
    )
    with pymupdf.open(unlocked) as plain_doc:
        assert bool(plain_doc.needs_pass) is False
        assert bool(plain_doc.is_encrypted) is False
        assert plain_doc.page_count == 3
        assert "A-1" in plain_doc[0].get_text()


# ---------------------------------------------------------------------------
# 3. Marca d'Água (Texto, Mosaico, Escopo e Imagem) (RF-08.1)
# ---------------------------------------------------------------------------
def test_watermark_text_scope_mosaic_image_and_preview(
    sample_pdf_a: Path,
    sample_image: Path,
    tmp_path: Path,
) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))

    # Texto apenas na página 0 (pula páginas 1 e 2)
    wm_opts = WatermarkOptions(
        watermark_type=WatermarkType.TEXT,
        text="CONFIDENCIAL",
        opacity=0.25,
        rotation=45,
        font_size=44,
        color_hex="#E11D48",
        position=WatermarkPosition.TILE,
        page_indices=(0,),
    )
    out_text = apply_watermark_workspace(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=tmp_path / "wm_texto.pdf",
        options=wm_opts,
    )
    with pymupdf.open(out_text) as d:
        assert "CONFIDENCIAL" in d[0].get_text()
        assert "CONFIDENCIAL" not in d[1].get_text()
        assert "A-1" in d[0].get_text()

    # Prévia ao vivo de texto
    prev = render_watermark_preview(
        page_item=ws.pages[0],
        documents=ws.all_registered_documents,
        options=wm_opts,
        max_side_px=200,
    )
    assert prev.width > 0 and prev.height > 0

    # Marca d'água de imagem (PNG transparente)
    out_img = apply_watermark_workspace(
        pages=ws.pages[:1],
        documents=ws.all_registered_documents,
        output_path=tmp_path / "wm_imagem.pdf",
        options=WatermarkOptions(
            watermark_type=WatermarkType.IMAGE,
            image_path=sample_image,
            opacity=0.35,
            rotation=15,
            image_scale=0.30,
            position=WatermarkPosition.BOTTOM_RIGHT,
        ),
    )
    with pymupdf.open(out_img) as d_img:
        assert len(d_img[0].get_images()) >= 1


# ---------------------------------------------------------------------------
# 4. Numeração de Páginas (RF-08.2)
# ---------------------------------------------------------------------------
def test_page_numbering_skip_cover_and_preview(sample_pdf_a: Path, tmp_path: Path) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))  # 3 páginas

    opts = PageNumberOptions(
        template="Página {n} de {total}",
        position=PageNumberPosition.BOTTOM_RIGHT,
        start_number=1,
        start_from_page=2,  # pula capa (página 1)
        font_size=11,
        color_hex="#111827",
    )
    out_num = apply_page_numbers_workspace(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=tmp_path / "numerado.pdf",
        options=opts,
    )
    with pymupdf.open(out_num) as d:
        assert "Página" not in d[0].get_text()
        assert "Página 1 de 2" in d[1].get_text()
        assert "Página 2 de 2" in d[2].get_text()

    prev = render_page_number_preview(
        page_item=ws.pages[0],
        documents=ws.all_registered_documents,
        options=opts,
        sample_number=1,
        sample_total=2,
        max_side_px=200,
    )
    assert prev.width > 0 and prev.height > 0


# ---------------------------------------------------------------------------
# 5. Metadados: Inspeção, Edição e Limpeza Total (RF-09.1, RF-09.2)
# ---------------------------------------------------------------------------
def test_metadata_inspect_edit_and_clear(tmp_path: Path) -> None:
    src = _create_heavy_photo_pdf(tmp_path / "com_meta.pdf")
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(src, "#E11D48"))

    info = inspect_workspace_metadata(ws.pages, ws.documents)
    assert info.title == "Relatório Original"
    assert info.author == "João Silva"
    assert info.page_count == 1
    assert info.is_encrypted is False

    # Edição
    edited = export_with_metadata(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=tmp_path / "meta_editado.pdf",
        update=PdfMetadataUpdate(
            title="Contrato 2026",
            author="David Alves",
            subject="Jurídico",
            keywords="contrato, pdf",
            creator="DV-PDF Suite",
        ),
    )
    with pymupdf.open(edited) as d:
        meta = d.metadata or {}
        assert meta.get("title") == "Contrato 2026"
        assert meta.get("author") == "David Alves"
        assert meta.get("subject") == "Jurídico"

    # Limpeza total (privacidade)
    cleaned = export_with_metadata(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=tmp_path / "meta_limpo.pdf",
        update=PdfMetadataUpdate(clear_all=True),
    )
    with pymupdf.open(cleaned) as d_clean:
        meta_c = d_clean.metadata or {}
        assert meta_c.get("title", "") == ""
        assert meta_c.get("author", "") == ""
        assert meta_c.get("creator", "") == ""


# ---------------------------------------------------------------------------
# 6. Diálogos Modernos & Integração na MainWindow (pytest-qt)
# ---------------------------------------------------------------------------
def test_phase4_dialogs_and_main_window_end_to_end(
    qtbot: QtBot,
    sample_pdf_a: Path,
    tmp_path: Path,
) -> None:
    theme = ThemeManager(initial_mode=ThemeMode.DARK)
    theme.apply()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))

    # CompressDialog
    comp_dlg = CompressDialog(3, 120_000, theme.palette)
    qtbot.addWidget(comp_dlg)
    assert bool(comp_dlg.windowFlags() & Qt.WindowType.FramelessWindowHint) is True
    assert comp_dlg.compression_options.profile == CompressionProfile.BALANCED
    comp_dlg._rb_max.setChecked(True)
    assert comp_dlg.compression_options.profile == CompressionProfile.MAXIMUM
    assert comp_dlg.compression_options.strip_metadata is True

    # ProtectDialog
    prot_dlg = ProtectDialog(theme.palette)
    qtbot.addWidget(prot_dlg)
    assert prot_dlg._confirm_btn.isEnabled() is False
    prot_dlg._user_pw.setText("minha_senha")
    prot_dlg._confirm_pw.setText("diferente")
    assert prot_dlg._confirm_btn.isEnabled() is False
    prot_dlg._confirm_pw.setText("minha_senha")
    assert prot_dlg._confirm_btn.isEnabled() is True
    assert prot_dlg.security_options.user_password == "minha_senha"

    # WatermarkDialog com prévia ao vivo + seletor de cor frameless moderno
    wm_dlg = WatermarkDialog(
        preview_page=ws.pages[0],
        documents=ws.all_registered_documents,
        total_pages=3,
        selected_rows=[0],
        palette=theme.palette,
    )
    qtbot.addWidget(wm_dlg)
    assert wm_dlg._preview_lbl.pixmap() is not None
    assert not wm_dlg._preview_lbl.pixmap().isNull()

    color_dlg = ModernColorPickerDialog(initial_hex="#E11D48", palette=theme.palette)
    qtbot.addWidget(color_dlg)
    assert bool(color_dlg.windowFlags() & Qt.WindowType.FramelessWindowHint) is True
    assert color_dlg.selected_hex == "#E11D48"
    color_dlg._on_hex_edited("#2563EB")
    assert color_dlg.selected_hex == "#2563EB"

    # PageNumberDialog com prévia ao vivo
    pn_dlg = PageNumberDialog(
        preview_page=ws.pages[0],
        documents=ws.all_registered_documents,
        total_pages=3,
        palette=theme.palette,
    )
    qtbot.addWidget(pn_dlg)
    assert pn_dlg._preview_lbl.pixmap() is not None
    assert not pn_dlg._preview_lbl.pixmap().isNull()

    # MetadataDialog + botão Limpar Metadados
    info = inspect_workspace_metadata(ws.pages, ws.documents)
    meta_dlg = MetadataDialog(info=info, palette=theme.palette)
    qtbot.addWidget(meta_dlg)
    meta_dlg._title_in.setText("Doc Teste")
    assert meta_dlg.metadata_update.title == "Doc Teste"
    meta_dlg._on_clear_all()
    assert meta_dlg.metadata_update.clear_all is True
    assert meta_dlg._title_in.text() == ""

    # Integração completa na MainWindow
    window = MainWindow(theme_manager=theme, settings=AppSettings())
    qtbot.addWidget(window)
    window.show()

    assert window._tools_menu_btn.isEnabled() is False
    window.import_files([sample_pdf_a])
    assert window._tools_menu_btn.isEnabled() is True

    # Verifica que toda a barra superior cabe na largura mínima (960px) sem cortar botões
    window.resize(960, 560)
    qtbot.wait(20)
    assert window._close_btn.geometry().right() <= window.width()

    # Executa todas as ferramentas via MainWindow (worker + progress + Toast)
    out_comp = tmp_path / "mw_comp.pdf"
    window._start_compress(out_comp, CompressionOptions(profile=CompressionProfile.LIGHT))
    assert out_comp.exists()
    assert window._toast.isVisible() is True
    window._toast.dismiss()

    out_prot = tmp_path / "mw_prot.pdf"
    window._start_protect(out_prot, SecurityOptions(user_password="abc"))
    assert out_prot.exists()
    window._toast.dismiss()

    out_wm = tmp_path / "mw_wm.pdf"
    window._start_watermark(out_wm, WatermarkOptions(text="RASCUNHO"))
    assert out_wm.exists()
    window._toast.dismiss()

    out_pn = tmp_path / "mw_pn.pdf"
    window._start_page_numbers(out_pn, PageNumberOptions())
    assert out_pn.exists()
    window._toast.dismiss()

    out_meta = tmp_path / "mw_meta.pdf"
    window._start_metadata_export(out_meta, PdfMetadataUpdate(title="Final", author="David"))
    assert out_meta.exists()
    window._toast.dismiss()

    window._workspace.mark_saved()
    window.close()
