"""Ponto de entrada do DV-PDF Suite.

Ambiente gerenciado via uv:
    uv sync
    uv run python main.py
    uv run ruff check .
    uv run pytest
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from dv_pdf_suite.app import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run())
