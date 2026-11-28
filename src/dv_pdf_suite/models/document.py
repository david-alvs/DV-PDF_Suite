"""Estruturas de dados imutáveis para documentos fonte e páginas virtuais."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from uuid import uuid4

SOURCE_COLOR_PALETTE: tuple[str, ...] = (
    "#E11D48",  # Vermelho PDF
    "#0D9488",  # Esmeralda
    "#2563EB",  # Azul
    "#D97706",  # Âmbar
    "#7C3AED",  # Violeta
    "#059669",  # Verde
    "#DB2777",  # Rosa
    "#0284C7",  # Ciano
)


class PageSourceType(StrEnum):
    """Tipo de origem de uma página virtual no workspace."""

    PDF = "pdf"
    IMAGE = "image"
    BLANK = "blank"


@dataclass(frozen=True, slots=True)
class SourceDocument:
    """Representa um arquivo (PDF ou imagem) carregado em modo somente leitura."""

    id: str
    path: Path
    source_type: PageSourceType
    page_count: int
    file_size_bytes: int
    color_hex: str
    password: str | None = None

    @property
    def name(self) -> str:
        """Nome do arquivo sem diretório."""
        return self.path.name

    @property
    def formatted_size(self) -> str:
        """Tamanho formatado em KB ou MB para exibição na UI."""
        if self.file_size_bytes < 1024:
            return f"{self.file_size_bytes} B"
        kb = self.file_size_bytes / 1024
        if kb < 1024:
            return f"{kb:.0f} KB"
        mb = kb / 1024
        return f"{mb:.1f} MB"


@dataclass(frozen=True, slots=True)
class PageItem:
    """Página virtual exibida na grade de miniaturas (edição não-destrutiva)."""

    id: str = field(default_factory=lambda: uuid4().hex[:12])
    source_id: str | None = None
    source_type: PageSourceType = PageSourceType.PDF
    source_page_index: int = 0
    rotation: int = 0
    source_name: str = ""
    color_hex: str = "#E11D48"
    blank_width_pt: float = 595.0  # A4 padrão em pontos (72 DPI)
    blank_height_pt: float = 842.0

    def rotated(self, delta_degrees: int) -> PageItem:
        """Retorna uma cópia da página com rotação normalizada (0, 90, 180, 270)."""
        normalized = (self.rotation + delta_degrees) % 360
        return replace(self, rotation=normalized)

    def duplicated(self) -> PageItem:
        """Retorna uma nova página independente copiando a configuração atual."""
        return replace(self, id=uuid4().hex[:12])

    @property
    def display_origin(self) -> str:
        """Rótulo curto exibido no rodapé do cartão de miniatura."""
        if self.source_type == PageSourceType.BLANK:
            return "Página em branco"
        if self.source_type == PageSourceType.IMAGE:
            return self.source_name
        return f"{self.source_name} · p.{self.source_page_index + 1}"

    @property
    def cache_key_base(self) -> tuple[str | None, str, int, int]:
        """Chave canônica (sem resolução) para cache de miniaturas."""
        return (self.source_id, self.source_type.value, self.source_page_index, self.rotation)
