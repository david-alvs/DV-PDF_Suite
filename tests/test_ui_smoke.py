"""Testes de interface (pytest-qt) garantindo moldura própria, live drag, Toast e Splash."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from dv_pdf_suite.ui.dialogs import SplashScreen
from dv_pdf_suite.ui.main_window import MainWindow
from dv_pdf_suite.ui.themes import ThemeManager
from dv_pdf_suite.utils import AppSettings, ThemeMode
from dv_pdf_suite.workers import ImportWorker


def test_main_window_lifecycle_frameless_live_drag_and_toast(
    qtbot: QtBot,
    sample_pdf_a: Path,
    sample_image: Path,
) -> None:
    settings = AppSettings()
    theme = ThemeManager(initial_mode=ThemeMode.DARK)
    theme.apply()

    assert theme.palette.accent == "#E11D48"

    window = MainWindow(theme_manager=theme, settings=settings)
    qtbot.addWidget(window)

    # Nenhuma janela/caixinha solta deve piscar visível antes de window.show()
    stray_visible = [w for w in QApplication.topLevelWidgets() if w.isVisible()]
    assert stray_visible == []

    window.show()

    # Moldura própria sem barra nativa do Windows
    assert bool(window.windowFlags() & Qt.WindowType.FramelessWindowHint) is True

    # Inicialmente exibe Empty State (índice 0)
    assert window._stack.currentIndex() == 0

    # Importa PDF (3 págs) + Imagem (1 pág)
    window.import_files([sample_pdf_a, sample_image])
    assert window._stack.currentIndex() == 1
    assert window._workspace.page_count == 4
    assert window._grid.model().rowCount() == 4

    # Reordenação dinâmica em tempo real (arrasta página 0 para posição 2)
    first_page_id = window._workspace.pages[0].id
    model = window._grid._model
    model.begin_live_drag([0])
    assert model.is_live_dragging is True
    assert model.update_live_drag(2) is True
    final_pages, new_rows = model.finish_live_drag(commit=True)
    assert final_pages is not None
    assert new_rows == [2]
    window._commit_live_reorder(final_pages, new_rows)
    assert window._workspace.pages[2].id == first_page_id

    # Undo restaura a ordem original com um único passo
    window.undo()
    assert window._workspace.pages[0].id == first_page_id

    # Seleciona páginas 0 e 1 -> barra contextual aparece
    window._grid.select_rows([0, 1])
    assert window._selection_bar.isVisible() is True

    # Rotaciona, exclui e desfaz
    window._rotate_selected(90)
    assert window._workspace.pages[0].rotation == 90
    window._delete_selected()
    assert window._workspace.page_count == 2
    window.undo()
    assert window._workspace.page_count == 4

    # Toast moderno substitui QMessageBox ao salvar
    window._toast.show_toast(
        title="PDF salvo com sucesso!",
        message=str(sample_pdf_a),
        tone="success",
        action_label="Abrir pasta",
        action_callback=lambda: None,
    )
    assert window._toast.isVisible() is True
    window._toast.dismiss()

    # Alterna tema Claro/Escuro sem erros
    theme.toggle_light_dark()
    assert theme.is_dark is False
    assert theme.palette.accent == "#E11D48"

    # Abertura maximizada atualiza estado da janela e remove borda externa da moldura
    window._workspace.mark_saved()
    window.showMaximized()
    qtbot.wait(30)
    assert window.isMaximized() is True
    assert window._shell.property("windowMaximized") is True

    window.close()


def test_splash_screen_initializes_cleanly(qtbot: QtBot) -> None:
    theme = ThemeManager(initial_mode=ThemeMode.DARK)
    theme.apply()
    splash = SplashScreen(palette=theme.palette)
    qtbot.addWidget(splash)
    assert bool(splash.windowFlags() & Qt.WindowType.FramelessWindowHint) is True
    splash.close()


def test_import_worker_reports_progress_and_handles_encrypted(
    qtbot: QtBot,
    sample_pdf_a: Path,
    encrypted_pdf: Path,
) -> None:
    progress_steps: list[tuple[int, int, str]] = []
    results: list[object] = []

    worker = ImportWorker(
        paths=[sample_pdf_a, encrypted_pdf],
        colors=["#E11D48", "#0D9488"],
    )
    worker.progress.connect(lambda c, t, m: progress_steps.append((c, t, m)))
    worker.completed.connect(results.append)
    worker.start()
    qtbot.waitUntil(lambda: len(results) == 1, timeout=4000)
    worker.wait()

    batch = results[0]
    assert len(batch.documents) == 1  # type: ignore[attr-defined]
    assert batch.password_required == [encrypted_pdf]  # type: ignore[attr-defined]
    assert len(progress_steps) >= 2


def test_sidebar_long_filename_does_not_overflow(
    qtbot: QtBot,
    tmp_path: Path,
) -> None:
    from tests.conftest import create_sample_pdf

    long_pdf = create_sample_pdf(
        tmp_path / "Fluxo_do_Candidato_Atualizado_Versao_Final_Muito_Longa_2026.pdf",
        ["P1"],
    )
    settings = AppSettings()
    theme = ThemeManager(initial_mode=ThemeMode.DARK)
    theme.apply()

    window = MainWindow(theme_manager=theme, settings=settings)
    qtbot.addWidget(window)
    window.show()
    window.import_files([long_pdf])
    qtbot.wait(30)

    # Garante que o container interno dos cards não extrapola a largura visível da sidebar
    assert window._sidebar._list_container.width() <= window._sidebar.width()

    window._workspace.mark_saved()
    window.close()
