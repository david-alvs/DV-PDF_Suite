"""Testes da Fase 3: Dividir PDF (RF-03.3) e Exportar Páginas como Imagens (RF-06.2)."""

from __future__ import annotations

import os
from pathlib import Path

import pymupdf
import pytest
from PIL import Image
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from dv_pdf_suite.core import (
    ImageExportFormat,
    ImageExportOptions,
    PdfEngine,
    PdfError,
    SplitMode,
    SplitOptions,
)
from dv_pdf_suite.models import DocumentWorkspace, parse_split_ranges
from dv_pdf_suite.ui.dialogs import ExportImagesDialog, SplitDialog
from dv_pdf_suite.ui.main_window import MainWindow
from dv_pdf_suite.ui.themes import ThemeManager
from dv_pdf_suite.utils import AppSettings, ThemeMode
from dv_pdf_suite.workers import ExportImagesWorker, SplitWorker


# ---------------------------------------------------------------------------
# 1. Parser de intervalos de divisão & sanitização de prefixos
# ---------------------------------------------------------------------------
def test_parse_split_ranges_valid_and_invalid() -> None:
    assert parse_split_ranges("1-3, 4-7, 8-10", 10) == [
        [0, 1, 2],
        [3, 4, 5, 6],
        [7, 8, 9],
    ]
    assert parse_split_ranges("1-2; 5; 4-3", 6) == [[0, 1], [4], [2, 3]]

    with pytest.raises(ValueError):
        parse_split_ranges("", 5)
    with pytest.raises(ValueError):
        parse_split_ranges("1-6", 5)
    with pytest.raises(ValueError):
        parse_split_ranges("0-2", 5)
    with pytest.raises(ValueError):
        parse_split_ranges("abc", 5)
    with pytest.raises(ValueError):
        parse_split_ranges("1-2-3", 5)


def test_sanitize_filename_prefix() -> None:
    assert (
        PdfEngine.sanitize_filename_prefix("relatorio/2026:v1*final") == "relatorio_2026_v1_final"
    )
    assert PdfEngine.sanitize_filename_prefix("   ...  ", fallback="parte") == "parte"


# ---------------------------------------------------------------------------
# 2. Motor PDF: Divisão (Intervalos, A cada N, 1 por página, Tamanho MB, Cancelamento)
# ---------------------------------------------------------------------------
def test_split_pdf_ranges_every_n_and_single_pages(
    sample_pdf_a: Path,
    sample_pdf_b: Path,
    sample_image: Path,
    tmp_path: Path,
) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))  # págs 1..3 (A-1..A-3)
    ws.add_document(PdfEngine.inspect_file(sample_pdf_b, "#0D9488"))  # págs 4..5 (B-1..B-2)
    ws.add_document(PdfEngine.inspect_file(sample_image, "#2563EB"))  # pág 6 (imagem)
    ws.insert_blank_page()  # pág 7 (em branco)
    ws.rotate_pages([0], 90)

    # Modo 1: Por intervalos personalizados (3 arquivos)
    out_ranges = tmp_path / "split_ranges"
    files_ranges = PdfEngine.split_pdf(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_dir=out_ranges,
        options=SplitOptions(
            mode=SplitMode.RANGES,
            ranges_expression="1-2, 3-5, 6-7",
            file_prefix="contrato",
        ),
    )
    assert [f.name for f in files_ranges] == [
        "contrato_01.pdf",
        "contrato_02.pdf",
        "contrato_03.pdf",
    ]
    with pymupdf.open(files_ranges[0]) as p1:
        assert p1.page_count == 2
        assert p1[0].rotation == 90
        assert "A-1" in p1[0].get_text()
        assert "A-2" in p1[1].get_text()
    with pymupdf.open(files_ranges[1]) as p2:
        assert p2.page_count == 3
        assert "A-3" in p2[0].get_text()
        assert "B-2" in p2[2].get_text()
    with pymupdf.open(files_ranges[2]) as p3:
        assert p3.page_count == 2  # imagem + página em branco

    # Modo 2: A cada 3 páginas -> [3, 3, 1]
    out_every = tmp_path / "split_every"
    files_every = PdfEngine.split_pdf(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_dir=out_every,
        options=SplitOptions(
            mode=SplitMode.EVERY_N_PAGES,
            pages_per_file=3,
            file_prefix="lote",
        ),
    )
    assert len(files_every) == 3
    counts = []
    for f in files_every:
        with pymupdf.open(f) as d:
            counts.append(d.page_count)
    assert counts == [3, 3, 1]

    # Modo 3: Uma página por arquivo -> 7 arquivos
    out_single = tmp_path / "split_single"
    files_single = PdfEngine.split_pdf(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_dir=out_single,
        options=SplitOptions(mode=SplitMode.SINGLE_PAGES, file_prefix="folha"),
    )
    assert len(files_single) == 7
    for f in files_single:
        with pymupdf.open(f) as d:
            assert d.page_count == 1


