"""Diálogo frameless moderno para Marca d'Água com prévia real ao vivo (RF-08.1)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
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

from dv_pdf_suite.core.pdf_tools import (
    WatermarkOptions,
    WatermarkPosition,
    WatermarkType,
    render_watermark_preview,
)
from dv_pdf_suite.models.document import PageItem, SourceDocument
from dv_pdf_suite.ui.dialogs.color_picker_dialog import ModernColorPickerDialog
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette

_TEXT_PRESETS = ("CONFIDENCIAL", "RASCUNHO", "CÓPIA", "APROVADO")
_COLOR_SWATCHES = ("#E11D48", "#64748B", "#111827", "#2563EB", "#059669", "#D97706")
_POSITIONS: tuple[tuple[str, WatermarkPosition], ...] = (
    ("Centro da página", WatermarkPosition.CENTER),
    ("Mosaico (Página inteira)", WatermarkPosition.TILE),
    ("Canto superior esquerdo", WatermarkPosition.TOP_LEFT),
    ("Canto superior direito", WatermarkPosition.TOP_RIGHT),
    ("Canto inferior esquerdo", WatermarkPosition.BOTTOM_LEFT),
    ("Canto inferior direito", WatermarkPosition.BOTTOM_RIGHT),
)


class WatermarkDialog(FramelessDialogBase):
    """Configura marca d'água de texto ou imagem com prévia visual da página real."""

    def __init__(
        self,
        preview_page: PageItem,
        documents: dict[str, SourceDocument],
        total_pages: int,
        selected_rows: list[int],
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title="Aplicar Marca d'Água", palette=palette, parent=parent)
        self._preview_page = preview_page
        self._documents = documents
        self._total_pages = total_pages
        self._selected_rows = list(selected_rows)
        self._color_hex = "#E11D48"
        self.setFixedWidth(790)

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(75)
        self._preview_timer.timeout.connect(self._render_preview)

        columns = QHBoxLayout()
        columns.setSpacing(16)

        # ===================================================================
        # Coluna Esquerda: Controles
        # ===================================================================
        left = QVBoxLayout()
        left.setSpacing(10)

        # --- Tipo & Conteúdo ---
        type_card = QFrame()
        type_card.setObjectName("OptionCard")
        t_layout = QVBoxLayout(type_card)
        t_layout.setContentsMargins(14, 12, 14, 12)
        t_layout.setSpacing(8)

        t_heading = QLabel("CONTEÚDO DA MARCA D'ÁGUA")
        t_heading.setObjectName("SectionHeading")
        t_layout.addWidget(t_heading)

        type_row = QHBoxLayout()
        type_row.setSpacing(16)
        self._type_group = QButtonGroup(self)
        self._rb_text = QRadioButton("Texto")
        self._rb_image = QRadioButton("Imagem / Logotipo (PNG, JPG)")
        self._type_group.addButton(self._rb_text)
        self._type_group.addButton(self._rb_image)
        self._rb_text.setChecked(True)
        type_row.addWidget(self._rb_text)
        type_row.addWidget(self._rb_image)
        type_row.addStretch()
        t_layout.addLayout(type_row)

        # Painel de Texto
        self._text_box = QWidget()
        tb_layout = QVBoxLayout(self._text_box)
        tb_layout.setContentsMargins(0, 2, 0, 0)
        tb_layout.setSpacing(6)

        self._text_input = QLineEdit("CONFIDENCIAL")
        self._text_input.setPlaceholderText("Digite o texto da marca d'água...")
        tb_layout.addWidget(self._text_input)

        presets_row = QHBoxLayout()
        presets_row.setSpacing(6)
        for preset in _TEXT_PRESETS:
            pill = QPushButton(preset)
            pill.setObjectName("SecondaryButton")
            pill.setCursor(Qt.CursorShape.PointingHandCursor)
            pill.setStyleSheet("padding: 3px 8px; font-size: 11px;")
            pill.clicked.connect(lambda _=False, txt=preset: self._text_input.setText(txt))
            presets_row.addWidget(pill)
        presets_row.addStretch()
        tb_layout.addLayout(presets_row)
        t_layout.addWidget(self._text_box)

        # Painel de Imagem
        self._img_box = QWidget()
        ib_row = QHBoxLayout(self._img_box)
        ib_row.setContentsMargins(0, 2, 0, 0)
        ib_row.setSpacing(8)
        self._img_path_input = QLineEdit()
        self._img_path_input.setPlaceholderText("Escolha um arquivo PNG ou JPG...")
        ib_row.addWidget(self._img_path_input, stretch=1)

        browse_img = QPushButton("Escolher...")
        browse_img.setObjectName("SecondaryButton")
        browse_img.setCursor(Qt.CursorShape.PointingHandCursor)
        browse_img.setIcon(svg_icon("image", palette.text, size=14))
        browse_img.clicked.connect(self._choose_image)
        ib_row.addWidget(browse_img)
        t_layout.addWidget(self._img_box)

        left.addWidget(type_card)

        # --- Estilo & Posição ---
        style_card = QFrame()
        style_card.setObjectName("OptionCard")
        s_layout = QVBoxLayout(style_card)
        s_layout.setContentsMargins(14, 12, 14, 12)
        s_layout.setSpacing(8)

        s_heading = QLabel("APARÊNCIA E POSICIONAMENTO")
        s_heading.setObjectName("SectionHeading")
        s_layout.addWidget(s_heading)

        # Opacidade
        self._opacity_slider, self._opacity_val = self._add_slider_row(
            s_layout, "Opacidade:", 5, 95, 25, "%"
        )
        # Rotação
        self._rot_slider, self._rot_val = self._add_slider_row(
            s_layout, "Rotação:", -90, 90, 45, "°"
        )
        # Tamanho (fonte ou escala da imagem)
        self._size_slider, self._size_val = self._add_slider_row(
            s_layout, "Tamanho:", 16, 110, 48, " pt"
        )

        # Cor do texto
        self._color_row_widget = QWidget()
        c_row = QHBoxLayout(self._color_row_widget)
        c_row.setContentsMargins(0, 0, 0, 0)
        c_row.setSpacing(6)
        c_lbl = QLabel("Cor:")
        c_lbl.setFixedWidth(74)
        c_row.addWidget(c_lbl)

        self._swatch_buttons: list[tuple[str, QPushButton]] = []
        for hex_col in _COLOR_SWATCHES:
            sw = QPushButton()
            sw.setFixedSize(22, 22)
            sw.setCursor(Qt.CursorShape.PointingHandCursor)
            sw.clicked.connect(lambda _=False, hx=hex_col: self._set_color(hx))
            self._swatch_buttons.append((hex_col, sw))
            c_row.addWidget(sw)

        custom_col_btn = QPushButton("Outra...")
        custom_col_btn.setObjectName("SecondaryButton")
        custom_col_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        custom_col_btn.setStyleSheet("padding: 3px 9px; font-size: 11px;")
        custom_col_btn.clicked.connect(self._pick_custom_color)
        c_row.addWidget(custom_col_btn)
        c_row.addStretch()
        s_layout.addWidget(self._color_row_widget)

        # Posição
        pos_row = QHBoxLayout()
        pos_row.setSpacing(8)
        pos_lbl = QLabel("Posição:")
        pos_lbl.setFixedWidth(74)
        pos_row.addWidget(pos_lbl)
        self._pos_combo = QComboBox()
        for label, pos_enum in _POSITIONS:
            self._pos_combo.addItem(label, pos_enum)
        pos_row.addWidget(self._pos_combo, stretch=1)
        s_layout.addLayout(pos_row)

        self._behind_cb = QCheckBox("Colocar atrás do conteúdo (camada de fundo)")
        s_layout.addWidget(self._behind_cb)

        left.addWidget(style_card)

        # --- Escopo ---
        scope_card = QFrame()
        scope_card.setObjectName("OptionCard")
        sc_layout = QVBoxLayout(scope_card)
        sc_layout.setContentsMargins(14, 10, 14, 10)
        sc_layout.setSpacing(6)

        self._scope_group = QButtonGroup(self)
        self._rb_all = QRadioButton(f"Aplicar em todas as páginas ({total_pages})")
        self._rb_sel = QRadioButton(f"Apenas páginas selecionadas ({len(selected_rows)})")
        self._scope_group.addButton(self._rb_all)
        self._scope_group.addButton(self._rb_sel)
        self._rb_all.setChecked(True)
        self._rb_sel.setEnabled(bool(selected_rows))
        sc_layout.addWidget(self._rb_all)
        sc_layout.addWidget(self._rb_sel)
        left.addWidget(scope_card)

        columns.addLayout(left, stretch=3)

        # ===================================================================
        # Coluna Direita: Prévia Visual ao Vivo
        # ===================================================================
        right_card = QFrame()
        right_card.setObjectName("OptionCard")
        right_card.setFixedWidth(295)
        r_layout = QVBoxLayout(right_card)
        r_layout.setContentsMargins(14, 12, 14, 12)
        r_layout.setSpacing(8)

        pv_heading = QLabel("PRÉVIA AO VIVO")
        pv_heading.setObjectName("SectionHeading")
        r_layout.addWidget(pv_heading)

        self._preview_lbl = QLabel()
        self._preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_lbl.setMinimumHeight(340)
        self._preview_lbl.setStyleSheet(
            f"background-color: {palette.surface_alt}; border: 1px solid {palette.border}; "
            "border-radius: 10px; padding: 8px;"
        )
        r_layout.addWidget(self._preview_lbl, stretch=1)

        pv_hint = QLabel("Visualização real aplicada sobre a 1ª página do workspace.")
        pv_hint.setObjectName("MutedLabel")
        pv_hint.setWordWrap(True)
        pv_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        r_layout.addWidget(pv_hint)

        columns.addWidget(right_card)
        self.body_layout.addLayout(columns)

        # --- Rodapé ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self._confirm_btn = QPushButton("Aplicar e Salvar...")
        self._confirm_btn.setObjectName("PrimaryButton")
        self._confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._confirm_btn.setIcon(svg_icon("droplet", "#FFFFFF", size=15))
        self._confirm_btn.setDefault(True)
        self._confirm_btn.clicked.connect(self._on_confirm)
        btn_row.addWidget(self._confirm_btn)
        self.body_layout.addLayout(btn_row)

        # Conexões reativas
        self._rb_text.toggled.connect(self._sync_mode)
        self._rb_image.toggled.connect(self._sync_mode)
        self._text_input.textChanged.connect(self._schedule_preview)
        self._img_path_input.textChanged.connect(self._schedule_preview)
        self._opacity_slider.valueChanged.connect(self._on_sliders_changed)
        self._rot_slider.valueChanged.connect(self._on_sliders_changed)
        self._size_slider.valueChanged.connect(self._on_sliders_changed)
        self._pos_combo.currentIndexChanged.connect(self._schedule_preview)
        self._behind_cb.toggled.connect(self._schedule_preview)

        self._refresh_swatches()
        self._sync_mode()
        self._render_preview()

    @staticmethod
    def _add_slider_row(
        parent: QVBoxLayout,
        label: str,
        low: int,
        high: int,
        default: int,
        suffix: str,
    ) -> tuple[QSlider, QLabel]:
        row = QHBoxLayout()
        row.setSpacing(8)
        lbl = QLabel(label)
        lbl.setFixedWidth(74)
        row.addWidget(lbl)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(low, high)
        slider.setValue(default)
        row.addWidget(slider, stretch=1)
        val = QLabel(f"{default}{suffix}")
        val.setFixedWidth(44)
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val.setStyleSheet("font-weight: 700; font-size: 12px;")
        row.addWidget(val)
        parent.addLayout(row)
        return slider, val

    def _refresh_swatches(self) -> None:
        for hex_col, btn in self._swatch_buttons:
            border = (
                f"2.5px solid {self._palette.text}"
                if hex_col.lower() == self._color_hex.lower()
                else f"1px solid {self._palette.border_strong}"
            )
            btn.setStyleSheet(
                f"background-color: {hex_col}; border-radius: 11px; border: {border};"
            )

    def _set_color(self, hex_col: str) -> None:
        self._color_hex = hex_col
        self._refresh_swatches()
        self._schedule_preview()

    def _pick_custom_color(self) -> None:
        dlg = ModernColorPickerDialog(
            initial_hex=self._color_hex,
            palette=self._palette,
            title="Escolher cor da marca d'água",
            parent=self,
        )
        if dlg.exec() == dlg.DialogCode.Accepted:
            self._set_color(dlg.selected_hex)

    def _choose_image(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Escolher imagem para marca d'água",
            str(Path.home()),
            "Imagens (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if chosen:
            self._img_path_input.setText(chosen)

    def _sync_mode(self) -> None:
        is_text = self._rb_text.isChecked()
        self._text_box.setVisible(is_text)
        self._color_row_widget.setVisible(is_text)
        self._img_box.setVisible(not is_text)

        self._size_slider.blockSignals(True)
        if is_text:
            self._size_slider.setRange(16, 110)
            self._size_slider.setValue(48)
        else:
            self._size_slider.setRange(12, 85)
            self._size_slider.setValue(35)
        self._size_slider.blockSignals(False)
        self._on_sliders_changed()

    def _on_sliders_changed(self) -> None:
        self._opacity_val.setText(f"{self._opacity_slider.value()}%")
        self._rot_val.setText(f"{self._rot_slider.value()}°")
        suffix = " pt" if self._rb_text.isChecked() else "%"
        self._size_val.setText(f"{self._size_slider.value()}{suffix}")
        self._schedule_preview()

    def _schedule_preview(self) -> None:
        self._validate()
        self._preview_timer.start()

    def _validate(self) -> None:
        if self._rb_text.isChecked():
            ok = bool(self._text_input.text().strip())
        else:
            raw = self._img_path_input.text().strip()
            ok = bool(raw) and Path(raw).is_file()
        self._confirm_btn.setEnabled(ok)

    @property
    def watermark_options(self) -> WatermarkOptions:
        is_text = self._rb_text.isChecked()
        img_raw = self._img_path_input.text().strip()
        pos = self._pos_combo.currentData()
        page_indices = (
            tuple(self._selected_rows) if self._rb_sel.isChecked() and self._selected_rows else None
        )
        return WatermarkOptions(
            watermark_type=WatermarkType.TEXT if is_text else WatermarkType.IMAGE,
            text=self._text_input.text().strip(),
            image_path=Path(img_raw) if (not is_text and img_raw) else None,
            opacity=self._opacity_slider.value() / 100.0,
            rotation=self._rot_slider.value(),
            font_size=self._size_slider.value() if is_text else 48,
            image_scale=(self._size_slider.value() / 100.0) if not is_text else 0.35,
            color_hex=self._color_hex,
            position=pos if isinstance(pos, WatermarkPosition) else WatermarkPosition.CENTER,
            behind_content=self._behind_cb.isChecked(),
            page_indices=page_indices,
        )

    def _render_preview(self) -> None:
        try:
            rendered = render_watermark_preview(
                page_item=self._preview_page,
                documents=self._documents,
                options=self.watermark_options,
                max_side_px=310,
            )
            qimg = QImage(
                rendered.data,
                rendered.width,
                rendered.height,
                rendered.bytes_per_line,
                QImage.Format.Format_RGB888,
            ).copy()
            pix = QPixmap.fromImage(qimg)
            scaled = pix.scaled(
                255,
                320,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._preview_lbl.setPixmap(scaled)
        except Exception:
            self._preview_lbl.setText("Prévia indisponível")

    def _on_confirm(self) -> None:
        if self._confirm_btn.isEnabled():
            self.accept()
