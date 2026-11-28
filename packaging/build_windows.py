"""Script oficial de build do executável Windows (.exe) do DV-PDF Suite.

Uso:
    uv run python packaging/build_windows.py              # Gera dist/DV-PDF_Suite.exe (portátil)
    uv run python packaging/build_windows.py --mode onedir  # Gera dist/DV-PDF_Suite/ (rápido)
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SPEC_FILE = ROOT_DIR / "packaging" / "dv_pdf_suite.spec"
DIST_DIR = ROOT_DIR / "dist"
WORK_DIR = ROOT_DIR / "build" / "pyinstaller"


def _dir_size_bytes(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main() -> int:
    parser = argparse.ArgumentParser(description="Build executável Windows do DV-PDF Suite.")
    parser.add_argument(
        "--mode",
        choices=("onefile", "onedir"),
        default="onefile",
        help="onefile = .exe único portátil (padrão); onedir = pasta com abertura instantânea.",
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="Reaproveita cache do PyInstaller para builds incrementais mais rápidos.",
    )
    args = parser.parse_args()

    env = os.environ.copy()
    env["DV_BUILD_MODE"] = args.mode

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
    if not args.no_clean:
        cmd.append("--clean")
    cmd.append(str(SPEC_FILE))

    print(f"[DV-PDF Suite] Iniciando build PyInstaller (modo: {args.mode})...")
    t0 = time.perf_counter()
    result = subprocess.run(cmd, cwd=str(ROOT_DIR), env=env)
    elapsed = time.perf_counter() - t0
    if result.returncode != 0:
        print(f"[DV-PDF Suite] Build falhou (código {result.returncode}).", file=sys.stderr)
        return result.returncode

    artifact = DIST_DIR / ("DV-PDF_Suite" if args.mode == "onedir" else "DV-PDF_Suite.exe")
    exe_path = artifact / "DV-PDF_Suite.exe" if args.mode == "onedir" else artifact
    size_mb = _dir_size_bytes(artifact) / (1024 * 1024)
    print(f"[DV-PDF Suite] Build concluído em {elapsed:.1f}s!")
    print(f"  Executável : {exe_path}")
    print(f"  Tamanho    : {size_mb:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
