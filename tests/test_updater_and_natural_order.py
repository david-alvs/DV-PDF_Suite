"""Testes da ordenação natural Windows, atualizador híbrido, rollback e tela de novidades."""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

import main as bootstrap_main
from dv_pdf_suite import __version__
from dv_pdf_suite.changelog import format_release_notes_markdown, get_release_notes
from dv_pdf_suite.ui.dialogs import AboutDialog, UpdateDialog, WhatsNewDialog
from dv_pdf_suite.ui.main_window import MainWindow
from dv_pdf_suite.ui.themes.theme_manager import LIGHT_PALETTE, ThemeManager
from dv_pdf_suite.utils.natural_sort import sort_explorer_batch
from dv_pdf_suite.utils.settings import AppSettings, ThemeMode, default_documents_directory
from dv_pdf_suite.utils.updater import (
    ACTIVE_PATCH_META_FILE,
    PENDING_BOOT_FLAG_FILE,
    UpdateCheckResult,
    UpdateInfo,
    UpdateIntegrityError,
    UpdateStrategy,
    compute_sha256,
    is_newer_version,
    mark_patch_boot_healthy,
    parse_version,
    select_update_from_release,
    stage_zip_patch,
)
from dv_pdf_suite.utils.windows_integration import _win32_select_file_in_explorer


def _isolated_settings(tmp_path: Path) -> AppSettings:
    return AppSettings(QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat))


def test_sort_explorer_batch_fixes_wraparound_and_natural_numbers(tmp_path: Path) -> None:
    """Corrige rotação cíclica do Explorer no Drag & Drop e ordena números naturalmente."""
    # Simula arrastar pelo 3º arquivo (Explorer envia [3, 4, 10, 1, 2])
    raw = [
        tmp_path / "doc3.pdf",
        tmp_path / "doc4.pdf",
        tmp_path / "doc10.pdf",
        tmp_path / "doc1.pdf",
        tmp_path / "doc2.pdf",
    ]
    ordered = sort_explorer_batch(raw)
    assert [p.name for p in ordered] == [
        "doc1.pdf",
        "doc2.pdf",
        "doc3.pdf",
        "doc4.pdf",
        "doc10.pdf",
    ]
    assert sort_explorer_batch([tmp_path / "unico.pdf"]) == [tmp_path / "unico.pdf"]


def test_hybrid_update_strategy_selection() -> None:
    """Deve escolher PATCH_ZIP quando compatível e cair para FULL_INSTALLER/RELEASE_PAGE."""
    assert parse_version("v2.1.0") == (2, 1, 0)
    assert is_newer_version("2.2.0", "2.1.0") is True
    assert is_newer_version("2.1.0", "2.1.0") is False

    patch_sha = "a" * 64
    inst_sha = "b" * 64
    payload = {
        "tag_name": "v2.2.0",
        "name": "DV-PDF Suite v2.2.0",
        "html_url": "https://github.com/david-alvs/DV-PDF_Suite/releases/tag/v2.2.0",
        "body": "- Novidade incrível",
        "assets": [
            {
                "name": "dv_pdf_suite_patch_v2.2.0.zip",
                "browser_download_url": "https://example.com/patch.zip",
                "size": 180_000,
            },
            {
                "name": "DV-PDF_Suite_Setup_v2.2.0.exe",
                "browser_download_url": "https://example.com/setup.exe",
                "size": 75_000_000,
            },
        ],
    }
    manifest = {
        "version": "2.2.0",
        "min_base_version": "2.1.0",
        "release_notes": "## Novidades v2.2.0",
        "patch": {"filename": "dv_pdf_suite_patch_v2.2.0.zip", "sha256": patch_sha},
        "installer": {"filename": "DV-PDF_Suite_Setup_v2.2.0.exe", "sha256": inst_sha},
    }

    # Caso 1: Base compatível (2.1.0 >= 2.1.0) + onedir -> escolhe PATCH_ZIP (~180 KB)
    res_patch = select_update_from_release(
        payload,
        current_version="2.1.0",
        base_binary_version="2.1.0",
        patch_capable=True,
        manifest=manifest,
    )
    assert res_patch.update_available is True
    assert res_patch.info is not None
    assert res_patch.info.strategy == UpdateStrategy.PATCH_ZIP
    assert res_patch.info.expected_sha256 == patch_sha

    # Caso 2: Base antiga (2.0.0 < 2.1.0) -> exige FULL_INSTALLER
    res_inst = select_update_from_release(
        payload,
        current_version="2.0.0",
        base_binary_version="2.0.0",
        patch_capable=True,
        manifest=manifest,
    )
    assert res_inst.info is not None
    assert res_inst.info.strategy == UpdateStrategy.FULL_INSTALLER
    assert res_inst.info.expected_sha256 == inst_sha

    # Caso 3: force_installer=True -> exige FULL_INSTALLER mesmo com base atual
    res_forced = select_update_from_release(
        payload,
        current_version="2.1.0",
        base_binary_version="2.1.0",
        patch_capable=True,
        manifest={**manifest, "force_installer": True},
    )
    assert res_forced.info is not None
    assert res_forced.info.strategy == UpdateStrategy.FULL_INSTALLER

    # Caso 4: Sem assets binários -> RELEASE_PAGE
    res_page = select_update_from_release(
        {**payload, "assets": []},
        current_version="2.1.0",
        base_binary_version="2.1.0",
        patch_capable=True,
    )
    assert res_page.info is not None
    assert res_page.info.strategy == UpdateStrategy.RELEASE_PAGE


