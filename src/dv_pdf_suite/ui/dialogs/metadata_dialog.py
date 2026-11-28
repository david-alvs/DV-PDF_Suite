"""Diálogo frameless moderno para Inspeção, Edição e Limpeza de Metadados (RF-09.1, RF-09.2)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dv_pdf_suite.core.pdf_tools import PdfMetadataInfo, PdfMetadataUpdate, format_file_size
from dv_pdf_suite.ui.dialogs.modern_dialog import FramelessDialogBase
from dv_pdf_suite.ui.icons.svg_icons import render_svg_pixmap, svg_icon
from dv_pdf_suite.ui.themes.theme_manager import ThemePalette


class MetadataDialog(FramelessDialogBase):
    """Exibe informações técnicas do PDF, permite editar metadados ou limpá-los em 1 clique."""

    def __init__(
        self,
        info: PdfMetadataInfo,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title="Metadados e Propriedades do PDF", palette=palette, parent=parent)
        self._clear_all = False
        self.setFixedWidth(540)

        # --- Cartão Técnico (Somente Leitura) ---
        tech_card = QFrame()
        tech_card.setObjectName("OptionCard")
        t_layout = QVBoxLayout(tech_card)
        t_layout.setContentsMargins(14, 12, 14, 12)
        t_layout.setSpacing(8)

        t_heading = QLabel("INFORMAÇÕES TÉCNICAS")
        t_heading.setObjectName("SectionHeading")
        t_layout.addWidget(t_heading)

        source_lbl = QLabel(f"<b>Documento:</b> {info.source_name}")
        source_lbl.setTextFormat(Qt.TextFormat.RichText)
        source_lbl.setWordWrap(True)
        t_layout.addWidget(source_lbl)

        pills_row = QHBoxLayout()
        pills_row.setSpacing(6)
        p_word = "página" if info.page_count == 1 else "páginas"
        enc_label = "Criptografado" if info.is_encrypted else "Sem senha"
        for text in (
            info.pdf_version,
            f"{info.page_count} {p_word}",
            format_file_size(info.total_size_bytes),
            enc_label,
        ):
            pill = QLabel(text)
            pill.setObjectName("FormatPill")
            pills_row.addWidget(pill)
        pills_row.addStretch()
        t_layout.addLayout(pills_row)

        if info.producer:
            prod_lbl = QLabel(f"Produtor atual: {info.producer}")
            prod_lbl.setObjectName("MutedLabel")
            t_layout.addWidget(prod_lbl)

        self.body_layout.addWidget(tech_card)

        # --- Cartão Editável ---
        edit_card = QFrame()
        edit_card.setObjectName("OptionCard")
        e_layout = QVBoxLayout(edit_card)
        e_layout.setContentsMargins(14, 12, 14, 12)
        e_layout.setSpacing(8)

        e_heading = QLabel("PROPRIEDADES DO DOCUMENTO")
        e_heading.setObjectName("SectionHeading")
        e_layout.addWidget(e_heading)

        self._title_in = QLineEdit(info.title)
        self._title_in.setPlaceholderText("Ex.: Contrato de Prestação de Serviços")
        e_layout.addWidget(self._row("Título:", self._title_in))

        self._author_in = QLineEdit(info.author)
        self._author_in.setPlaceholderText("Ex.: David Alves")
        e_layout.addWidget(self._row("Autor:", self._author_in))

        self._subject_in = QLineEdit(info.subject)
        self._subject_in.setPlaceholderText("Ex.: Proposta comercial 2026")
        e_layout.addWidget(self._row("Assunto:", self._subject_in))

        self._keywords_in = QLineEdit(info.keywords)
        self._keywords_in.setPlaceholderText("Ex.: contrato, pdf, financeiro")
        e_layout.addWidget(self._row("Palavras-chave:", self._keywords_in))

        self._creator_in = QLineEdit(info.creator)
        self._creator_in.setPlaceholderText("Ex.: DV-PDF Suite")
        e_layout.addWidget(self._row("Criador:", self._creator_in))

        self.body_layout.addWidget(edit_card)

        # --- Banner de Privacidade (exibido quando "Limpar Metadados" é clicado) ---
        self._clean_banner = QFrame()
        self._clean_banner.setObjectName("PreviewBanner")
        cb_row = QHBoxLayout(self._clean_banner)
        cb_row.setContentsMargins(12, 9, 12, 9)
        cb_row.setSpacing(10)

        ic = QLabel()
        ic.setFixedSize(18, 18)
        ic.setPixmap(render_svg_pixmap("sparkles", palette.accent, size=16))
        cb_row.addWidget(ic, alignment=Qt.AlignmentFlag.AlignTop)

        msg = QLabel(
            "<b>Modo privacidade ativado:</b> todos os metadados e dados XMP ocultos "
            "serão removidos ao salvar o PDF."
        )
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setWordWrap(True)
        msg.setStyleSheet("font-size: 12px;")
        cb_row.addWidget(msg, stretch=1)
        self._clean_banner.hide()
        self.body_layout.addWidget(self._clean_banner)

        # --- Rodapé ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._clear_btn = QPushButton("Limpar Metadados")
        self._clear_btn.setObjectName("SecondaryButton")
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.setIcon(svg_icon("sparkles", palette.accent, size=14))
        self._clear_btn.setToolTip("Apaga todos os dados pessoais e metadados XMP (RF-09.2)")
        self._clear_btn.clicked.connect(self._on_clear_all)
        btn_row.addWidget(self._clear_btn)

        btn_row.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        ok_btn = QPushButton("Salvar PDF...")
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.setIcon(svg_icon("save", "#FFFFFF", size=15))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        self.body_layout.addLayout(btn_row)

        for field in (
            self._title_in,
            self._author_in,
            self._subject_in,
            self._keywords_in,
            self._creator_in,
        ):
            field.textEdited.connect(self._on_manual_edit)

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

    def _on_clear_all(self) -> None:
        self._clear_all = True
        for field in (
            self._title_in,
            self._author_in,
            self._subject_in,
            self._keywords_in,
            self._creator_in,
        ):
            field.clear()
        self._clean_banner.show()
        self.adjustSize()

    def _on_manual_edit(self) -> None:
        if self._clear_all:
            self._clear_all = False
            self._clean_banner.hide()
            self.adjustSize()

    @property
    def metadata_update(self) -> PdfMetadataUpdate:
        return PdfMetadataUpdate(
            title=self._title_in.text().strip(),
            author=self._author_in.text().strip(),
            subject=self._subject_in.text().strip(),
            keywords=self._keywords_in.text().strip(),
            creator=self._creator_in.text().strip(),
            clear_all=self._clear_all,
        )
