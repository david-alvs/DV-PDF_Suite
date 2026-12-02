"""Script oficial de build do executável, instalador e artefatos de atualização Windows.

Uso:
    uv run python packaging/build_windows.py                   # onedir + Setup + patch/manifest
    uv run python packaging/build_windows.py --mode patch      # Só patch .zip + manifest (<1s)
    uv run python packaging/build_windows.py --installer-only  # Só Setup + patch/manifest
    uv run python packaging/build_windows.py --mode onedir     # Só pasta dist/DV-PDF_Suite/
    uv run python packaging/build_windows.py --mode onefile    # Executável único portátil
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
PKG_DIR = SRC_DIR / "dv_pdf_suite"
SPEC_FILE = ROOT_DIR / "packaging" / "dv_pdf_suite.spec"
ISS_FILE = ROOT_DIR / "packaging" / "installer.iss"
DIST_DIR = ROOT_DIR / "dist"
WORK_DIR = ROOT_DIR / "build" / "pyinstaller"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _dir_size_bytes(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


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


def build_patch_and_manifest(
    *,
    min_base_version: str | None = None,
    force_installer: bool = False,
    installer_path: Path | None = None,
) -> tuple[Path, Path, Path]:
    """Gera patch leve .zip (só código Python), update_manifest.json e SHA256SUMS.txt."""
    from dv_pdf_suite import MIN_BASE_BINARY_VERSION, __version__
    from dv_pdf_suite.changelog import format_release_notes_markdown

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    patch_zip = DIST_DIR / f"dv_pdf_suite_patch_v{__version__}.zip"

    # Empacota apenas arquivos .py do pacote dv_pdf_suite de forma determinística
    with zipfile.ZipFile(patch_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for py_file in sorted(PKG_DIR.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            arcname = py_file.relative_to(SRC_DIR).as_posix()
            zf.write(py_file, arcname=arcname)

    patch_sha = _sha256_file(patch_zip)
    patch_kb = patch_zip.stat().st_size / 1024

    if installer_path is None:
        candidate = DIST_DIR / f"DV-PDF_Suite_Setup_v{__version__}.exe"
        if candidate.is_file():
            installer_path = candidate

    manifest: dict[str, object] = {
        "version": __version__,
        "min_base_version": min_base_version or MIN_BASE_BINARY_VERSION,
        "force_installer": bool(force_installer),
        "release_notes": format_release_notes_markdown(__version__),
        "patch": {
            "filename": patch_zip.name,
            "sha256": patch_sha,
            "size": patch_zip.stat().st_size,
        },
    }

    sums_lines = [f"{patch_sha}  {patch_zip.name}"]

    if installer_path is not None and installer_path.is_file():
        inst_sha = _sha256_file(installer_path)
        manifest["installer"] = {
            "filename": installer_path.name,
            "sha256": inst_sha,
            "size": installer_path.stat().st_size,
        }
        sums_lines.append(f"{inst_sha}  {installer_path.name}")

    manifest_path = DIST_DIR / "update_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    sums_path = DIST_DIR / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

    print(f"[DV-PDF Suite] Patch leve gerado : {patch_zip} ({patch_kb:.1f} KB)")
    print(f"[DV-PDF Suite] Manifesto gerado  : {manifest_path}")
    print(f"[DV-PDF Suite] Checksums gerados : {sums_path}")
    return patch_zip, manifest_path, sums_path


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


def _run_inno_setup() -> tuple[int, Path | None]:
    iscc = _find_iscc()
    if iscc is None:
        print(
            "[DV-PDF Suite] Inno Setup 6 (ISCC.exe) não encontrado. "
            "Instale em https://jrsoftware.org/isinfo.php",
            file=sys.stderr,
        )
        return 1, None

    onedir_exe = DIST_DIR / "DV-PDF_Suite" / "DV-PDF_Suite.exe"
    if not onedir_exe.is_file():
        print(
            f"[DV-PDF Suite] Build onedir não encontrado em {onedir_exe}. "
            "Execute primeiro sem --installer-only.",
            file=sys.stderr,
        )
        return 1, None

    print(f"[DV-PDF Suite] Compilando instalador Windows com Inno Setup ({iscc})...")
    t0 = time.perf_counter()
    result = subprocess.run([str(iscc), str(ISS_FILE)], cwd=str(ROOT_DIR))
    elapsed = time.perf_counter() - t0
    if result.returncode != 0:
        print(f"[DV-PDF Suite] Inno Setup falhou (código {result.returncode}).", file=sys.stderr)
        return result.returncode, None

    setup_files = sorted(DIST_DIR.glob("DV-PDF_Suite_Setup_*.exe"), key=lambda p: p.stat().st_mtime)
    setup_exe = setup_files[-1] if setup_files else None
    if setup_exe is not None:
        size_mb = setup_exe.stat().st_size / (1024 * 1024)
        print(f"[DV-PDF Suite] Instalador gerado em {elapsed:.1f}s!")
        print(f"  Instalador : {setup_exe}")
        print(f"  Tamanho    : {size_mb:.2f} MB")
    return 0, setup_exe


def main() -> int:
    parser = argparse.ArgumentParser(description="Build executável, instalador e patch Windows.")
    parser.add_argument(
        "--mode",
        choices=("installer", "patch", "onedir", "onefile"),
        default="installer",
        help=(
            "installer = onedir + Setup .exe + patch/manifest (padrão); "
            "patch = gera apenas patch .zip + update_manifest.json (<1s); "
            "onedir = apenas pasta rápida; onefile = executável único portátil."
        ),
    )
    parser.add_argument(
        "--min-base-version",
        default=None,
        help="Versão mínima da base compatível com patch .zip (padrão: MIN_BASE_BINARY_VERSION).",
    )
    parser.add_argument(
        "--force-installer",
        action="store_true",
        help="Marca no manifesto que esta release exige instalador completo (mudança de DLL/deps).",
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="Reaproveita cache do PyInstaller para builds incrementais mais rápidos.",
    )
    parser.add_argument(
        "--installer-only",
        action="store_true",
        help="No modo installer, pula o PyInstaller e gera Setup + patch usando dist/DV-PDF_Suite.",
    )
    args = parser.parse_args()

    if args.mode == "patch":
        build_patch_and_manifest(
            min_base_version=args.min_base_version,
            force_installer=args.force_installer,
        )
        return 0

    if args.mode == "installer":
        if not args.installer_only:
            rc = _run_pyinstaller("onedir", no_clean=args.no_clean)
            if rc != 0:
                return rc
        rc, setup_exe = _run_inno_setup()
        if rc != 0:
            return rc
        build_patch_and_manifest(
            min_base_version=args.min_base_version,
            force_installer=args.force_installer,
            installer_path=setup_exe,
        )
        return 0

    return _run_pyinstaller(args.mode, no_clean=args.no_clean)


if __name__ == "__main__":
    raise SystemExit(main())
