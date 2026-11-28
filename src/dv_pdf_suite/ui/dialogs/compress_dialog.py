"""Diálogo frameless moderno para Compressão e Otimização de PDF (RF-05.1, RF-05.2)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.core.pdf_tools import CompressionOptions, CompressionProfile, format_file_size
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class CompressDialog(FramelessDialogBase):
    """Permite escolher o perfil de compressão antes de salvar o PDF otimizado."""

    def __init__(
        self,
        total_pages: int,
        total_size_bytes: int,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title="Comprimir e Otimizar PDF", palette=palette, parent=parent)
        self.setFixedWidth(520)

        p_word = "página" if total_pages == 1 else "páginas"
        size_hint = f" · ~{format_file_size(total_size_bytes)}" if total_size_bytes > 0 else ""
        subtitle = QLabel(
            f"Workspace com <b>{total_pages} {p_word}</b>{size_hint}. "
            "Escolha o nível de compressão desejado:"
        )
        subtitle.setObjectName("MutedLabel")
        subtitle.setTextFormat(Qt.TextFormat.RichText)
        subtitle.setWordWrap(True)
        self.body_layout.addWidget(subtitle)

        # --- Cartão de Perfis ---
        card = QFrame()
        card.setObjectName("OptionCard")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(14, 12, 14, 12)
        c_layout.setSpacing(10)

        heading = QLabel("PERFIL DE COMPRESSÃO")
        heading.setObjectName("SectionHeading")
        c_layout.addWidget(heading)

        self._group = QButtonGroup(self)

        self._rb_light = self._add_profile_row(
            c_layout,
            "Leve (Alta Qualidade)",
            "Limpeza estrutural, deduplicação e compressão sem perda visual nas imagens.",
        )
        self._rb_balanced = self._add_profile_row(
            c_layout,
            "Equilibrado (Recomendado)",
            "Reamostragem inteligente de imagens (150 DPI, JPEG 75%) + otimização estrutural.",
        )
        self._rb_max = self._add_profile_row(
            c_layout,
            "Máxima Compressão (Web / E-mail)",
            "Menor tamanho de arquivo (105 DPI, JPEG 55%) + limpeza máxima de streams.",
        )

        self.body_layout.addWidget(card)

        # --- Opção extra de privacidade ---
        extra_card = QFrame()
        extra_card.setObjectName("OptionCard")
        e_layout = QVBoxLayout(extra_card)
        e_layout.setContentsMargins(14, 10, 14, 10)
        self._strip_meta_cb = QCheckBox(
            "Remover metadados pessoais (título, autor, programa criador)"
        )
        e_layout.addWidget(self._strip_meta_cb)
        self.body_layout.addWidget(extra_card)

        # --- Aviso informativo ---
        banner = QFrame()
        banner.setObjectName("PreviewBanner")
        b_row = QHBoxLayout(banner)
        b_row.setContentsMargins(12, 9, 12, 9)
        b_row.setSpacing(10)

        ic = QLabel()
        ic.setFixedSize(18, 18)
        ic.setPixmap(render_svg_pixmap("minimize_2", palette.accent, size=16))
        b_row.addWidget(ic, alignment=Qt.AlignmentFlag.AlignTop)

        msg = QLabel(
            "Textos e gráficos vetoriais continuam 100% selecionáveis. "
            "Ao final, exibiremos o comparativo exato de economia (%)."
        )
        msg.setWordWrap(True)
        msg.setStyleSheet("font-size: 12px;")
        b_row.addWidget(msg, stretch=1)
        self.body_layout.addWidget(banner)

        # --- Rodapé ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        ok_btn = QPushButton("Comprimir e Salvar...")
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.setIcon(svg_icon("minimize_2", "#FFFFFF", size=15))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        self.body_layout.addLayout(btn_row)

        self._rb_max.toggled.connect(self._on_max_toggled)
        self._rb_balanced.setChecked(True)

    def _add_profile_row(
        self, parent_layout: QVBoxLayout, title: str, description: str
    ) -> QRadioButton:
        box = QVBoxLayout()
        box.setSpacing(2)
        rb = QRadioButton(title)
        rb.setStyleSheet("font-weight: 600;")
        self._group.addButton(rb)
        box.addWidget(rb)

        desc = QLabel(description)
        desc.setObjectName("MutedLabel")
        desc.setWordWrap(True)
        desc.setContentsMargins(24, 0, 0, 0)
        box.addWidget(desc)
        parent_layout.addLayout(box)
        return rb

    def _on_max_toggled(self, checked: bool) -> None:
        if checked:
            self._strip_meta_cb.setChecked(True)

    @property
    def compression_options(self) -> CompressionOptions:
        if self._rb_light.isChecked():
            profile = CompressionProfile.LIGHT
        elif self._rb_max.isChecked():
            profile = CompressionProfile.MAXIMUM
        else:
            profile = CompressionProfile.BALANCED

        return CompressionOptions(
            profile=profile,
            strip_metadata=self._strip_meta_cb.isChecked(),
        )
