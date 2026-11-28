"""Diálogo frameless moderno para Dividir PDF (RF-03.3)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.core.pdf_engine import PdfEngine, SplitMode, SplitOptions
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class SplitDialog(FramelessDialogBase):
    """Configura divisão do workspace em múltiplos PDFs com prévia dinâmica ao vivo."""

    def __init__(
        self,
        total_pages: int,
        initial_dir: str | Path,
        default_prefix: str,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title="Dividir PDF", palette=palette, parent=parent)
        self._total_pages = max(1, total_pages)
        self.setFixedWidth(540)

        p_word = "página" if self._total_pages == 1 else "páginas"
        subtitle = QLabel(
            f"O workspace atual possui <b>{self._total_pages} {p_word}</b>. "
            "Escolha como deseja dividir em múltiplos arquivos PDF."
        )
        subtitle.setObjectName("MutedLabel")
        subtitle.setTextFormat(Qt.TextFormat.RichText)
        subtitle.setWordWrap(True)
        self.body_layout.addWidget(subtitle)

        # --- Cartão de Modos de Divisão ---
        mode_card = QFrame()
        mode_card.setObjectName("OptionCard")
        mode_layout = QVBoxLayout(mode_card)
        mode_layout.setContentsMargins(14, 12, 14, 12)
        mode_layout.setSpacing(10)

        mode_heading = QLabel("MODO DE DIVISÃO")
        mode_heading.setObjectName("SectionHeading")
        mode_layout.addWidget(mode_heading)

        self._mode_group = QButtonGroup(self)

        # Opção 1: Por intervalos personalizados
        row_ranges = QHBoxLayout()
        row_ranges.setSpacing(10)
        self._rb_ranges = QRadioButton("Por intervalos personalizados")
        self._mode_group.addButton(self._rb_ranges)
        row_ranges.addWidget(self._rb_ranges)

        self._ranges_input = QLineEdit()
        mid = max(1, self._total_pages // 2)
        default_expr = f"1-{mid}, {mid + 1}-{self._total_pages}" if self._total_pages > 1 else "1"
        self._ranges_input.setText(default_expr)
        self._ranges_input.setPlaceholderText("Ex.: 1-3, 4-7, 8-10")
        row_ranges.addWidget(self._ranges_input, stretch=1)
        mode_layout.addLayout(row_ranges)

        # Opção 2: A cada N páginas
        row_every = QHBoxLayout()
        row_every.setSpacing(10)
        self._rb_every_n = QRadioButton("A cada")
        self._mode_group.addButton(self._rb_every_n)
        row_every.addWidget(self._rb_every_n)

        self._every_n_spin = QSpinBox()
        self._every_n_spin.setRange(1, self._total_pages)
        self._every_n_spin.setValue(min(2, self._total_pages))
        self._every_n_spin.setSuffix(" página(s) por arquivo")
        self._every_n_spin.setMinimumWidth(190)
        row_every.addWidget(self._every_n_spin)
        row_every.addStretch()
        mode_layout.addLayout(row_every)

        # Opção 3: Uma página por arquivo
        self._rb_single = QRadioButton(
            f"Extrair cada página em um PDF separado ({self._total_pages} arquivo(s))"
        )
        self._mode_group.addButton(self._rb_single)
        mode_layout.addWidget(self._rb_single)

        # Opção 4: Por tamanho máximo aproximado (MB)
        row_size = QHBoxLayout()
        row_size.setSpacing(10)
        self._rb_max_size = QRadioButton("Por tamanho máximo aproximado")
        self._mode_group.addButton(self._rb_max_size)
        row_size.addWidget(self._rb_max_size)

        self._max_size_spin = QDoubleSpinBox()
        self._max_size_spin.setRange(0.5, 500.0)
        self._max_size_spin.setSingleStep(0.5)
        self._max_size_spin.setDecimals(1)
        self._max_size_spin.setValue(5.0)
        self._max_size_spin.setSuffix(" MB")
        self._max_size_spin.setMinimumWidth(110)
        row_size.addWidget(self._max_size_spin)
        row_size.addStretch()
        mode_layout.addLayout(row_size)

        self.body_layout.addWidget(mode_card)

        # --- Cartão de Destino e Prefixo ---
        dest_card = QFrame()
        dest_card.setObjectName("OptionCard")
        dest_layout = QVBoxLayout(dest_card)
        dest_layout.setContentsMargins(14, 12, 14, 12)
        dest_layout.setSpacing(10)

        dest_heading = QLabel("DESTINO E NOMENCLATURA")
        dest_heading.setObjectName("SectionHeading")
        dest_layout.addWidget(dest_heading)

        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)
        dir_lbl = QLabel("Pasta:")
        dir_lbl.setFixedWidth(56)
        dir_row.addWidget(dir_lbl)

        self._dir_input = QLineEdit(str(Path(initial_dir)))
        self._dir_input.setPlaceholderText("Escolha a pasta onde os PDFs serão salvos...")
        dir_row.addWidget(self._dir_input, stretch=1)

        browse_btn = QPushButton("Escolher...")
        browse_btn.setObjectName("SecondaryButton")
        browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        browse_btn.setIcon(svg_icon("folder_open", palette.text, size=14))
        browse_btn.clicked.connect(self._choose_directory)
        dir_row.addWidget(browse_btn)
        dest_layout.addLayout(dir_row)

        prefix_row = QHBoxLayout()
        prefix_row.setSpacing(8)
        prefix_lbl = QLabel("Prefixo:")
        prefix_lbl.setFixedWidth(56)
        prefix_row.addWidget(prefix_lbl)

        safe_default = PdfEngine.sanitize_filename_prefix(default_prefix, "documento")
        self._prefix_input = QLineEdit(safe_default)
        self._prefix_input.setPlaceholderText("Ex.: contrato")
        prefix_row.addWidget(self._prefix_input, stretch=1)
        dest_layout.addLayout(prefix_row)

        self.body_layout.addWidget(dest_card)

        # --- Prévia ao Vivo ---
        self._preview_banner = QFrame()
        self._preview_banner.setObjectName("PreviewBanner")
        self._preview_banner.setProperty("tone", "info")
        pv_row = QHBoxLayout(self._preview_banner)
        pv_row.setContentsMargins(12, 10, 12, 10)
        pv_row.setSpacing(10)

        self._preview_icon = QLabel()
        self._preview_icon.setFixedSize(18, 18)
        pv_row.addWidget(self._preview_icon, alignment=Qt.AlignmentFlag.AlignTop)

        self._preview_lbl = QLabel()
        self._preview_lbl.setWordWrap(True)
        self._preview_lbl.setStyleSheet("font-size: 12px;")
        pv_row.addWidget(self._preview_lbl, stretch=1)
        self.body_layout.addWidget(self._preview_banner)

        # --- Rodapé ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self._confirm_btn = QPushButton("Dividir PDF")
        self._confirm_btn.setObjectName("PrimaryButton")
        self._confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._confirm_btn.setIcon(svg_icon("scissors", "#FFFFFF", size=15))
        self._confirm_btn.setDefault(True)
        self._confirm_btn.clicked.connect(self._on_confirm)
        btn_row.addWidget(self._confirm_btn)
        self.body_layout.addLayout(btn_row)

        # Conexões reativas
        self._rb_ranges.toggled.connect(self._sync_controls)
        self._rb_every_n.toggled.connect(self._sync_controls)
        self._rb_single.toggled.connect(self._sync_controls)
        self._rb_max_size.toggled.connect(self._sync_controls)
        self._ranges_input.textChanged.connect(self._update_preview)
        self._every_n_spin.valueChanged.connect(self._update_preview)
        self._max_size_spin.valueChanged.connect(self._update_preview)
        self._prefix_input.textChanged.connect(self._update_preview)
        self._dir_input.textChanged.connect(self._update_preview)

        self._rb_ranges.setChecked(True)
        self._sync_controls()

    @property
    def output_dir(self) -> Path:
        return Path(self._dir_input.text().strip())

    @property
    def split_options(self) -> SplitOptions:
        return SplitOptions(
            mode=self._current_mode(),
            ranges_expression=self._ranges_input.text().strip(),
            pages_per_file=self._every_n_spin.value(),
            max_size_mb=self._max_size_spin.value(),
            file_prefix=PdfEngine.sanitize_filename_prefix(self._prefix_input.text(), "documento"),
        )

    def _current_mode(self) -> SplitMode:
        if self._rb_ranges.isChecked():
            return SplitMode.RANGES
        if self._rb_every_n.isChecked():
            return SplitMode.EVERY_N_PAGES
        if self._rb_single.isChecked():
            return SplitMode.SINGLE_PAGES
        return SplitMode.MAX_SIZE_MB

    def _choose_directory(self) -> None:
        current = self._dir_input.text().strip() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Escolher pasta de destino para os PDFs divididos",
            current,
        )
        if chosen:
            self._dir_input.setText(chosen)

    def _sync_controls(self) -> None:
        mode = self._current_mode()
        self._ranges_input.setEnabled(mode == SplitMode.RANGES)
        self._every_n_spin.setEnabled(mode == SplitMode.EVERY_N_PAGES)
        self._max_size_spin.setEnabled(mode == SplitMode.MAX_SIZE_MB)
        self._update_preview()

    def _set_preview_state(self, message: str, is_error: bool) -> None:
        self._preview_banner.setProperty("tone", "error" if is_error else "info")
        self._preview_banner.style().unpolish(self._preview_banner)
        self._preview_banner.style().polish(self._preview_banner)

        icon_name = "alert_circle" if is_error else "layers"
        color = self._palette.danger if is_error else self._palette.accent
        self._preview_icon.setPixmap(render_svg_pixmap(icon_name, color, size=16))
        self._preview_lbl.setText(message)
        self._confirm_btn.setEnabled(not is_error)

    def _update_preview(self) -> None:
        if not self._dir_input.text().strip():
            self._set_preview_state("Escolha uma pasta de destino para salvar os arquivos.", True)
            return

        opts = self.split_options
        prefix = opts.file_prefix

        if opts.mode == SplitMode.MAX_SIZE_MB:
            self._set_preview_state(
                f"Os arquivos serão divididos automaticamente em partes de até "
                f"~{opts.max_size_mb:.1f} MB ({prefix}_01.pdf, {prefix}_02.pdf...).",
                is_error=False,
            )
            return

        try:
            groups = PdfEngine.plan_split_groups(self._total_pages, opts)
        except ValueError as exc:
            self._set_preview_state(str(exc), is_error=True)
            return

        count = len(groups)
        pad = max(2, len(str(count)))
        samples: list[str] = []
        for idx, group in enumerate(groups[:3], start=1):
            label = (
                f"pág. {group[0] + 1}"
                if len(group) == 1
                else f"págs. {group[0] + 1}-{group[-1] + 1}"
            )
            samples.append(f"{prefix}_{idx:0{pad}d}.pdf ({label})")

        extra = f" e +{count - 3} outro(s)" if count > 3 else ""
        f_word = "arquivo PDF" if count == 1 else "arquivos PDF"
        self._set_preview_state(
            f"Serão gerados <b>{count} {f_word}</b>: {', '.join(samples)}{extra}.",
            is_error=False,
        )

    def _on_confirm(self) -> None:
        if self._confirm_btn.isEnabled():
            self.accept()