def test_split_pdf_by_max_size_mb(tmp_path: Path) -> None:
    """Cria um PDF com 4 páginas pesadas (~180 KB cada) e divide em partes de máx. 0,3 MB."""
    heavy_pdf = tmp_path / "pesado.pdf"
    doc = pymupdf.open()
    for _ in range(4):
        page = doc.new_page(width=595, height=842)
        # Ruído aleatório gera JPEG não-trivial (~160-220 KB por página)
        raw_pixels = os.urandom(500 * 500 * 3)
        img = Image.frombytes("RGB", (500, 500), raw_pixels)
        img_path = tmp_path / "tmp_noise.jpg"
        img.save(img_path, format="JPEG", quality=92)
        page.insert_image(page.rect, filename=str(img_path))
    doc.save(str(heavy_pdf))
    doc.close()

    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(heavy_pdf, "#E11D48"))

    out_dir = tmp_path / "split_size"
    created = PdfEngine.split_pdf(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_dir=out_dir,
        options=SplitOptions(
            mode=SplitMode.MAX_SIZE_MB,
            max_size_mb=0.3,
            file_prefix="parte",
        ),
    )
    assert len(created) >= 2
    total_pages_out = 0
    for part in created:
        with pymupdf.open(part) as d:
            total_pages_out += d.page_count
    assert total_pages_out == 4


def test_split_pdf_cancellation_cleans_up_partials(
    sample_pdf_a: Path,
    tmp_path: Path,
) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))

    calls = 0

    def _cancel_after_first() -> bool:
        nonlocal calls
        calls += 1
        return calls > 3

    out_dir = tmp_path / "split_cancel"
    with pytest.raises(InterruptedError):
        PdfEngine.split_pdf(
            pages=ws.pages,
            documents=ws.all_registered_documents,
            output_dir=out_dir,
            options=SplitOptions(mode=SplitMode.SINGLE_PAGES, file_prefix="cancel"),
            is_cancelled=_cancel_after_first,
        )

    assert list(out_dir.glob("*")) == []


