"""Integração com o Windows Explorer (menu de contexto e abertura precisa de pasta/arquivo)."""

from __future__ import annotations

import contextlib
import ctypes
import os
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

from dv_pdf_suite import APP_NAME

CONTEXT_MENU_EXTENSIONS: tuple[str, ...] = (
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
)

APPLIES_TO_QUERY: str = " OR ".join(
    f'System.FileExtension:="{ext}"' for ext in CONTEXT_MENU_EXTENSIONS
)

MENU_ROOT_SUBKEY = r"Software\Classes\*\shell\DVPDFSuite"
LEGACY_PDF_SUBKEY = r"Software\Classes\SystemFileAssociations\.pdf\shell\DVPDFSuite"

MENU_SAME_INSTANCE_KEY = rf"{MENU_ROOT_SUBKEY}\shell\01_same_instance"
MENU_SEPARATE_INSTANCES_KEY = rf"{MENU_ROOT_SUBKEY}\shell\02_separate_instances"

_S_OK = 0
_S_FALSE = 1
_RPC_E_CHANGED_MODE = ctypes.c_long(0x80010106).value

if sys.platform == "win32":
    _ole32 = ctypes.windll.ole32
    _shell32 = ctypes.windll.shell32

    _ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    _ole32.CoInitializeEx.restype = ctypes.c_long

    _ole32.CoUninitialize.argtypes = []
    _ole32.CoUninitialize.restype = None

    _shell32.SHParseDisplayName.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
        wintypes.ULONG,
        ctypes.POINTER(wintypes.ULONG),
    ]
    _shell32.SHParseDisplayName.restype = ctypes.c_long

    _shell32.SHOpenFolderAndSelectItems.argtypes = [
        ctypes.c_void_p,
        wintypes.UINT,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    _shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long

    _shell32.ILFree.argtypes = [ctypes.c_void_p]
    _shell32.ILFree.restype = None


def _win32_select_file_in_explorer(target: Path, *, _dry_run: bool = False) -> bool:
    """Usa SHOpenFolderAndSelectItems (Win32 Shell API) para selecionar exatamente o arquivo.

    Ao contrário de ``explorer /select,...``, suporta espaços, vírgulas, parênteses,
    acentos, OneDrive e caminhos UNC sem redirecionar para Documentos/Acesso Rápido.
    """
    if sys.platform != "win32":
        return False

    co_hr = _ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED
    should_uninit = co_hr in (_S_OK, _S_FALSE)
    if co_hr not in (_S_OK, _S_FALSE, _RPC_E_CHANGED_MODE):
        return False

    pidl = ctypes.c_void_p()
    try:
        hr = _shell32.SHParseDisplayName(
            os.fspath(target),
            None,
            ctypes.byref(pidl),
            0,
            None,
        )
        if hr != _S_OK or not pidl.value:
            return False
        if _dry_run:
            return True
        open_hr = _shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0)
        return open_hr == _S_OK
    except Exception:
        return False
    finally:
        if pidl.value:
            with contextlib.suppress(Exception):
                _shell32.ILFree(pidl)
        if should_uninit:
            with contextlib.suppress(Exception):
                _ole32.CoUninitialize()


def reveal_in_file_manager(path: Path) -> bool:
    """Abre a pasta no gerenciador de arquivos destacando exatamente o arquivo informado."""
    target = Path(path).resolve()

    try:
        if sys.platform == "win32":
            if target.is_file() and _win32_select_file_in_explorer(target):
                return True
            folder = target if target.is_dir() else target.parent
            if folder.is_dir():
                os.startfile(os.fspath(folder))  # type: ignore[attr-defined]
                return True
            return False

        if sys.platform == "darwin":
            if target.is_file():
                subprocess.Popen(["open", "-R", str(target)])
                return True
            folder = target if target.is_dir() else target.parent
            if folder.is_dir():
                subprocess.Popen(["open", str(folder)])
                return True
            return False

        folder = target if target.is_dir() else target.parent
        if folder.is_dir():
            subprocess.Popen(["xdg-open", str(folder)])
            return True
        return False
    except OSError:
        return False


