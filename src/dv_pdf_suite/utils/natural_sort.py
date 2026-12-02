"""Ordenação natural compatível com o Windows Explorer (StrCmpLogicalW)."""

from __future__ import annotations

import ctypes
import functools
import re
import sys
from collections.abc import Sequence
from ctypes import wintypes
from pathlib import Path

_IS_WIN32 = sys.platform == "win32"
_NATURAL_CHUNK_RE = re.compile(r"(\d+)")

if _IS_WIN32:
    _shlwapi = ctypes.windll.shlwapi
    _shlwapi.StrCmpLogicalW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _shlwapi.StrCmpLogicalW.restype = ctypes.c_int


def natural_sort_key(text: str) -> tuple[tuple[int, int | str], ...]:
    """Chave de ordenação natural multiplataforma (ex.: doc2 < doc10)."""
    parts: list[tuple[int, int | str]] = []
    for chunk in _NATURAL_CHUNK_RE.split(text):
        if not chunk:
            continue
        if chunk.isdigit():
            parts.append((0, int(chunk)))
        else:
            parts.append((1, chunk.casefold()))
    return tuple(parts)


def compare_explorer_names(left: str, right: str) -> int:
    """Compara dois nomes seguindo exatamente a ordenação natural do Windows Explorer."""
    if _IS_WIN32:
        return int(_shlwapi.StrCmpLogicalW(left, right))
    lk = natural_sort_key(left)
    rk = natural_sort_key(right)
    return -1 if lk < rk else (1 if lk > rk else 0)


def sort_explorer_batch(paths: Sequence[Path]) -> list[Path]:
    """Ordena lotes vindos do Explorer (Drag & Drop ou Menu de Contexto) na ordem natural.

    Corrige dois comportamentos do Windows Explorer:
    - Rotação cíclica no Drag & Drop (ex.: arrastar pelo 3º item entrega [3, 4, 5, 1, 2]);
    - Ordem aleatória de chegada de processos paralelos no Menu de Contexto (--same-instance).
    """
    items = [Path(p) for p in paths]
    if len(items) <= 1:
        return items

    def _cmp_paths(a: Path, b: Path) -> int:
        parent_cmp = compare_explorer_names(str(a.parent), str(b.parent))
        if parent_cmp != 0:
            return parent_cmp
        return compare_explorer_names(a.name, b.name)

    return sorted(items, key=functools.cmp_to_key(_cmp_paths))
