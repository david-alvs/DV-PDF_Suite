"""Script oficial de build do executável e instalador Windows do DV-PDF Suite.

Uso:
    uv run python packaging/build_windows.py                   # onedir + Setup .exe
    uv run python packaging/build_windows.py --installer-only  # Só compila Setup (onedir pronto)
    uv run python packaging/build_windows.py --mode onedir     # Pasta rápida dist/DV-PDF_Suite/
    uv run python packaging/build_windows.py --mode onefile    # Executável único portátil
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SPEC_FILE = ROOT_DIR / "packaging" / "dv_pdf_suite.spec"
ISS_FILE = ROOT_DIR / "packaging" / "installer.iss"
DIST_DIR = ROOT_DIR / "dist"
WORK_DIR = ROOT_DIR / "build" / "pyinstaller"


def _dir_size_bytes(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _find_iscc() -> Path | None:
    """Localiza o compilador Inno Setup (ISCC.exe) no Windows."""
    from_path = shutil.which("iscc")
    if from_path:
        return Path(from_path)

    candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        / "Inno Setup 6"
        / "ISCC.exe",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _run_pyinstaller(mode: str, no_clean: bool) -> int:
    env = os.environ.copy()
    env["DV_BUILD_MODE"] = mode

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(WORK_DIR),
    ]
    if not no_clean:
        cmd.append("--clean")
    cmd.append(str(SPEC_FILE))

    print(f"[DV-PDF Suite] Iniciando build PyInstaller (modo: {mode})...")
    t0 = time.perf_counter()
    result = subprocess.run(cmd, cwd=str(ROOT_DIR), env=env)
    elapsed = time.perf_counter() - t0
    if result.returncode != 0:
        print(
            f"[DV-PDF Suite] Build PyInstaller falhou (código {result.returncode}).",
            file=sys.stderr,
        )
        return result.returncode

    artifact = DIST_DIR / ("DV-PDF_Suite" if mode == "onedir" else "DV-PDF_Suite.exe")
    exe_path = artifact / "DV-PDF_Suite.exe" if mode == "onedir" else artifact
    size_mb = _dir_size_bytes(artifact) / (1024 * 1024)
    print(f"[DV-PDF Suite] PyInstaller concluído em {elapsed:.1f}s!")
    print(f"  Executável : {exe_path}")
    print(f"  Tamanho    : {size_mb:.2f} MB")
    return 0


def _run_inno_setup() -> int:
    iscc = _find_iscc()
    if iscc is None:
        print(
            "[DV-PDF Suite] Inno Setup 6 (ISCC.exe) não encontrado. "
            "Instale em https://jrsoftware.org/isinfo.php",
            file=sys.stderr,
        )
        return 1

    onedir_exe = DIST_DIR / "DV-PDF_Suite" / "DV-PDF_Suite.exe"
    if not onedir_exe.is_file():
        print(
            f"[DV-PDF Suite] Build onedir não encontrado em {onedir_exe}. "
            "Execute primeiro sem --installer-only.",
            file=sys.stderr,
        )
        return 1

    print(f"[DV-PDF Suite] Compilando instalador Windows com Inno Setup ({iscc})...")
    t0 = time.perf_counter()
    result = subprocess.run([str(iscc), str(ISS_FILE)], cwd=str(ROOT_DIR))
    elapsed = time.perf_counter() - t0
    if result.returncode != 0:
        print(f"[DV-PDF Suite] Inno Setup falhou (código {result.returncode}).", file=sys.stderr)
        return result.returncode

    setup_files = sorted(DIST_DIR.glob("DV-PDF_Suite_Setup_*.exe"), key=lambda p: p.stat().st_mtime)
    if setup_files:
        setup_exe = setup_files[-1]
        size_mb = setup_exe.stat().st_size / (1024 * 1024)
        print(f"[DV-PDF Suite] Instalador gerado em {elapsed:.1f}s!")
        print(f"  Instalador : {setup_exe}")
        print(f"  Tamanho    : {size_mb:.2f} MB")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build executável e instalador Windows.")
    parser.add_argument(
        "--mode",
        choices=("installer", "onedir", "onefile"),
        default="installer",
        help=(
            "installer = gera pasta rápida onedir + Setup .exe (padrão); "
            "onedir = apenas pasta rápida; onefile = executável único portátil."
        ),
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="Reaproveita cache do PyInstaller para builds incrementais mais rápidos.",
    )
    parser.add_argument(
        "--installer-only",
        action="store_true",
        help="No modo installer, pula o PyInstaller e gera o Setup usando dist/DV-PDF_Suite.",
    )
    args = parser.parse_args()

    if args.mode == "installer":
        if not args.installer_only:
            rc = _run_pyinstaller("onedir", no_clean=args.no_clean)
            if rc != 0:
                return rc
        return _run_inno_setup()

    return _run_pyinstaller(args.mode, no_clean=args.no_clean)


if __name__ == "__main__":
    raise SystemExit(main())
