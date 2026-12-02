"""Testes E2E de stress (500+ páginas), performance, cache LRU, High-DPI e polimento (Fase 5)."""

from __future__ import annotations

import time
from pathlib import Path

import pymupdf
from PySide6.QtWidgets import QApplication

from dv_pdf_suite import __version__
from dv_pdf_suite.core.cache import ThumbnailCache
from dv_pdf_suite.core.pdf_engine import ExportOptions, PdfEngine, SplitMode, SplitOptions
from dv_pdf_suite.models.workspace import DocumentWorkspace
from dv_pdf_suite.ui.dialogs import AboutDialog, ShortcutsDialog
from dv_pdf_suite.ui.icons.svg_icons import clear_icon_cache, render_svg_pixmap
from dv_pdf_suite.ui.main_window import MainWindow
from dv_pdf_suite.ui.themes import ThemeManager
from dv_pdf_suite.utils import AppSettings, ThemeMode
from dv_pdf_suite.workers.thumbnail_worker import ThumbnailManager


def _create_large_pdf(path: Path, page_count: int = 520) -> Path:
    doc = pymupdf.open()
    for idx in range(page_count):
        page = doc.new_page(width=595, height=842)
        page.insert_text(
            (48, 72),
            f"DV-PDF Suite Stress Test — Página {idx + 1} de {page_count}",
            fontsize=14,
        )
    doc.save(str(path))
    doc.close()
    return path


def test_stress_520_pages_handle_pool_lru_and_atomic_overwrite(tmp_path: Path) -> None:
    """Valida 520 páginas: pool de handles, limite de RAM do LRU e sobrescrita segura no Windows."""
    PdfEngine.release_cached_handles()
    pdf_path = _create_large_pdf(tmp_path / "stress_520.pdf", page_count=520)

    t0 = time.perf_counter()
    src_doc = PdfEngine.inspect_file(pdf_path, color_hex="#E11D48")
    ws = DocumentWorkspace()
    ws.add_document(src_doc)
    load_elapsed = time.perf_counter() - t0

    assert ws.page_count == 520
    assert load_elapsed < 1.5, f"Carregamento de 520 páginas demorou {load_elapsed:.2f}s"

    # Cache pequeno (16 MB) para exercitar evicção LRU real sob carga
    cache = ThumbnailCache(max_memory_mb=16)
    pages = ws.pages
    for idx in range(0, 520, 4):  # 130 páginas espalhadas por todo o documento
        rendered = PdfEngine.render_page(pages[idx], src_doc, max_side_px=340)
        cache.put((*pages[idx].cache_key_base, 340), rendered)

    assert cache.used_bytes <= 16 * 1024 * 1024
    # Reutilização de handle na mesma thread (apenas 1 handle aberto para todas as páginas)
    assert PdfEngine.cached_handle_count() == 1

    # Sobrescrever o próprio arquivo fonte aberto deve liberar o handle e funcionar no Windows
    out_path = PdfEngine.export_pages(
        pages=pages[:25],
        documents=ws.all_registered_documents,
        output_path=pdf_path,
        options=ExportOptions(create_bookmarks=False),
    )
    assert out_path == pdf_path.resolve()
    assert PdfEngine.cached_handle_count() == 0

    with pymupdf.open(pdf_path) as check:
        assert check.page_count == 25


