"""Testes das melhorias de UX: preview contínuo, Ctrl+Shift+Setas, Aero Snap, ordem e IPC."""

from __future__ import annotations

import ctypes
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pymupdf
from PIL import Image
from PySide6.QtCore import Qt

from dv_pdf_suite.core.pdf_engine import PdfEngine
from dv_pdf_suite.models.workspace import DocumentWorkspace
from dv_pdf_suite.ui.dialogs.preview_dialog import PreviewDialog
from dv_pdf_suite.ui.main_window import MainWindow
from dv_pdf_suite.ui.themes.theme_manager import LIGHT_PALETTE, ThemeManager
from dv_pdf_suite.utils.settings import AppSettings, ThemeMode
from dv_pdf_suite.utils.single_instance import SingleInstanceBridge, parse_cli_args
from dv_pdf_suite.utils.win32_file_dialog import SelectionOrderTracker, _open_files_win32_ordered
from dv_pdf_suite.utils.win32_window import (
    GWL_STYLE,
    WS_CAPTION,
    WS_MAXIMIZEBOX,
    WS_MINIMIZEBOX,
    WS_SYSMENU,
    WS_THICKFRAME,
)
from dv_pdf_suite.utils.windows_integration import (
    APPLIES_TO_QUERY,
    CONTEXT_MENU_EXTENSIONS,
    build_context_menu_commands,
)


def _make_pdf(path: Path, num_pages: int) -> Path:
    doc = pymupdf.open()
    try:
        for i in range(num_pages):
            page = doc.new_page(width=595, height=842)
            page.insert_text((72, 100), f"Página {i + 1}", fontsize=22)
        doc.save(str(path))
    finally:
        doc.close()
    return path


def _make_png(path: Path) -> Path:
    img = Image.new("RGB", (200, 140), color=(225, 29, 72))
    img.save(path)
    return path


def test_preview_dialog_continuous_scroll_and_rotation_shortcuts(qtbot, tmp_path: Path) -> None:
    """PreviewDialog deve rolar continuamente entre páginas e rotacionar com Ctrl+Shift+Setas."""
    pdf_path = _make_pdf(tmp_path / "multi.pdf", 6)
    ws = DocumentWorkspace()
    ws.add_document(PdfEngine.inspect_file(pdf_path, color_hex="#E11D48"))

    dlg = PreviewDialog(ws, initial_index=0, palette=LIGHT_PALETTE)
    qtbot.addWidget(dlg)
    dlg.show()
    qtbot.wait(50)

    # Todas as 6 páginas devem estar dispostas verticalmente no canvas contínuo
    rects = dlg._canvas.page_rects
    assert len(rects) == 6
    for i in range(5):
        assert rects[i + 1].top() > rects[i].bottom()

    # Rola continuamente pela barra vertical até a 4ª página sem clicar em "Próxima"
    sb = dlg._scroll.verticalScrollBar()
    assert sb.maximum() > 0
    sb.setValue(rects[3].top())
    qtbot.wait(30)
    assert dlg.current_page_index == 3
    assert "Página 4 de 6" in dlg._title_lbl.text()

    # Conecta sinal de rotação ao workspace e testa Ctrl+Shift+Setas no PreviewDialog
    rotations: list[tuple[int, int]] = []

    def _apply_rot(idx: int, deg: int) -> None:
        rotations.append((idx, deg))
        ws.rotate_pages([idx], deg)

    dlg.rotate_page_requested.connect(_apply_rot)

    ctrl_shift = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
    qtbot.keyClick(dlg, Qt.Key.Key_Right, ctrl_shift)
    assert rotations[-1] == (3, 90)
    assert ws.pages[3].rotation == 90

    qtbot.keyClick(dlg, Qt.Key.Key_Left, ctrl_shift)
    assert rotations[-1] == (3, -90)
    assert ws.pages[3].rotation == 0

    qtbot.keyClick(dlg, Qt.Key.Key_Up, ctrl_shift)
    assert rotations[-1] == (3, 180)
    assert ws.pages[3].rotation == 180

    dlg.close()


