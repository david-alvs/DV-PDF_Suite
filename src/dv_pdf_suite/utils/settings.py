"""Preferências persistentes do usuário (RN-015) via QSettings."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings, QStandardPaths


def default_documents_directory() -> Path:
    """Retorna a pasta oficial Documentos do usuário (respeitando OneDrive/redirecionamentos)."""
    std_docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    if std_docs:
        candidate = Path(std_docs)
        if candidate.is_dir():
            return candidate
    home_docs = Path.home() / "Documents"
    if home_docs.is_dir():
        return home_docs
    return Path.home()


class ThemeMode(StrEnum):
    """Modo de tema escolhido pelo usuário."""

    AUTO = "auto"
    LIGHT = "light"
    DARK = "dark"


class AppSettings:
    """Wrapper tipado sobre QSettings para preferências do DV-PDF Suite."""

    def __init__(self, storage: QSettings | None = None) -> None:
        self._settings = storage if storage is not None else QSettings("DavidAlves", "DV-PDF-Suite")

    @staticmethod
    def _to_bool(raw: object, default: bool = False) -> bool:
        if isinstance(raw, bool):
            return raw
        if raw is None:
            return default
        return str(raw).strip().lower() in ("true", "1", "yes")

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
        return self._to_bool(self._settings.value("ui/sidebar_visible", True), default=True)

    @sidebar_visible.setter
    def sidebar_visible(self, visible: bool) -> None:
        self._settings.setValue("ui/sidebar_visible", bool(visible))

    @property
    def last_directory(self) -> str:
        raw = str(self._settings.value("paths/last_directory", ""))
        if raw and Path(raw).is_dir():
            return raw
        return str(default_documents_directory())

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

    # --- Atualizações e Tela de Novidades ---
    @property
    def last_seen_version(self) -> str:
        return str(self._settings.value("updates/last_seen_version", "") or "").strip()

    @last_seen_version.setter
    def last_seen_version(self, version: str) -> None:
        self._settings.setValue("updates/last_seen_version", version.strip())

    @property
    def auto_check_updates(self) -> bool:
        return self._to_bool(self._settings.value("updates/auto_check", True), default=True)

    @auto_check_updates.setter
    def auto_check_updates(self, enabled: bool) -> None:
        self._settings.setValue("updates/auto_check", bool(enabled))

    @property
    def last_update_check_ts(self) -> float:
        raw = self._settings.value("updates/last_check_ts", 0.0)
        try:
            return float(raw)
        except (TypeError, ValueError):
            return 0.0

    @last_update_check_ts.setter
    def last_update_check_ts(self, timestamp: float) -> None:
        self._settings.setValue("updates/last_check_ts", float(timestamp))

    @property
    def skipped_update_version(self) -> str:
        return str(self._settings.value("updates/skipped_version", "") or "").strip()

    @skipped_update_version.setter
    def skipped_update_version(self, version: str) -> None:
        self._settings.setValue("updates/skipped_version", version.strip())