def build_context_menu_commands(
    executable: Path,
    *,
    script_path: Path | None = None,
) -> tuple[str, str]:
    """Monta os comandos CLI de mesma instância e janelas separadas para o registro Windows."""
    base = f'"{executable}" "{script_path}"' if script_path is not None else f'"{executable}"'
    same_cmd = f'{base} --same-instance "%1"'
    separate_cmd = f'{base} --new-window "%1"'
    return same_cmd, separate_cmd


def _delete_tree_if_exists(root_key: object, subkey: str) -> None:
    if sys.platform != "win32":
        return
    import winreg

    try:
        with winreg.OpenKey(root_key, subkey, 0, winreg.KEY_ALL_ACCESS) as key:  # type: ignore[arg-type]
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree_if_exists(root_key, rf"{subkey}\{child}")
        winreg.DeleteKey(root_key, subkey)  # type: ignore[arg-type]
    except FileNotFoundError:
        return
    except OSError:
        return


def register_context_menu(
    executable: Path,
    *,
    icon_path: Path | None = None,
    script_path: Path | None = None,
) -> bool:
    """Registra o submenu 'Abrir com DV-PDF Suite' no HKCU para PDFs e todas as imagens."""
    if sys.platform != "win32":
        return False

    import winreg

    icon_value = f'"{icon_path or executable}",0'
    same_cmd, separate_cmd = build_context_menu_commands(executable, script_path=script_path)

    # Remove entrada legada exclusiva de .pdf para evitar duplicidade
    _delete_tree_if_exists(winreg.HKEY_CURRENT_USER, LEGACY_PDF_SUBKEY)
    _delete_tree_if_exists(winreg.HKEY_CURRENT_USER, MENU_ROOT_SUBKEY)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, MENU_ROOT_SUBKEY) as root:
        winreg.SetValueEx(root, "MUIVerb", 0, winreg.REG_SZ, f"Abrir com {APP_NAME}")
        winreg.SetValueEx(root, "Icon", 0, winreg.REG_SZ, icon_value)
        winreg.SetValueEx(root, "SubCommands", 0, winreg.REG_SZ, "")
        winreg.SetValueEx(root, "AppliesTo", 0, winreg.REG_SZ, APPLIES_TO_QUERY)
        winreg.SetValueEx(root, "MultiSelectModel", 0, winreg.REG_SZ, "Player")

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, MENU_SAME_INSTANCE_KEY) as same_key:
        winreg.SetValueEx(same_key, "MUIVerb", 0, winreg.REG_SZ, "Abrir juntos na mesma janela")
        winreg.SetValueEx(same_key, "Icon", 0, winreg.REG_SZ, icon_value)
        winreg.SetValueEx(same_key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{MENU_SAME_INSTANCE_KEY}\command") as cmd:
        winreg.SetValueEx(cmd, "", 0, winreg.REG_SZ, same_cmd)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, MENU_SEPARATE_INSTANCES_KEY) as sep_key:
        winreg.SetValueEx(sep_key, "MUIVerb", 0, winreg.REG_SZ, "Abrir em janelas separadas")
        winreg.SetValueEx(sep_key, "Icon", 0, winreg.REG_SZ, icon_value)
        winreg.SetValueEx(sep_key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")

    with winreg.CreateKey(
        winreg.HKEY_CURRENT_USER, rf"{MENU_SEPARATE_INSTANCES_KEY}\command"
    ) as cmd:
        winreg.SetValueEx(cmd, "", 0, winreg.REG_SZ, separate_cmd)

    return True


def unregister_context_menu() -> bool:
    """Remove o menu de contexto do DV-PDF Suite do HKCU."""
    if sys.platform != "win32":
        return False

    import winreg

    _delete_tree_if_exists(winreg.HKEY_CURRENT_USER, MENU_ROOT_SUBKEY)
    _delete_tree_if_exists(winreg.HKEY_CURRENT_USER, LEGACY_PDF_SUBKEY)
    return True
