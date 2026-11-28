"""Preferências persistentes do usuário (RN-015) via QSettings."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings


class ThemeMode(StrEnum):
    """Modo de tema escolhido pelo usuário."""

    AUTO = "auto"
    LIGHT = "light"
    DARK = "dark"


class AppSettings:
    """Wrapper tipado sobre QSettings para preferências do DV-PDF Suite."""

    def __init__(self) -> None:
        self._settings = QSettings("DavidAlves", "DV-PDF-Suite")

    @property
    def theme_mode(self) -> ThemeMode:
        raw = str(self._settings.value("ui/theme_mode", ThemeMode.AUTO.value))
        try:
            return ThemeMode(raw)
        except ValueError:
            return ThemeMode.AUTO

    @theme_mode.setter
    def theme_mode(self, mode: ThemeMode) -> None:
        self._settings.setValue("ui/theme_mode", mode.value)

    @property
    def thumbnail_size(self) -> int:
        raw = self._settings.value("ui/thumbnail_size", 170)
        try:
            return max(120, min(260, int(raw)))
        except (TypeError, ValueError):
            return 170

    @thumbnail_size.setter
    def thumbnail_size(self, size: int) -> None:
        self._settings.setValue("ui/thumbnail_size", max(120, min(260, int(size))))

    @property
    def sidebar_visible(self) -> bool:
        raw = self._settings.value("ui/sidebar_visible", True)
        if isinstance(raw, bool):
            return raw
        return str(raw).lower() in ("true", "1", "yes")

    @sidebar_visible.setter
    def sidebar_visible(self, visible: bool) -> None:
        self._settings.setValue("ui/sidebar_visible", bool(visible))

    @property
    def last_directory(self) -> str:
        raw = str(self._settings.value("paths/last_directory", ""))
        if raw and Path(raw).is_dir():
            return raw
        return str(Path.home())

    @last_directory.setter
    def last_directory(self, directory: str | Path) -> None:
        path = Path(directory)
        folder = path if path.is_dir() else path.parent
        if folder.exists():
            self._settings.setValue("paths/last_directory", str(folder))

    @property
    def window_geometry(self) -> QByteArray | None:
        val = self._settings.value("window/geometry")
        return val if isinstance(val, QByteArray) else None

    @window_geometry.setter
    def window_geometry(self, geometry: QByteArray) -> None:
        self._settings.setValue("window/geometry", geometry)