def test_patch_staging_sha256_activation_and_auto_rollback(tmp_path: Path) -> None:
    """Valida integridade SHA-256, ativação no meta_path, healthcheck e rollback automático."""
    updates_dir = tmp_path / "updates"
    raw_zip = tmp_path / "dv_pdf_suite_patch_v9.9.9.zip"
    with zipfile.ZipFile(raw_zip, "w") as zf:
        zf.writestr("dv_pdf_suite/__init__.py", '__version__ = "9.9.9"\n')

    good_sha = compute_sha256(raw_zip)

    # SHA-256 incorreto deve ser rejeitado
    with pytest.raises(UpdateIntegrityError):
        stage_zip_patch(
            raw_zip,
            version="9.9.9",
            expected_sha256="0" * 64,
            updates_dir=updates_dir,
        )

    meta_path = stage_zip_patch(
        raw_zip,
        version="9.9.9",
        expected_sha256=good_sha,
        base_binary_version="2.1.0",
        updates_dir=updates_dir,
    )
    assert meta_path.is_file()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["version"] == "9.9.9"

    # Ativação normal cria pending_boot.flag e instala finder no topo de sys.meta_path
    finder = bootstrap_main.activate_staged_patch(updates_dir=updates_dir, base_version="2.1.0")
    assert finder is not None
    assert sys.meta_path[0] is finder
    assert (updates_dir / PENDING_BOOT_FLAG_FILE).is_file()

    # Remove finder da memória de teste (mantendo pending_boot.flag para simular crash no boot)
    sys.meta_path.remove(finder)

    # Próximo boot encontra pending_boot.flag -> executa rollback automático!
    finder_after_crash = bootstrap_main.activate_staged_patch(
        updates_dir=updates_dir, base_version="2.1.0"
    )
    assert finder_after_crash is None
    assert not (updates_dir / ACTIVE_PATCH_META_FILE).exists()
    assert not (updates_dir / PENDING_BOOT_FLAG_FILE).exists()

    # Re-estagia e valida fluxo saudável (mark_patch_boot_healthy limpa pending_boot.flag)
    stage_zip_patch(
        raw_zip,
        version="9.9.9",
        expected_sha256=good_sha,
        base_binary_version="2.1.0",
        updates_dir=updates_dir,
    )
    finder2 = bootstrap_main.activate_staged_patch(updates_dir=updates_dir, base_version="2.1.0")
    assert finder2 is not None
    mark_patch_boot_healthy(updates_dir=updates_dir)
    assert not (updates_dir / PENDING_BOOT_FLAG_FILE).exists()
    sys.meta_path.remove(finder2)

    # Se o usuário instalar versão base >= 9.9.9, o patch obsoleto é descartado automaticamente
    assert (
        bootstrap_main.activate_staged_patch(updates_dir=updates_dir, base_version="9.9.9") is None
    )
    assert not (updates_dir / ACTIVE_PATCH_META_FILE).exists()