def test_grid_ctrl_shift_arrow_rotates_selected_pages(qtbot, tmp_path: Path) -> None:
    """Ctrl+Shift+Setas deve rotacionar páginas selecionadas na grade sem alterar a seleção."""
    pdf_path = _make_pdf(tmp_path / "rot.pdf", 3)
    settings = AppSettings()
    theme = ThemeManager(initial_mode=ThemeMode.LIGHT)
    win = MainWindow(theme_manager=theme, settings=settings)
    qtbot.addWidget(win)
    win.show()

    win.import_files([pdf_path])
    win._grid.select_rows([0, 2])
    win._grid.setFocus()
    qtbot.wait(30)

    ctrl_shift = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier

    qtbot.keyClick(win._grid, Qt.Key.Key_Right, ctrl_shift)
    assert [p.rotation for p in win._workspace.pages] == [90, 0, 90]
    assert win._grid.selected_rows() == [0, 2]

    qtbot.keyClick(win._grid, Qt.Key.Key_Left, ctrl_shift)
    assert [p.rotation for p in win._workspace.pages] == [0, 0, 0]
    assert win._grid.selected_rows() == [0, 2]

    qtbot.keyClick(win._grid, Qt.Key.Key_Down, ctrl_shift)
    assert [p.rotation for p in win._workspace.pages] == [180, 0, 180]
    assert win._grid.selected_rows() == [0, 2]

    win._workspace.mark_saved()
    win.close()


def test_main_window_aero_snap_and_half_screen_responsive_width(qtbot) -> None:
    """MainWindow deve habilitar estilos Win32 de Aero Snap e suportar meia tela (640px)."""
    settings = AppSettings()
    theme = ThemeManager(initial_mode=ThemeMode.LIGHT)
    win = MainWindow(theme_manager=theme, settings=settings)
    qtbot.addWidget(win)
    win.show()
    qtbot.wait(40)

    assert win.minimumWidth() <= 640

    # Testa redimensionamento para meia tela (ex.: metade de 1366px ou 1920px @ 150%)
    win.resize(640, 560)
    qtbot.wait(30)
    assert win.width() <= 650
    assert win._toolbar_tier == 2
    assert not win._ver_badge.isVisible()

    # Botão de fechar não pode ser tratado como área arrastável de legenda
    close_center = win._close_btn.mapTo(win, win._close_btn.rect().center())
    assert not win._is_title_bar_caption_point(float(close_center.x()), float(close_center.y()))

    if sys.platform == "win32":
        hwnd = int(win.winId())
        user32 = ctypes.windll.user32
        getter = (
            user32.GetWindowLongPtrW
            if ctypes.sizeof(ctypes.c_void_p) == 8
            else user32.GetWindowLongW
        )
        getter.argtypes = [ctypes.c_void_p, ctypes.c_int]
        getter.restype = ctypes.c_ssize_t
        style = getter(hwnd, GWL_STYLE)
        expected = WS_THICKFRAME | WS_CAPTION | WS_MAXIMIZEBOX | WS_MINIMIZEBOX | WS_SYSMENU
        assert (style & expected) == expected

    win.close()


def test_selection_order_tracker_and_win32_com_setup() -> None:
    """Rastreador deve manter ordem de clique (incluindo desmarcar/remarcar e trocar pasta)."""
    tracker = SelectionOrderTracker()
    tracker.update(["C:\\docs\\c.pdf"])
    tracker.update(["C:\\docs\\a.pdf", "C:\\docs\\c.pdf"])
    tracker.update(["C:\\docs\\a.pdf", "C:\\docs\\b.pdf", "C:\\docs\\c.pdf"])
    # Desmarca 'a.pdf' e remarca por último
    tracker.update(["C:\\docs\\b.pdf", "C:\\docs\\c.pdf"])
    tracker.update(["C:\\docs\\a.pdf", "C:\\docs\\b.pdf", "C:\\docs\\c.pdf"])

    final_sorted_by_windows = ["C:\\docs\\a.pdf", "C:\\docs\\b.pdf", "C:\\docs\\c.pdf"]
    assert tracker.reconcile(final_sorted_by_windows) == [
        "C:\\docs\\c.pdf",
        "C:\\docs\\b.pdf",
        "C:\\docs\\a.pdf",
    ]

    # Troca de pasta limpa o histórico
    tracker.reset()
    assert tracker.reconcile(["C:\\other\\1.png", "C:\\other\\2.png"]) == [
        "C:\\other\\1.png",
        "C:\\other\\2.png",
    ]

    if sys.platform == "win32":
        assert (
            _open_files_win32_ordered(
                0,
                "Teste",
                ".",
                [("Documentos e Imagens", "*.pdf;*.png;*.jpg")],
                _dry_run=True,
            )
            == []
        )