# ---------------------------------------------------------------------------
# 3. Motor PDF: Exportar Páginas como Imagens (PNG/JPEG, DPI, Rotação, Cancelamento)
# ---------------------------------------------------------------------------
def test_export_as_images_png_dpi_scaling_and_jpeg_rotation(
    sample_pdf_a: Path,
    encrypted_pdf: Path,
    sample_image: Path,
    tmp_path: Path,
) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))  # 3 págs
    ws.add_document(PdfEngine.inspect_file(encrypted_pdf, "#0D9488", password="senha123"))  # 1 pág
    ws.add_document(PdfEngine.inspect_file(sample_image, "#2563EB"))  # 1 imagem
    ws.insert_blank_page()  # 1 página em branco
    ws.rotate_pages([0], 90)  # A-1 rotacionada 90° -> paisagem

    # PNG 72 DPI vs 150 DPI
    out_72 = tmp_path / "img_72"
    files_72 = PdfEngine.export_as_images(
        pages=ws.pages[:2],
        documents=ws.all_registered_documents,
        output_dir=out_72,
        options=ImageExportOptions(image_format=ImageExportFormat.PNG, dpi=72, file_prefix="pag"),
    )
    assert [f.name for f in files_72] == ["pag_001.png", "pag_002.png"]

    with Image.open(files_72[0]) as im_rot, Image.open(files_72[1]) as im_norm:
        assert im_rot.format == "PNG"
        assert im_rot.width > im_rot.height  # rotação 90° aplicada!
        assert im_norm.height > im_norm.width
        base_w, base_h = im_norm.size

    out_150 = tmp_path / "img_150"
    files_150 = PdfEngine.export_as_images(
        pages=ws.pages[1:2],
        documents=ws.all_registered_documents,
        output_dir=out_150,
        options=ImageExportOptions(image_format=ImageExportFormat.PNG, dpi=150, file_prefix="hd"),
    )
    with Image.open(files_150[0]) as im_hd:
        # 150 / 72 ≈ 2.083x
        assert im_hd.width > base_w * 1.9
        assert im_hd.height > base_h * 1.9

    # JPEG completo (inclui PDF normal, criptografado, imagem original e página em branco)
    out_jpg = tmp_path / "img_jpg"
    progress_calls: list[tuple[int, int]] = []
    files_jpg = PdfEngine.export_as_images(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_dir=out_jpg,
        options=ImageExportOptions(
            image_format=ImageExportFormat.JPEG,
            dpi=150,
            jpeg_quality=85,
            file_prefix="foto",
        ),
        progress_cb=lambda c, t, _m: progress_calls.append((c, t)),
    )
    assert len(files_jpg) == 6
    assert all(f.suffix == ".jpg" for f in files_jpg)
    assert len(progress_calls) >= 6
    for f in files_jpg:
        with Image.open(f) as im:
            assert im.format == "JPEG"
            assert im.mode == "RGB"

    # Validação de DPI inválido
    with pytest.raises(PdfError):
        PdfEngine.export_as_images(
            pages=ws.pages[:1],
            documents=ws.all_registered_documents,
            output_dir=tmp_path / "bad_dpi",
            options=ImageExportOptions(dpi=10),
        )


def test_export_as_images_cancellation_cleans_up(
    sample_pdf_a: Path,
    tmp_path: Path,
) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))

    calls = 0

    def _cancel_midway() -> bool:
        nonlocal calls
        calls += 1
        return calls >= 2

    out_dir = tmp_path / "img_cancel"
    with pytest.raises(InterruptedError):
        PdfEngine.export_as_images(
            pages=ws.pages,
            documents=ws.all_registered_documents,
            output_dir=out_dir,
            options=ImageExportOptions(dpi=72),
            is_cancelled=_cancel_midway,
        )
    assert list(out_dir.glob("*")) == []


# ---------------------------------------------------------------------------
# 4. Workers Assíncronos & Diálogos Modernos (pytest-qt)
# ---------------------------------------------------------------------------
def test_split_and_export_images_workers(
    qtbot: QtBot,
    sample_pdf_a: Path,
    tmp_path: Path,
) -> None:
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(sample_pdf_a, "#E11D48"))

    split_done: list[list[Path]] = []
    split_worker = SplitWorker(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_dir=tmp_path / "w_split",
        options=SplitOptions(mode=SplitMode.SINGLE_PAGES, file_prefix="w"),
    )
    split_worker.succeeded.connect(split_done.append)
    split_worker.start()
    qtbot.waitUntil(lambda: len(split_done) == 1, timeout=4000)
    split_worker.wait()
    assert len(split_done[0]) == 3

    img_done: list[list[Path]] = []
    img_worker = ExportImagesWorker(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_dir=tmp_path / "w_img",
        options=ImageExportOptions(image_format=ImageExportFormat.PNG, dpi=72, file_prefix="img"),
    )
    img_worker.succeeded.connect(img_done.append)
    img_worker.start()
    qtbot.waitUntil(lambda: len(img_done) == 1, timeout=4000)
    img_worker.wait()
    assert len(img_done[0]) == 3


