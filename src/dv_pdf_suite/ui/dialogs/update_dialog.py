"""Diálogo moderno de atualização híbrida (patch leve .zip ou instalador Inno Setup)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite import __version__
from dv_pdf_suite.core.pdf_tools import format_file_size
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette
from dv_pdf_suite.utils.updater import (
    UpdateInfo,
    UpdateStrategy,
    launch_installer,
    relaunch_current_app,
    stage_zip_patch,
)
from dv_pdf_suite.workers.update_worker import UpdateDownloadWorker


class UpdateDialog(FramelessDialogBase):
    """Apresenta nova versão disponível no GitHub, notas de lançamento e download seguro."""

    def __init__(
        self,
        info: UpdateInfo,
        palette: ThemePalette,
        *,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title=f"Nova versão disponível — v{info.version}",
            palette=palette,
            parent=parent,
        )
        self._info = info
        self._palette = palette
        self._worker: UpdateDownloadWorker | None = None
        self._downloaded_path: Path | None = None
        self.skip_requested: bool = False
        self.restart_requested: bool = False
        self.installer_launched: bool = False

        self.setFixedWidth(540)

        # Cabeçalho comparando versão atual -> nova versão
        header_card = QFrame()
        header_card.setObjectName("OptionCard")
        hc_layout = QVBoxLayout(header_card)
        hc_layout.setContentsMargins(14, 12, 14, 12)
        hc_layout.setSpacing(6)

        ver_row = QHBoxLayout()
        ver_row.setSpacing(8)

        ver_lbl = QLabel(f"<b>v{__version__}</b>  →  <b>v{info.version}</b>")
        ver_lbl.setStyleSheet("font-size: 14px;")
        ver_row.addWidget(ver_lbl)

        size_txt = f" · {format_file_size(info.asset_size_bytes)}" if info.asset_size_bytes else ""
        if info.strategy == UpdateStrategy.PATCH_ZIP:
            mode_text = f"Atualização rápida (sem novo .exe){size_txt}"
        elif info.strategy == UpdateStrategy.FULL_INSTALLER:
            mode_text = f"Instalador completo{size_txt}"
        else:
            mode_text = "Download via GitHub"

        mode_pill = QLabel(mode_text)
        mode_pill.setObjectName("VersionBadge")
        ver_row.addWidget(mode_pill)
        ver_row.addStretch()
        hc_layout.addLayout(ver_row)

        if info.strategy == UpdateStrategy.PATCH_ZIP:
            hint_text = (
                "Baixa apenas um pacote leve verificado por SHA-256 e reutiliza o mesmo "
                "executável já liberado pelo antivírus — com rollback automático em caso de falha."
            )
        elif info.strategy == UpdateStrategy.FULL_INSTALLER:
            hint_text = (
                "Esta atualização inclui mudanças no instalador ou bibliotecas nativas. "
                "Em computadores corporativos, o antivírus pode levar alguns segundos "
                "analisando o instalador antes da janela aparecer."
            )
        else:
            hint_text = "A página oficial da release no GitHub será aberta no seu navegador."

        hint = QLabel(hint_text)
        hint.setObjectName("MutedLabel")
        hint.setWordWrap(True)
        hc_layout.addWidget(hint)
        self.body_layout.addWidget(header_card)

        # Notas da versão (Markdown renderizado pelo Qt)
        notes_heading = QLabel("O que há de novo nesta versão")
        notes_heading.setStyleSheet("font-weight: 700; font-size: 12px;")
        self.body_layout.addWidget(notes_heading)

        self._notes_view = QTextBrowser()
        self._notes_view.setOpenExternalLinks(True)
        self._notes_view.setMinimumHeight(175)
        self._notes_view.setMaximumHeight(240)
        self._notes_view.setStyleSheet(
            f"QTextBrowser {{ background-color: {palette.surface_alt}; "
            f"border: 1px solid {palette.border}; border-radius: 10px; padding: 10px; }}"
        )
        notes_md = info.release_notes or (
            f"Consulte todas as novidades da versão **v{info.version}** no GitHub."
        )
        self._notes_view.setMarkdown(notes_md)
        self.body_layout.addWidget(self._notes_view)

        # Área de progresso (visível durante download)
        self._progress_box = QFrame()
        self._progress_box.setVisible(False)
        pb_layout = QVBoxLayout(self._progress_box)
        pb_layout.setContentsMargins(0, 4, 0, 4)
        pb_layout.setSpacing(6)

        self._status_lbl = QLabel("Preparando download...")
        self._status_lbl.setObjectName("MutedLabel")
        pb_layout.addWidget(self._status_lbl)

        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        self._bar.setTextVisible(False)
        pb_layout.addWidget(self._bar)
        self.body_layout.addWidget(self._progress_box)

        # Botões de ação
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._skip_btn = QPushButton("Ignorar esta versão")
        self._skip_btn.setObjectName("GhostButton")
        self._skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._skip_btn.clicked.connect(self._on_skip)
        btn_row.addWidget(self._skip_btn)

        btn_row.addStretch()

        self._folder_btn = QPushButton("Abrir pasta")
        self._folder_btn.setObjectName("GhostButton")
        self._folder_btn.setIcon(svg_icon("folder_open", palette.text, size=14))
        self._folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._folder_btn.setVisible(False)
        self._folder_btn.clicked.connect(self._open_download_folder)
        btn_row.addWidget(self._folder_btn)

        self._later_btn = QPushButton("Depois")
        self._later_btn.setObjectName("GhostButton")
        self._later_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._later_btn.clicked.connect(self._on_cancel_or_close)
        btn_row.addWidget(self._later_btn)

        primary_label = (
            "Atualizar agora"
            if info.strategy == UpdateStrategy.PATCH_ZIP
            else (
                "Baixar instalador"
                if info.strategy == UpdateStrategy.FULL_INSTALLER
                else "Abrir no GitHub"
            )
        )
        self._action_btn = QPushButton(primary_label)
        self._action_btn.setObjectName("PrimaryButton")
        self._action_btn.setIcon(svg_icon("download", "#FFFFFF", size=14, stroke_width=2.1))
        self._action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._action_btn.clicked.connect(self._on_primary_clicked)
        btn_row.addWidget(self._action_btn)

        self.body_layout.addLayout(btn_row)

    def _on_skip(self) -> None:
        self.skip_requested = True
        self.reject()

    def _on_cancel_or_close(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._later_btn.setEnabled(False)
            self._status_lbl.setText("Cancelando download...")
            self._worker.cancel()
            return
        self.reject()

    def _on_primary_clicked(self) -> None:
        if self._info.strategy == UpdateStrategy.RELEASE_PAGE:
            QDesktopServices.openUrl(QUrl(self._info.release_url))
            self.accept()
            return

        if self._downloaded_path is not None:
            self._apply_downloaded_update()
            return

        self._start_download()

    def _start_download(self) -> None:
        self._progress_box.setVisible(True)
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        self._status_lbl.setText(f"Conectando para baixar {self._info.asset_name}...")
        self._action_btn.setEnabled(False)
        self._skip_btn.setEnabled(False)
        self._later_btn.setText("Cancelar")

        self._worker = UpdateDownloadWorker(self._info, parent=self)
        self._worker.progress.connect(self._on_progress)
        self._worker.succeeded.connect(self._on_download_succeeded)
        self._worker.cancelled.connect(self._on_download_cancelled)
        self._worker.failed.connect(self._on_download_failed)
        self._worker.start()

    def _on_progress(self, done: int, total: int, message: str) -> None:
        self._status_lbl.setText(message)
        if total > 0:
            pct = max(0, min(100, int((done / total) * 100)))
            self._bar.setValue(pct)

    def _on_download_succeeded(self, path: Path) -> None:
        self._downloaded_path = path
        self._bar.setValue(100)
        self._later_btn.setText("Depois")
        self._later_btn.setEnabled(True)
        self._action_btn.setEnabled(True)

        if self._info.strategy == UpdateStrategy.PATCH_ZIP:
            try:
                stage_zip_patch(
                    path,
                    version=self._info.version,
                    expected_sha256=self._info.expected_sha256 or "",
                )
            except Exception as exc:
                self._on_download_failed(str(exc))
                return
            self._status_lbl.setText(
                f"Atualização v{self._info.version} pronta e verificada! "
                "Reinicie para aplicar instantaneamente."
            )
            self._action_btn.setText("Reiniciar agora")
            self._action_btn.setIcon(svg_icon("refresh_cw", "#FFFFFF", size=14, stroke_width=2.1))
        else:
            self._status_lbl.setText(
                f"Instalador baixado e verificado em:\n{path}\n"
                "Dica: se o antivírus corporativo analisar o arquivo, aguarde alguns segundos."
            )
            self._folder_btn.setVisible(True)
            self._action_btn.setText("Executar instalador")

    def _on_download_cancelled(self) -> None:
        self._status_lbl.setText("Download cancelado.")
        self._bar.setValue(0)
        self._action_btn.setEnabled(True)
        self._skip_btn.setEnabled(True)
        self._later_btn.setText("Depois")
        self._later_btn.setEnabled(True)

    def _on_download_failed(self, error_msg: str) -> None:
        self._downloaded_path = None
        self._status_lbl.setText(f"Erro: {error_msg}")
        self._action_btn.setEnabled(True)
        self._skip_btn.setEnabled(True)
        self._later_btn.setText("Fechar")
        self._later_btn.setEnabled(True)

    def _apply_downloaded_update(self) -> None:
        if self._downloaded_path is None:
            return
        if self._info.strategy == UpdateStrategy.PATCH_ZIP:
            relaunch_current_app()
            self.restart_requested = True
            self.accept()
            return
        launch_installer(self._downloaded_path)
        self.installer_launched = True
        self.accept()

    def _open_download_folder(self) -> None:
        if self._downloaded_path is None:
            return
        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", f"/select,{self._downloaded_path}"])
            else:
                os.startfile(str(self._downloaded_path.parent))  # type: ignore[attr-defined]
        except OSError:
            pass

    def done(self, result: int) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(1000)
        super().done(result)
