"""Diálogo frameless moderno para Exportar Páginas como Imagens PNG/JPEG (RF-06.2)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.core.pdf_engine import ImageExportFormat, ImageExportOptions, PdfEngine
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette

_DPI_PRESETS: tuple[tuple[str, int], ...] = (
    ("72 DPI — Tela / Web (Leve)", 72),
    ("150 DPI — Equilibrado (Recomendado)", 150),
    ("300 DPI — Alta Resolução / Impressão", 300),
)


class ExportImagesDialog(FramelessDialogBase):
    """Configura formato (PNG/JPEG), DPI, qualidade, escopo e pasta para exportação de imagens."""

    def __init__(
        self,
        total_pages: int,
        selected_count: int,
        initial_dir: str | Path,
        default_prefix: str,
        palette: ThemePalette,
        prefer_selected: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title="Exportar Páginas como Imagens", palette=palette, parent=parent)
        self._total_pages = max(1, total_pages)
        self._selected_count = max(0, selected_count)
        self.setFixedWidth(520)

        # --- Cartão de Escopo ---
        scope_card = QFrame()
        scope_card.setObjectName("OptionCard")
        scope_layout = QVBoxLayout(scope_card)
        scope_layout.setContentsMargins(14, 12, 14, 12)
        scope_layout.setSpacing(8)

        scope_heading = QLabel("PÁGINAS A EXPORTAR")
        scope_heading.setObjectName("SectionHeading")
        scope_layout.addWidget(scope_heading)

        self._scope_group = QButtonGroup(self)
        self._rb_all = QRadioButton(f"Todas as páginas do workspace ({self._total_pages})")
        self._scope_group.addButton(self._rb_all)
        scope_layout.addWidget(self._rb_all)

        self._rb_selected = QRadioButton(f"Apenas páginas selecionadas ({self._selected_count})")
        self._scope_group.addButton(self._rb_selected)
        self._rb_selected.setEnabled(self._selected_count > 0)
        scope_layout.addWidget(self._rb_selected)

        if prefer_selected and self._selected_count > 0:
            self._rb_selected.setChecked(True)
        else:
            self._rb_all.setChecked(True)

        self.body_layout.addWidget(scope_card)

        # --- Cartão de Formato & Resolução ---
        fmt_card = QFrame()
        fmt_card.setObjectName("OptionCard")
        fmt_layout = QVBoxLayout(fmt_card)
        fmt_layout.setContentsMargins(14, 12, 14, 12)
        fmt_layout.setSpacing(10)

        fmt_heading = QLabel("FORMATO E RESOLUÇÃO")
        fmt_heading.setObjectName("SectionHeading")
        fmt_layout.addWidget(fmt_heading)

        fmt_row = QHBoxLayout()
        fmt_row.setSpacing(18)
        self._format_group = QButtonGroup(self)
        self._rb_png = QRadioButton("PNG (Sem perda · Textos nítidos)")
        self._rb_jpg = QRadioButton("JPEG (Menor tamanho)")
        self._format_group.addButton(self._rb_png)
        self._format_group.addButton(self._rb_jpg)
        self._rb_png.setChecked(True)
        fmt_row.addWidget(self._rb_png)
        fmt_row.addWidget(self._rb_jpg)
        fmt_row.addStretch()
        fmt_layout.addLayout(fmt_row)

        # Qualidade JPEG (ativa apenas quando JPEG está selecionado)
        self._quality_container = QWidget()
        q_row = QHBoxLayout(self._quality_container)
        q_row.setContentsMargins(0, 0, 0, 0)
        q_row.setSpacing(10)
        q_lbl = QLabel("Qualidade JPEG:")
        q_lbl.setObjectName("MutedLabel")
        q_row.addWidget(q_lbl)

        self._quality_slider = QSlider(Qt.Orientation.Horizontal)
        self._quality_slider.setRange(60, 100)
        self._quality_slider.setValue(90)
        q_row.addWidget(self._quality_slider, stretch=1)

        self._quality_val = QLabel("90%")
        self._quality_val.setFixedWidth(38)
        self._quality_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._quality_val.setStyleSheet("font-weight: 700; font-size: 12px;")
        q_row.addWidget(self._quality_val)
        fmt_layout.addWidget(self._quality_container)

        dpi_row = QHBoxLayout()
        dpi_row.setSpacing(10)
        dpi_lbl = QLabel("Resolução:")
        dpi_lbl.setFixedWidth(74)
        dpi_row.addWidget(dpi_lbl)

        self._dpi_combo = QComboBox()
        for label, dpi_val in _DPI_PRESETS:
            self._dpi_combo.addItem(label, dpi_val)
        self._dpi_combo.setCurrentIndex(1)  # 150 DPI padrão
        dpi_row.addWidget(self._dpi_combo, stretch=1)
        fmt_layout.addLayout(dpi_row)

        self.body_layout.addWidget(fmt_card)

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
        self._dir_input.setPlaceholderText("Escolha a pasta onde as imagens serão salvas...")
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

        safe_default = PdfEngine.sanitize_filename_prefix(default_prefix, "pagina")
        self._prefix_input = QLineEdit(safe_default)
        self._prefix_input.setPlaceholderText("Ex.: pagina")
        prefix_row.addWidget(self._prefix_input, stretch=1)
        dest_layout.addLayout(prefix_row)

        self.body_layout.addWidget(dest_card)

        # --- Prévia Dinâmica ---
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

        self._confirm_btn = QPushButton("Exportar Imagens")
        self._confirm_btn.setObjectName("PrimaryButton")
        self._confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._confirm_btn.setIcon(svg_icon("image", "#FFFFFF", size=15))
        self._confirm_btn.setDefault(True)
        self._confirm_btn.clicked.connect(self._on_confirm)
        btn_row.addWidget(self._confirm_btn)
        self.body_layout.addLayout(btn_row)

        # Conexões reativas
        self._rb_all.toggled.connect(self._update_preview)
        self._rb_selected.toggled.connect(self._update_preview)
        self._rb_png.toggled.connect(self._sync_format_controls)
        self._rb_jpg.toggled.connect(self._sync_format_controls)
        self._quality_slider.valueChanged.connect(self._on_quality_changed)
        self._dpi_combo.currentIndexChanged.connect(self._update_preview)
        self._prefix_input.textChanged.connect(self._update_preview)
        self._dir_input.textChanged.connect(self._update_preview)

        self._sync_format_controls()

    @property
    def output_dir(self) -> Path:
        return Path(self._dir_input.text().strip())

    @property
    def use_selected_only(self) -> bool:
        return self._rb_selected.isChecked() and self._selected_count > 0

    @property
    def image_options(self) -> ImageExportOptions:
        fmt = ImageExportFormat.PNG if self._rb_png.isChecked() else ImageExportFormat.JPEG
        dpi = int(self._dpi_combo.currentData())
        return ImageExportOptions(
            image_format=fmt,
            dpi=dpi,
            jpeg_quality=self._quality_slider.value(),
            file_prefix=PdfEngine.sanitize_filename_prefix(self._prefix_input.text(), "pagina"),
        )

    def _choose_directory(self) -> None:
        current = self._dir_input.text().strip() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Escolher pasta de destino para as imagens",
            current,
        )
        if chosen:
            self._dir_input.setText(chosen)

    def _on_quality_changed(self, value: int) -> None:
        self._quality_val.setText(f"{value}%")
        self._update_preview()

    def _sync_format_controls(self) -> None:
        is_jpg = self._rb_jpg.isChecked()
        self._quality_container.setVisible(is_jpg)
        self._update_preview()
        self.adjustSize()

    def _update_preview(self) -> None:
        has_dir = bool(self._dir_input.text().strip())
        self._preview_banner.setProperty("tone", "info" if has_dir else "error")
        self._preview_banner.style().unpolish(self._preview_banner)
        self._preview_banner.style().polish(self._preview_banner)

        if not has_dir:
            self._preview_icon.setPixmap(
                render_svg_pixmap("alert_circle", self._palette.danger, size=16)
            )
            self._preview_lbl.setText("Escolha uma pasta de destino para salvar as imagens.")
            self._confirm_btn.setEnabled(False)
            return

        opts = self.image_options
        count = self._selected_count if self.use_selected_only else self._total_pages
        ext = ".png" if opts.image_format == ImageExportFormat.PNG else ".jpg"
        fmt_name = (
            "PNG" if opts.image_format == ImageExportFormat.PNG else f"JPEG ({opts.jpeg_quality}%)"
        )
        pad = max(3, len(str(count)))
        first_name = f"{opts.file_prefix}_{1:0{pad}d}{ext}"
        if count == 1:
            names = first_name
            i_word = "imagem"
        else:
            last_name = f"{opts.file_prefix}_{count:0{pad}d}{ext}"
            names = f"{first_name} … {last_name}"
            i_word = "imagens"

        self._preview_icon.setPixmap(render_svg_pixmap("image", self._palette.accent, size=16))
        self._preview_lbl.setText(
            f"Serão exportadas <b>{count} {i_word}</b> em {fmt_name} · {opts.dpi} DPI: {names}"
        )
        self._confirm_btn.setEnabled(True)

    def _on_confirm(self) -> None:
        if self._confirm_btn.isEnabled():
            self.accept()
