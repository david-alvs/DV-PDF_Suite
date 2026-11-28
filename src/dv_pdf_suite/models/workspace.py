"""Workspace virtual não-destrutivo com pilha completa de Undo/Redo."""

from __future__ import annotations

from dataclasses import dataclass

from dv_pdf_suite.models.document import (
    SOURCE_COLOR_PALETTE,
    PageItem,
    PageSourceType,
    SourceDocument,
)


def parse_page_ranges(expression: str, total_pages: int) -> list[int]:
    """Converte uma expressão humana (ex.: '1-3, 5, 8-10') em índices 0-based únicos ordenados.

    Levanta ValueError para sintaxe inválida ou páginas fora do intervalo [1, total_pages].
    """
    text = expression.strip()
    if not text:
        raise ValueError("Informe ao menos uma página ou intervalo (ex.: 1-3, 5).")
    if total_pages <= 0:
        raise ValueError("Não há páginas carregadas no workspace.")

    selected: set[int] = set()
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if not parts:
        raise ValueError("Intervalo de páginas inválido.")

    for part in parts:
        if "-" in part:
            bounds = part.split("-")
            if (
                len(bounds) != 2
                or not bounds[0].strip().isdigit()
                or not bounds[1].strip().isdigit()
            ):
                raise ValueError(
                    f"Intervalo inválido: '{part}'. Use o formato início-fim (ex.: 2-5)."
                )
            start = int(bounds[0].strip())
            end = int(bounds[1].strip())
            if start > end:
                start, end = end, start
            if start < 1 or end > total_pages:
                raise ValueError(f"Intervalo '{part}' fora dos limites (1 a {total_pages}).")
            selected.update(range(start - 1, end))
        else:
            if not part.isdigit():
                raise ValueError(f"Número de página inválido: '{part}'.")
            page_num = int(part)
            if page_num < 1 or page_num > total_pages:
                raise ValueError(f"Página {page_num} fora dos limites (1 a {total_pages}).")
            selected.add(page_num - 1)

    return sorted(selected)


def parse_split_ranges(expression: str, total_pages: int) -> list[list[int]]:
    """Converte uma expressão de divisão (ex.: '1-3, 4-7, 8-10') em grupos de índices 0-based.

    Cada segmento separado por vírgula ou ponto e vírgula representa um arquivo PDF de saída,
    preservando a ordem informada pelo usuário.
    """
    text = expression.strip()
    if not text:
        raise ValueError("Informe ao menos um intervalo de divisão (ex.: 1-3, 4-7).")
    if total_pages <= 0:
        raise ValueError("Não há páginas carregadas no workspace.")

    normalized = text.replace(";", ",")
    parts = [part.strip() for part in normalized.split(",") if part.strip()]
    if not parts:
        raise ValueError("Expressão de intervalos inválida.")

    groups: list[list[int]] = []
    for part in parts:
        if "-" in part:
            bounds = part.split("-")
            if (
                len(bounds) != 2
                or not bounds[0].strip().isdigit()
                or not bounds[1].strip().isdigit()
            ):
                raise ValueError(
                    f"Intervalo inválido: '{part}'. Use o formato início-fim (ex.: 1-3, 4-7)."
                )
            start = int(bounds[0].strip())
            end = int(bounds[1].strip())
            if start > end:
                start, end = end, start
            if start < 1 or end > total_pages:
                raise ValueError(f"Intervalo '{part}' fora dos limites (1 a {total_pages}).")
            groups.append(list(range(start - 1, end)))
        else:
            if not part.isdigit():
                raise ValueError(f"Número de página inválido: '{part}'.")
            page_num = int(part)
            if page_num < 1 or page_num > total_pages:
                raise ValueError(f"Página {page_num} fora dos limites (1 a {total_pages}).")
            groups.append([page_num - 1])

    return groups


@dataclass(frozen=True, slots=True)
class _WorkspaceSnapshot:
    pages: tuple[PageItem, ...]
    description: str


