"""Logging leve e estruturado para diagnóstico local (100% offline)."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QStandardPaths


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configura logger da aplicação com saída no console e arquivo rotativo simples."""
    logger = logging.getLogger("dv_pdf_suite")
    if logger.handlers:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    try:
        app_data = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        )
        if app_data:
            log_dir = Path(app_data) / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_dir / "dv_pdf_suite.log", encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
    except OSError:
        # Se o diretório de log não estiver gravável, segue apenas com console
        pass

    return logger


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"dv_pdf_suite.{name}")