def test_split_and_export_images_dialogs_and_main_window_integration(
    qtbot: QtBot,
    sample_pdf_a: Path,
    tmp_path: Path,
) -> None:
    theme = ThemeManager(initial_mode=ThemeMode.DARK)
    theme.apply()

    # SplitDialog: prévia dinâmica e validação em tempo real
    split_dlg = SplitDialog(
        total_pages=6,
        initial_dir=tmp_path,
        default_prefix="relatorio",
        palette=theme.palette,
    )
    qtbot.addWidget(split_dlg)
    assert bool(split_dlg.windowFlags() & Qt.WindowType.FramelessWindowHint) is True
    assert split_dlg._confirm_btn.isEnabled() is True

    # Intervalo inválido desabilita botão
    split_dlg._ranges_input.setText("1-99")
    assert split_dlg._confirm_btn.isEnabled() is False

    # Alterna para "A cada N páginas" -> reabilita
    split_dlg._rb_every_n.setChecked(True)
    split_dlg._every_n_spin.setValue(2)
    assert split_dlg._confirm_btn.isEnabled() is True
    assert split_dlg.split_options.mode == SplitMode.EVERY_N_PAGES
    assert split_dlg.split_options.pages_per_file == 2

    # ExportImagesDialog: escopo selecionado + toggle qualidade JPEG
    img_dlg = ExportImagesDialog(
        total_pages=6,
        selected_count=2,
        initial_dir=tmp_path,
        default_prefix="relatorio",
        palette=theme.palette,
        prefer_selected=True,
    )
    qtbot.addWidget(img_dlg)
    assert img_dlg.use_selected_only is True
    assert img_dlg._quality_container.isVisible() is False

    img_dlg._rb_jpg.setChecked(True)
    assert img_dlg._quality_container.isHidden() is False
    img_dlg._quality_slider.setValue(82)
    img_dlg._dpi_combo.setCurrentIndex(2)  # 300 DPI
    opts = img_dlg.image_options
    assert opts.image_format == ImageExportFormat.JPEG
    assert opts.jpeg_quality == 82
    assert opts.dpi == 300

    # Integração na MainWindow
    settings = AppSettings()
    window = MainWindow(theme_manager=theme, settings=settings)
    qtbot.addWidget(window)
    window.show()

    # Botões desabilitados com workspace vazio
    assert window._split_btn.isEnabled() is False
    assert window._images_btn.isEnabled() is False

    # Após importar PDF, botões habilitam
    window.import_files([sample_pdf_a])
    assert window._split_btn.isEnabled() is True
    assert window._images_btn.isEnabled() is True

    # Verifica que a barra superior não extrapola a largura da janela (default e largura mínima)
    assert window._close_btn.geometry().right() <= window.width()
    window.resize(960, 560)
    qtbot.wait(20)
    assert window._close_btn.geometry().right() <= window.width()

    # Execução real via MainWindow._start_split e _start_export_images (gera arquivos + Toast)
    split_out = tmp_path / "ui_split"
    window._start_split(
        output_dir=split_out,
        options=SplitOptions(mode=SplitMode.EVERY_N_PAGES, pages_per_file=2, file_prefix="ui"),
    )
    assert sorted(p.name for p in split_out.glob("*.pdf")) == ["ui_01.pdf", "ui_02.pdf"]
    assert window._toast.isVisible() is True
    window._toast.dismiss()

    img_out = tmp_path / "ui_imgs"
    window._start_export_images(
        pages=window._workspace.pages[:2],
        output_dir=img_out,
        options=ImageExportOptions(image_format=ImageExportFormat.PNG, dpi=72, file_prefix="uimg"),
    )
    assert sorted(p.name for p in img_out.glob("*.png")) == ["uimg_001.png", "uimg_002.png"]
    assert window._toast.isVisible() is True
    window._toast.dismiss()

    window._workspace.mark_saved()
    window.close()