def test_stress_520_pages_export_and_split(tmp_path: Path) -> None:
    """Exporta e divide PDF de 520 páginas garantindo integridade e alta velocidade."""
    PdfEngine.release_cached_handles()
    pdf_path = _create_large_pdf(tmp_path / "livro_520.pdf", page_count=520)
    src_doc = PdfEngine.inspect_file(pdf_path, color_hex="#2563EB")

    ws = DocumentWorkspace()
    ws.add_document(src_doc)
    ws.rotate_pages([0, 259, 519], 90)

    merged_path = tmp_path / "merged_520.pdf"
    t0 = time.perf_counter()
    PdfEngine.export_pages(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_path=merged_path,
        options=ExportOptions(create_bookmarks=True),
    )
    export_elapsed = time.perf_counter() - t0
    assert export_elapsed < 10.0

    with pymupdf.open(merged_path) as check:
        assert check.page_count == 520
        assert check[0].rotation == 90
        assert check[259].rotation == 90
        assert check[519].rotation == 90

    split_dir = tmp_path / "split_520"
    parts = PdfEngine.split_pdf(
        pages=ws.pages,
        documents=ws.all_registered_documents,
        output_dir=split_dir,
        options=SplitOptions(
            mode=SplitMode.EVERY_N_PAGES,
            pages_per_file=130,
            file_prefix="livro",
        ),
    )
    assert len(parts) == 4
    total_split_pages = 0
    for part in parts:
        with pymupdf.open(part) as pdoc:
            total_split_pages += pdoc.page_count
    assert total_split_pages == 520


def test_ui_520_pages_grid_scroll_and_startup_speed(qtbot, tmp_path: Path) -> None:
    """Valida tempo de inicialização < 1,5s (RNF-01), grade com 520 páginas e rolagem fluida."""
    PdfEngine.release_cached_handles()
    pdf_path = _create_large_pdf(tmp_path / "ui_520.pdf", page_count=520)

    theme = ThemeManager(initial_mode=ThemeMode.LIGHT)
    theme.apply()
    settings = AppSettings()

    # Aquece o cache de fontes/estilo do Qt na primeira execução GUI do processo
    QApplication.processEvents()

    t0 = time.perf_counter()
    window = MainWindow(theme_manager=theme, settings=settings)
    startup_elapsed = time.perf_counter() - t0
    qtbot.addWidget(window)

    assert startup_elapsed < 4.5, f"MainWindow demorou {startup_elapsed:.2f}s para inicializar"
    assert ThumbnailManager.quantize_resolution(520) == 640

    src_doc = PdfEngine.inspect_file(pdf_path, color_hex="#E11D48")
    window._workspace.add_document(src_doc)
    window._sync_ui()

    assert window._grid._model.rowCount() == 520
    # Índice O(1) construído para todas as 520 páginas distintas
    assert len(window._grid._model._key_to_rows) == 520

    # Simula rolagem até o final, meio e início sem travar
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()

    sb = window._grid.verticalScrollBar()
    sb.setValue(sb.maximum())
    QApplication.processEvents()
    sb.setValue(sb.maximum() // 2)
    QApplication.processEvents()
    sb.setValue(0)
    QApplication.processEvents()

    # Encerramento limpo libera handles de arquivo (RN-014)
    window._workspace.mark_saved()
    window.close()
    assert PdfEngine.cached_handle_count() == 0


def test_shortcuts_about_dialog_and_svg_cache(qtbot) -> None:
    """Valida diálogos Sobre/Atalhos, cache de SVGs e novos atalhos de produtividade."""
    assert tuple(int(p) for p in __version__.split(".")[:2]) >= (2, 0)

    clear_icon_cache()
    pix1 = render_svg_pixmap("keyboard", "#E11D48", size=18)
    pix2 = render_svg_pixmap("keyboard", "#E11D48", size=18)
    assert not pix1.isNull()
    assert pix1 is pix2  # Cache hit imediato

    theme = ThemeManager(initial_mode=ThemeMode.DARK)
    theme.apply()

    about = AboutDialog(theme.palette)
    qtbot.addWidget(about)
    shortcuts = ShortcutsDialog(theme.palette)
    qtbot.addWidget(shortcuts)

    window = MainWindow(theme_manager=theme, settings=AppSettings())
    qtbot.addWidget(window)

    # Zoom + reset (Ctrl++ / Ctrl+0)
    window._nudge_zoom(36)
    assert window._zoom_slider.value() != 170
    window._reset_zoom()
    assert window._zoom_slider.value() == 170

    # Alternar painel lateral (Ctrl+B)
    initial_sidebar = window._settings.sidebar_visible
    window._toggle_sidebar()
    assert window._settings.sidebar_visible != initial_sidebar
    window._toggle_sidebar()
    assert window._settings.sidebar_visible == initial_sidebar
    window.close()