def test_single_instance_ipc_same_vs_separate_and_context_menu(qtbot, tmp_path: Path) -> None:
    """IPC --same-instance encaminha arquivos; --new-window abre separado; menu cobre imagens."""
    pdf1 = _make_pdf(tmp_path / "doc1.pdf", 1)
    img1 = _make_png(tmp_path / "foto1.png")

    cli_same = parse_cli_args(["--same-instance", str(pdf1), str(img1)])
    assert cli_same.same_instance is True
    assert cli_same.files == [pdf1, img1]

    cli_sep = parse_cli_args(["--new-window", str(img1), str(pdf1)])
    assert cli_sep.same_instance is False
    assert cli_sep.files == [img1, pdf1]

    server_name = f"DV-PDF-Suite-Test-{uuid4().hex}"
    primary = SingleInstanceBridge(server_name=server_name, debounce_ms=40)

    received: list[list[Path]] = []
    primary.files_received.connect(received.append)

    try:
        # 1ª instância assume o servidor IPC
        assert primary.try_forward_or_listen([pdf1], same_instance=True) is False
        assert primary.is_listening
        primary.mark_receiver_ready()

        # 2ª chamada em processo separado (real IPC cross-processo com --same-instance)
        src_dir = str(Path(__file__).resolve().parents[1] / "src")
        client_code = (
            f"import sys; sys.path.insert(0, {src_dir!r}); from pathlib import Path; "
            "from PySide6.QtCore import QCoreApplication; "
            "from dv_pdf_suite.utils.single_instance import SingleInstanceBridge; "
            "app = QCoreApplication([]); "
            "same = sys.argv[2] == '1'; "
            "b = SingleInstanceBridge(server_name=sys.argv[1], debounce_ms=40); "
            "res = b.try_forward_or_listen([Path(p) for p in sys.argv[3:]], same_instance=same); "
            "print('RESULT', int(res), int(b.is_listening)); "
            "b.close()"
        )

        proc1 = subprocess.Popen(
            [sys.executable, "-c", client_code, server_name, "1", str(img1), str(pdf1)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        qtbot.waitUntil(lambda: len(received) == 1 and proc1.poll() is not None, timeout=10000)
        out1, err1 = proc1.communicate(timeout=2)
        assert proc1.returncode == 0, err1
        assert "RESULT 1 0" in out1
        # Lotes simultâneos via IPC são ordenados naturalmente (doc1.pdf antes de foto1.png)
        assert received[0] == [pdf1, img1]

        # Chamada com --new-window (same_instance=False) NÃO encaminha e permite nova janela
        proc2 = subprocess.Popen(
            [sys.executable, "-c", client_code, server_name, "0", str(pdf1)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        qtbot.waitUntil(lambda: proc2.poll() is not None, timeout=10000)
        out2, err2 = proc2.communicate(timeout=2)
        assert proc2.returncode == 0, err2
        assert "RESULT 0 0" in out2
    finally:
        primary.close()

    # Verifica cobertura de PDF e todas as imagens no menu de contexto e no installer.iss
    for ext in (".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"):
        assert ext in CONTEXT_MENU_EXTENSIONS
        assert f'System.FileExtension:="{ext}"' in APPLIES_TO_QUERY

    same_cmd, sep_cmd = build_context_menu_commands(Path(r"C:\Apps\DV-PDF_Suite.exe"))
    assert "--same-instance" in same_cmd and '"%1"' in same_cmd
    assert "--new-window" in sep_cmd and '"%1"' in sep_cmd

    iss_text = (Path(__file__).resolve().parents[1] / "packaging" / "installer.iss").read_text(
        encoding="utf-8"
    )
    assert "--same-instance" in iss_text
    assert "--new-window" in iss_text
    assert 'MultiSelectModel"; ValueData: "Player"' in iss_text
    for ext in (".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"):
        assert ext in iss_text
