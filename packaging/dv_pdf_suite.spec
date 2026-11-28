# -*- mode: python ; coding: utf-8 -*-
"""Spec otimizado do PyInstaller para o DV-PDF Suite v2.0 (Windows 64-bit).

Modos suportados via variável de ambiente DV_BUILD_MODE:
- onefile (padrão): executável único portátil em dist/DV-PDF_Suite.exe
- onedir: pasta otimizada de startup instantâneo em dist/DV-PDF_Suite/DV-PDF_Suite.exe
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(SPECPATH).resolve().parent  # noqa: F821
BUILD_MODE = os.environ.get("DV_BUILD_MODE", "onefile").strip().lower()
ICON_PATH = ROOT_DIR / "img" / "pdf.ico"
VERSION_FILE = ROOT_DIR / "packaging" / "version_info.txt"

# Exclui módulos Qt e Python pesados não utilizados pela aplicação
EXCLUDES = [
    "tkinter",
    "_tkinter",
    "unittest",
    "test",
    "pytest",
    "pytestqt",
    "ruff",
    "matplotlib",
    "numpy",
    "scipy",
    "pandas",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DRender",
    "PySide6.QtBluetooth",
    "PySide6.QtCharts",
    "PySide6.QtConcurrent",
    "PySide6.QtDataVisualization",
    "PySide6.QtDBus",
    "PySide6.QtDesigner",
    "PySide6.QtGraphs",
    "PySide6.QtHelp",
    "PySide6.QtHttpServer",
    "PySide6.QtLocation",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtNetwork",
    "PySide6.QtNetworkAuth",
    "PySide6.QtNfc",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtPrintSupport",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickControls2",
    "PySide6.QtQuickWidgets",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSensors",
    "PySide6.QtSerialBus",
    "PySide6.QtSerialPort",
    "PySide6.QtSpatialAudio",
    "PySide6.QtSql",
    "PySide6.QtStateMachine",
    "PySide6.QtSvgWidgets",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtUiTools",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebSockets",
    "PySide6.QtXml",
]

# DLLs/plugins Qt desnecessários que PyInstaller às vezes inclui por transitividade
_DROP_BINARY_PREFIXES = (
    "qt6quick",
    "qt6qml",
    "qt6network",
    "qt6pdf",
    "qt6virtualkeyboard",
    "qt6multimedia",
    "qt6web",
    "qt6sql",
    "qt6opengl",
    "qt6dbus",
    "opengl32sw",
    "d3dcompiler_",
)


def _should_keep_binary(dest_name: str) -> bool:
    lower = Path(dest_name).name.lower()
    if any(lower.startswith(prefix) for prefix in _DROP_BINARY_PREFIXES):
        return False
    # Remove traduções Qt pesadas exceto português e inglês
    norm = dest_name.replace("\\", "/").lower()
    if "/translations/" in norm and not (
        lower.endswith("_pt_br.qm") or lower.endswith("_pt.qm") or lower.endswith("_en.qm")
    ):
        return False
    return True


a = Analysis(  # noqa: F821
    [str(ROOT_DIR / "main.py")],
    pathex=[str(ROOT_DIR / "src"), str(ROOT_DIR)],
    binaries=[],
    datas=[(str(ICON_PATH), "img")],
    hiddenimports=[
        "pymupdf",
        "PIL._tkinter_finder",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=1,
)

a.binaries = [b for b in a.binaries if _should_keep_binary(b[0])]
a.datas = [d for d in a.datas if _should_keep_binary(d[0])]

pyz = PYZ(a.pure)  # noqa: F821

if BUILD_MODE == "onedir":
    exe = EXE(  # noqa: F821
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="DV-PDF_Suite",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=str(ICON_PATH),
        version=str(VERSION_FILE),
    )
    coll = COLLECT(  # noqa: F821
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="DV-PDF_Suite",
    )
else:
    exe = EXE(  # noqa: F821
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="DV-PDF_Suite",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=str(ICON_PATH),
        version=str(VERSION_FILE),
    )