def test_whats_new_update_dialog_and_discreet_corner_badge(qtbot, tmp_path: Path) -> None:
    """Valida tela de novidades, diálogo de atualização e badge discreto no canto da janela."""
    entry = get_release_notes(__version__)
    assert entry.version == __version__
    assert len(entry.highlights) >= 2
    assert f"v{__version__}" in format_release_notes_markdown(__version__)

    whats_new_first = WhatsNewDialog(LIGHT_PALETTE, version=__version__, is_first_install=True)
    qtbot.addWidget(whats_new_first)
    whats_new_upd = WhatsNewDialog(LIGHT_PALETTE, version=__version__, is_first_install=False)
    qtbot.addWidget(whats_new_upd)

    info = UpdateInfo(
        version="2.2.0",
        release_name="DV-PDF Suite v2.2.0",
        release_notes="## Novidades\n- Melhoria de teste",
        release_url="https://github.com/david-alvs/DV-PDF_Suite/releases/tag/v2.2.0",
        published_at="2026-12-02T12:00:00Z",
        strategy=UpdateStrategy.PATCH_ZIP,
        download_url="https://example.com/patch.zip",
        asset_name="dv_pdf_suite_patch_v2.2.0.zip",
        asset_size_bytes=190_000,
        expected_sha256="a" * 64,
        min_base_version="2.1.0",
    )
    upd_dlg = UpdateDialog(info, LIGHT_PALETTE)
    qtbot.addWidget(upd_dlg)
    assert "Atualizar agora" in upd_dlg._action_btn.text()

    settings = _isolated_settings(tmp_path)
    theme = ThemeManager(initial_mode=ThemeMode.LIGHT)
    win = MainWindow(theme_manager=theme, settings=settings)
    qtbot.addWidget(win)
    win.show()

    about = AboutDialog(theme.palette, settings=settings, on_check_updates=lambda: None)
    qtbot.addWidget(about)

    # Inicialmente badge discreto oculto
    assert not win._update_pill_btn.isVisible()

    # Ao detectar atualização, badge discreto aparece no canto da barra inferior
    win._manual_update_check = False
    win._on_update_checked(
        UpdateCheckResult(
            current_version=__version__,
            latest_version="2.2.0",
            update_available=True,
            info=info,
        )
    )
    assert win._update_pill_btn.isVisible()
    assert "2.2.0" in win._update_pill_btn.text()

    # Quando já está atualizado, badge fica oculto
    win._on_update_checked(
        UpdateCheckResult(
            current_version=__version__,
            latest_version=__version__,
            update_available=False,
            info=None,
        )
    )
    assert not win._update_pill_btn.isVisible()
    win.close()


def test_default_documents_directory_and_win32_reveal_special_paths(tmp_path: Path) -> None:
    """Pasta padrão deve ser Documentos (lembrando última pasta) e reveal deve aceitar vírgulas."""
    settings = _isolated_settings(tmp_path)
    docs_dir = default_documents_directory()
    assert docs_dir.is_dir()
    assert Path(settings.last_directory) == docs_dir

    # Ao salvar uma pasta válida, lembra dela; se a pasta sumir, volta para Documentos
    custom_dir = tmp_path / "Pasta com Espaços, Vírgula & Ação (1)"
    custom_dir.mkdir()
    saved_pdf = custom_dir / "Relatório, Final (v2).pdf"
    saved_pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")

    settings.last_directory = saved_pdf
    assert Path(settings.last_directory) == custom_dir

    if sys.platform == "win32":
        assert _win32_select_file_in_explorer(saved_pdf, _dry_run=True) is True

    saved_pdf.unlink()
    custom_dir.rmdir()
    assert Path(settings.last_directory) == docs_dir
