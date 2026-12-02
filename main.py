"""Ponto de entrada do DV-PDF Suite com suporte seguro a patch leve (.zip) e rollback.

Ambiente gerenciado via uv:
    uv sync
    uv run python main.py
    uv run ruff check .
    uv run pytest
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.abc
import importlib.machinery
import json
import os
import re
import sys
import zipimport
from pathlib import Path

BASE_BINARY_VERSION = "2.1.0"
_ACTIVE_PATCH_META_FILE = "active_patch.json"
_PENDING_BOOT_FLAG_FILE = "pending_boot.flag"
_VERSION_PART_RE = re.compile(r"\d+")


class _ZipPatchMetaFinder(importlib.abc.MetaPathFinder):
    """Carrega módulos de ``dv_pdf_suite`` a partir de um .zip validado antes do PyInstaller."""

    def __init__(self, zip_path: Path, namespace: str = "dv_pdf_suite") -> None:
        self.zip_path = zip_path
        self._namespace = namespace
        self._prefix = f"{namespace}."
        self._importer = zipimport.zipimporter(str(zip_path))

    def find_spec(
        self,
        fullname: str,
        path: object = None,
        target: object = None,
    ) -> importlib.machinery.ModuleSpec | None:
        if fullname == self._namespace or fullname.startswith(self._prefix):
            return self._importer.find_spec(fullname, target)
        return None


def _parse_version_tuple(version: str) -> tuple[int, ...]:
    nums = [int(m) for m in _VERSION_PART_RE.findall(version or "")]
    if not nums:
        return (0, 0, 0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def _default_updates_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return base / "DV-PDF Suite" / "updates"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def _cleanup_patch_state(updates_dir: Path) -> None:
    for fname in (_ACTIVE_PATCH_META_FILE, _PENDING_BOOT_FLAG_FILE):
        with contextlib.suppress(OSError):
            (updates_dir / fname).unlink(missing_ok=True)


def activate_staged_patch(
    *,
    updates_dir: Path | None = None,
    base_version: str = BASE_BINARY_VERSION,
) -> _ZipPatchMetaFinder | None:
    """Ativa um patch .zip validado por SHA-256 ou executa rollback automático se falhou antes."""
    target_dir = updates_dir or _default_updates_dir()
    meta_path = target_dir / _ACTIVE_PATCH_META_FILE
    flag_path = target_dir / _PENDING_BOOT_FLAG_FILE

    if not meta_path.is_file():
        return None

    # Se o boot anterior com este patch travou/falhou antes de abrir a janela: rollback automático
    if flag_path.is_file():
        _cleanup_patch_state(target_dir)
        return None

    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        patch_ver = str(meta.get("version") or "").strip()
        zip_name = str(meta.get("zip_name") or "").strip()
        expected_sha = str(meta.get("sha256") or "").strip().lower()
    except Exception:
        _cleanup_patch_state(target_dir)
        return None

    # Se o usuário instalou uma versão base >= patch, descarta o patch obsoleto
    if not patch_ver or _parse_version_tuple(patch_ver) <= _parse_version_tuple(base_version):
        _cleanup_patch_state(target_dir)
        return None

    zip_path = target_dir / Path(zip_name).name
    if not zip_path.is_file() or not expected_sha or _sha256_file(zip_path) != expected_sha:
        _cleanup_patch_state(target_dir)
        return None

    try:
        flag_path.write_text(patch_ver, encoding="utf-8")
        finder = _ZipPatchMetaFinder(zip_path)
        sys.meta_path.insert(0, finder)
        return finder
    except Exception:
        _cleanup_patch_state(target_dir)
        return None


def rollback_active_patch(
    finder: _ZipPatchMetaFinder | None,
    *,
    updates_dir: Path | None = None,
) -> None:
    """Remove o patch ativo em memória e disco para voltar imediatamente à versão base."""
    if finder is not None and finder in sys.meta_path:
        sys.meta_path.remove(finder)
    for mod_name in [
        m for m in sys.modules if m == "dv_pdf_suite" or m.startswith("dv_pdf_suite.")
    ]:
        sys.modules.pop(mod_name, None)
    _cleanup_patch_state(updates_dir or _default_updates_dir())


def _bootstrap_and_run() -> int:
    os.environ["DV_PDF_SUITE_BASE_VERSION"] = BASE_BINARY_VERSION

    src_dir = Path(__file__).resolve().parent / "src"
    if src_dir.is_dir() and str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

    active_finder: _ZipPatchMetaFinder | None = None
    if getattr(sys, "frozen", False):
        active_finder = activate_staged_patch()

    try:
        from dv_pdf_suite.app import run

        return run()
    except Exception:
        if active_finder is None:
            raise
        rollback_active_patch(active_finder)
        from dv_pdf_suite.app import run

        return run()


if __name__ == "__main__":
    sys.exit(_bootstrap_and_run())
