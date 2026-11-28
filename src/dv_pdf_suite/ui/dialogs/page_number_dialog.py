"""Diálogo frameless moderno para Numeração de Páginas com prévia ao vivo (RF-08.2)."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.core.pdf_tools import (
    PageNumberOptions,
    PageNumberPosition,
    format_page_number_label,
    render_page_number_preview,
)
from dv_pdf_suite.models.document import PageItem, SourceDocument
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette

_TEMPLATE_PRESETS: tuple[tuple[str, str], ...] = (
    ("Página 1 de 10", "Página {n} de {total}"),
    ("1 / 10", "{n} / {total}"),
    ("Apenas número (1, 2, 3...)", "{n}"),
    ("Pág. 1", "Pág. {n}"),
    ("- 1 -", "- {n} -"),
)

_POSITIONS: tuple[tuple[str, PageNumberPosition], ...] = (
    ("Rodapé — Centro", PageNumberPosition.BOTTOM_CENTER),
    ("Rodapé — Direita", PageNumberPosition.BOTTOM_RIGHT),
    ("Rodapé — Esquerda", PageNumberPosition.BOTTOM_LEFT),
    ("Cabeçalho — Centro", PageNumberPosition.TOP_CENTER),
    ("Cabeçalho — Direita", PageNumberPosition.TOP_RIGHT),
    ("Cabeçalho — Esquerda", PageNumberPosition.TOP_LEFT),
)

_COLORS = ("#374151", "#111827", "#6B7280", "#E11D48", "#2563EB")


class PageNumberDialog(FramelessDialogBase):
    """Configura formato, posição, página inicial e estilo da numeração com prévia real."""

    def __init__(
        self,
        preview_page: PageItem,
        documents: dict[str, SourceDocument],
        total_pages: int,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title="Numerar Páginas", palette=palette, parent=parent)
        self._preview_page = preview_page
        self._documents = documents
        self._total_pages = max(1, total_pages)
        self._color_hex = "#374151"
        self.setFixedWidth(740)

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(75)
        self._preview_timer.timeout.connect(self._render_preview)

        columns = QHBoxLayout()
        columns.setSpacing(16)

        # --- Coluna Esquerda: Controles ---
        left = QVBoxLayout()
        left.setSpacing(10)

        fmt_card = QFrame()
        fmt_card.setObjectName("OptionCard")
        f_layout = QVBoxLayout(fmt_card)
        f_layout.setContentsMargins(14, 12, 14, 12)
        f_layout.setSpacing(8)

        f_heading = QLabel("FORMATO E POSIÇÃO")
        f_heading.setObjectName("SectionHeading")
        f_layout.addWidget(f_heading)

        self._preset_combo = QComboBox()
        for label, tpl in _TEMPLATE_PRESETS:
            self._preset_combo.addItem(label, tpl)
        f_layout.addWidget(self._row("Modelo:", self._preset_combo))

        self._template_input = QLineEdit("Página {n} de {total}")
        self._template_input.setPlaceholderText("Use {n} para página e {total} para total")
        f_layout.addWidget(self._row("Texto:", self._template_input))

        self._pos_combo = QComboBox()
        for label, pos_enum in _POSITIONS:
            self._pos_combo.addItem(label, pos_enum)
        f_layout.addWidget(self._row("Posição:", self._pos_combo))

        left.addWidget(fmt_card)

        # --- Intervalo e Aparência ---
        num_card = QFrame()
        num_card.setObjectName("OptionCard")
        n_layout = QVBoxLayout(num_card)
        n_layout.setContentsMargins(14, 12, 14, 12)
        n_layout.setSpacing(8)

        n_heading = QLabel("INÍCIO E ESTILO")
        n_heading.setObjectName("SectionHeading")
        n_layout.addWidget(n_heading)

        self._start_num_spin = QSpinBox()
        self._start_num_spin.setRange(1, 9999)
        self._start_num_spin.setValue(1)
        n_layout.addWidget(self._row("Número inicial:", self._start_num_spin))

        self._start_from_spin = QSpinBox()
        self._start_from_spin.setRange(1, self._total_pages)
        self._start_from_spin.setValue(1)
        self._start_from_spin.setToolTip("Informe 2 para pular a capa e começar na página 2")
        n_layout.addWidget(self._row("A partir da pág.:", self._start_from_spin))

        self._font_spin = QSpinBox()
        self._font_spin.setRange(8, 28)
        self._font_spin.setValue(11)
        self._font_spin.setSuffix(" pt")
        n_layout.addWidget(self._row("Tamanho fonte:", self._font_spin))

        self._margin_spin = QSpinBox()
        self._margin_spin.setRange(12, 80)
        self._margin_spin.setValue(28)
        self._margin_spin.setSuffix(" pt")
        n_layout.addWidget(self._row("Margem borda:", self._margin_spin))

        color_wrap = QWidget()
        c_row = QHBoxLayout(color_wrap)
        c_row.setContentsMargins(0, 0, 0, 0)
        c_row.setSpacing(6)
        self._swatches: list[tuple[str, QPushButton]] = []
        for hx in _COLORS:
            sw = QPushButton()
            sw.setFixedSize(22, 22)
            sw.setCursor(Qt.CursorShape.PointingHandCursor)
            sw.clicked.connect(lambda _=False, col=hx: self._set_color(col))
            self._swatches.append((hx, sw))
            c_row.addWidget(sw)
        c_row.addStretch()
        n_layout.addWidget(self._row("Cor:", color_wrap))

        left.addWidget(num_card)

        # Exemplo textual rápido
        self._sample_lbl = QLabel()
        self._sample_lbl.setObjectName("MutedLabel")
        self._sample_lbl.setWordWrap(True)
        left.addWidget(self._sample_lbl)
        left.addStretch()

        columns.addLayout(left, stretch=3)

        # --- Coluna Direita: Prévia Visual ---
        right_card = QFrame()
        right_card.setObjectName("OptionCard")
        right_card.setFixedWidth(285)
        r_layout = QVBoxLayout(right_card)
        r_layout.setContentsMargins(14, 12, 14, 12)
        r_layout.setSpacing(8)

        pv_heading = QLabel("PRÉVIA AO VIVO")
        pv_heading.setObjectName("SectionHeading")
        r_layout.addWidget(pv_heading)

        self._preview_lbl = QLabel()
        self._preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_lbl.setMinimumHeight(320)
        self._preview_lbl.setStyleSheet(
            f"background-color: {palette.surface_alt}; border: 1px solid {palette.border}; "
            "border-radius: 10px; padding: 8px;"
        )
        r_layout.addWidget(self._preview_lbl, stretch=1)

        pv_hint = QLabel("Dica: use 'A partir da pág. 2' para não numerar a capa.")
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

        ok_btn = QPushButton("Numerar e Salvar...")
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.setIcon(svg_icon("hash", "#FFFFFF", size=15))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        self.body_layout.addLayout(btn_row)

        # Conexões reativas
        self._preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        self._template_input.textChanged.connect(self._schedule_preview)
        self._pos_combo.currentIndexChanged.connect(self._schedule_preview)
        self._start_num_spin.valueChanged.connect(self._schedule_preview)
        self._start_from_spin.valueChanged.connect(self._schedule_preview)
        self._font_spin.valueChanged.connect(self._schedule_preview)
        self._margin_spin.valueChanged.connect(self._schedule_preview)

        self._refresh_swatches()
        self._render_preview()

    @staticmethod
    def _row(label_text: str, field: QWidget) -> QWidget:
        wrap = QWidget()
        layout = QHBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        lbl = QLabel(label_text)
        lbl.setFixedWidth(104)
        layout.addWidget(lbl)
        layout.addWidget(field, stretch=1)
        return wrap

    def _on_preset_changed(self) -> None:
        tpl = self._preset_combo.currentData()
        if isinstance(tpl, str):
            self._template_input.setText(tpl)

    def _refresh_swatches(self) -> None:
        for hx, btn in self._swatches:
            border = (
                f"2.5px solid {self._palette.text}"
                if hx.lower() == self._color_hex.lower()
                else f"1px solid {self._palette.border_strong}"
            )
            btn.setStyleSheet(f"background-color: {hx}; border-radius: 11px; border: {border};")

    def _set_color(self, hx: str) -> None:
        self._color_hex = hx
        self._refresh_swatches()
        self._schedule_preview()

    def _schedule_preview(self) -> None:
        self._preview_timer.start()

    @property
    def page_number_options(self) -> PageNumberOptions:
        pos = self._pos_combo.currentData()
        return PageNumberOptions(
            template=self._template_input.text().strip() or "{n}",
            position=pos
            if isinstance(pos, PageNumberPosition)
            else PageNumberPosition.BOTTOM_CENTER,
            start_number=self._start_num_spin.value(),
            start_from_page=self._start_from_spin.value(),
            font_size=self._font_spin.value(),
            margin_pt=float(self._margin_spin.value()),
            color_hex=self._color_hex,
        )

    def _render_preview(self) -> None:
        opts = self.page_number_options
        numbered_count = max(1, self._total_pages - (opts.start_from_page - 1))
        total_display = opts.start_number + numbered_count - 1
        example = format_page_number_label(opts.template, opts.start_number, total_display)
        self._sample_lbl.setText(
            f"Exemplo na 1ª página numerada (pág. {opts.start_from_page}): «{example}»"
        )
        try:
            rendered = render_page_number_preview(
                page_item=self._preview_page,
                documents=self._documents,
                options=opts,
                sample_number=opts.start_number,
                sample_total=total_display,
                max_side_px=300,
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
                245,
                305,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._preview_lbl.setPixmap(scaled)
        except Exception:
            self._preview_lbl.setText("Prévia indisponível")