class DocumentWorkspace:
    """Gerencia documentos fonte e a lista virtual de páginas com suporte a Undo/Redo."""

    MAX_HISTORY = 50

    def __init__(self) -> None:
        self._documents: dict[str, SourceDocument] = {}
        self._document_order: list[str] = []
        self._pages: list[PageItem] = []
        self._undo_stack: list[_WorkspaceSnapshot] = []
        self._redo_stack: list[_WorkspaceSnapshot] = []
        self._is_dirty: bool = False
        self._color_counter: int = 0

    @property
    def pages(self) -> list[PageItem]:
        """Retorna cópia rasa da lista ordenada de páginas atuais."""
        return list(self._pages)

    @property
    def page_count(self) -> int:
        return len(self._pages)

    @property
    def documents(self) -> list[SourceDocument]:
        """Documentos atualmente referenciados por ao menos uma página (na ordem de entrada)."""
        active_ids = {p.source_id for p in self._pages if p.source_id is not None}
        return [
            self._documents[doc_id]
            for doc_id in self._document_order
            if doc_id in active_ids and doc_id in self._documents
        ]

    @property
    def all_registered_documents(self) -> dict[str, SourceDocument]:
        """Mapa completo de documentos registrados (mantido vivo para suporte a Undo)."""
        return dict(self._documents)

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    @property
    def is_dirty(self) -> bool:
        return self._is_dirty and len(self._pages) > 0

    def next_color(self) -> str:
        """Seleciona a próxima cor de identificação visual para um documento fonte."""
        color = SOURCE_COLOR_PALETTE[self._color_counter % len(SOURCE_COLOR_PALETTE)]
        self._color_counter += 1
        return color

    def get_document(self, doc_id: str | None) -> SourceDocument | None:
        if doc_id is None:
            return None
        return self._documents.get(doc_id)

    def page_count_for_document(self, doc_id: str) -> int:
        return sum(1 for p in self._pages if p.source_id == doc_id)

    def mark_saved(self) -> None:
        self._is_dirty = False

    def _push_undo(self, description: str) -> None:
        self._undo_stack.append(_WorkspaceSnapshot(tuple(self._pages), description))
        if len(self._undo_stack) > self.MAX_HISTORY:
            self._undo_stack.pop(0)
        self._redo_stack.clear()
        self._is_dirty = True

    def add_document(
        self,
        document: SourceDocument,
        insert_at: int | None = None,
    ) -> list[PageItem]:
        """Registra um documento fonte e insere todas as suas páginas no workspace."""
        self._push_undo(f"Adicionar {document.name}")
        if document.id not in self._documents:
            self._documents[document.id] = document
            self._document_order.append(document.id)

        new_pages = [
            PageItem(
                source_id=document.id,
                source_type=document.source_type,
                source_page_index=idx,
                rotation=0,
                source_name=document.name,
                color_hex=document.color_hex,
            )
            for idx in range(document.page_count)
        ]

        if insert_at is None or insert_at >= len(self._pages):
            self._pages.extend(new_pages)
        else:
            pos = max(0, insert_at)
            self._pages[pos:pos] = new_pages
        return new_pages

    def insert_blank_page(self, insert_at: int | None = None) -> PageItem:
        """Insere uma página em branco A4 na posição especificada (ou no final)."""
        self._push_undo("Inserir página em branco")
        blank = PageItem(
            source_id=None,
            source_type=PageSourceType.BLANK,
            source_page_index=0,
            rotation=0,
            source_name="Em branco",
            color_hex="#94A3B8",
        )
        if insert_at is None or insert_at >= len(self._pages):
            self._pages.append(blank)
        else:
            self._pages.insert(max(0, insert_at), blank)
        return blank

    def remove_pages(self, indices: list[int]) -> int:
        """Remove páginas pelos índices (0-based). Retorna quantas foram removidas."""
        valid = sorted({i for i in indices if 0 <= i < len(self._pages)}, reverse=True)
        if not valid:
            return 0
        self._push_undo(f"Excluir {len(valid)} página(s)")
        for idx in valid:
            self._pages.pop(idx)
        return len(valid)

    def remove_document_pages(self, doc_id: str) -> int:
        """Remove todas as páginas pertencentes a um documento específico."""
        indices = [i for i, p in enumerate(self._pages) if p.source_id == doc_id]
        return self.remove_pages(indices)

    def rotate_pages(self, indices: list[int], delta_degrees: int) -> int:
        """Rotaciona as páginas informadas (ex.: +90, -90, 180)."""
        valid = sorted({i for i in indices if 0 <= i < len(self._pages)})
        if not valid:
            return 0
        self._push_undo(f"Girar {len(valid)} página(s)")
        for idx in valid:
            self._pages[idx] = self._pages[idx].rotated(delta_degrees)
        return len(valid)

    def duplicate_pages(self, indices: list[int]) -> list[int]:
        """Duplica cada página selecionada imediatamente após ela. Retorna os novos índices."""
        valid = sorted({i for i in indices if 0 <= i < len(self._pages)})
        if not valid:
            return []
        self._push_undo(f"Duplicar {len(valid)} página(s)")
        new_indices: list[int] = []
        for offset, idx in enumerate(valid):
            target = idx + offset
            copy_item = self._pages[target].duplicated()
            self._pages.insert(target + 1, copy_item)
            new_indices.append(target + 1)
        return new_indices

    def move_pages(self, indices: list[int], target_index: int) -> list[int]:
        """Move um ou mais índices para a posição target_index (preservando ordem relativa).

        Retorna os novos índices ocupados pelas páginas movidas.
        """
        valid = sorted({i for i in indices if 0 <= i < len(self._pages)})
        if not valid:
            return []

        clamped_target = max(0, min(target_index, len(self._pages)))
        # Ajusta destino considerando itens removidos antes dele
        removed_before = sum(1 for i in valid if i < clamped_target)
        final_pos = clamped_target - removed_before

        moving = [self._pages[i] for i in valid]
        remaining = [p for i, p in enumerate(self._pages) if i not in set(valid)]
        new_order = remaining[:final_pos] + moving + remaining[final_pos:]

        if new_order == self._pages:
            return valid

        self._push_undo(f"Reordenar {len(valid)} página(s)")
        self._pages = new_order
        return list(range(final_pos, final_pos + len(moving)))

    def apply_reordered_pages(self, new_pages: list[PageItem]) -> bool:
        """Aplica uma nova permutação validada de páginas como um único passo de Undo."""
        if len(new_pages) != len(self._pages):
            return False
        if {p.id for p in new_pages} != {p.id for p in self._pages}:
            return False
        if new_pages == self._pages:
            return False
        self._push_undo("Reordenar página(s)")
        self._pages = list(new_pages)
        return True

    def reverse_order(self) -> bool:
        """Inverte a ordem de todas as páginas no workspace."""
        if len(self._pages) < 2:
            return False
        self._push_undo("Inverter ordem das páginas")
        self._pages.reverse()
        return True

    def clear(self) -> bool:
        """Remove todas as páginas do workspace (reversível via Undo)."""
        if not self._pages:
            return False
        self._push_undo("Limpar área de trabalho")
        self._pages.clear()
        return True

    def undo(self) -> str | None:
        """Desfaz a última operação. Retorna a descrição da operação desfeita."""
        if not self._undo_stack:
            return None
        snapshot = self._undo_stack.pop()
        self._redo_stack.append(_WorkspaceSnapshot(tuple(self._pages), snapshot.description))
        self._pages = list(snapshot.pages)
        self._is_dirty = bool(self._pages)
        return snapshot.description

    def redo(self) -> str | None:
        """Refaz a última operação desfeita. Retorna sua descrição."""
        if not self._redo_stack:
            return None
        snapshot = self._redo_stack.pop()
        self._undo_stack.append(_WorkspaceSnapshot(tuple(self._pages), snapshot.description))
        self._pages = list(snapshot.pages)
        self._is_dirty = bool(self._pages)
        return snapshot.description
