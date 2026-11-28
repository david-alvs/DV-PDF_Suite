"""Motor PDF puro baseado em PyMuPDF (import pymupdf) e Pillow.

Sem nenhum import de PySide6: totalmente testável em isolamento e seguro para
execução em threads de background.
"""

from __future__ import annotations

import io
import logging
import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import pymupdf
from PIL import Image, ImageOps

from dv_pdf_suite.core.cache import RenderedImage
from dv_pdf_suite.core.exceptions import (
    CorruptedPdfError,
    InvalidPasswordError,
    PasswordRequiredError,
    PdfError,
    UnsupportedFileError,
)
from dv_pdf_suite.models.document import PageItem, PageSourceType, SourceDocument

_log = logging.getLogger("dv_pdf_suite.pdf_engine")

SUPPORTED_PDF_EXTENSIONS: frozenset[str] = frozenset({".pdf"})
SUPPORTED_IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
)


@dataclass(frozen=True, slots=True)
class ExportOptions:
    """Opções de exportação/mesclagem de um conjunto de páginas."""

    create_bookmarks: bool = True
    garbage_level: int = 3
    deflate: bool = True


ProgressCallback = Callable[[int, int, str], None]
CancelCheck = Callable[[], bool]


class PdfEngine:
    """Serviço de leitura, renderização de páginas e gravação atômica de PDFs."""

    @staticmethod
    def is_supported_file(path: Path) -> bool:
        ext = path.suffix.lower()
        return ext in SUPPORTED_PDF_EXTENSIONS or ext in SUPPORTED_IMAGE_EXTENSIONS

    @staticmethod
    def inspect_file(
        file_path: str | Path,
        color_hex: str,
        password: str | None = None,
    ) -> SourceDocument:
        """Valida e inspeciona um PDF ou imagem, retornando seus metadados essenciais."""
        path = Path(file_path).resolve()
        if not path.exists() or not path.is_file():
            raise UnsupportedFileError(f"Arquivo não encontrado: {path.name}")

        ext = path.suffix.lower()
        file_size = path.stat().st_size

        if ext in SUPPORTED_PDF_EXTENSIONS:
            try:
                doc = pymupdf.open(path)
            except Exception as exc:
                raise CorruptedPdfError(
                    f"Não foi possível abrir o PDF '{path.name}': {exc}"
                ) from exc

            try:
                if doc.needs_pass:
                    if password is None:
                        raise PasswordRequiredError(
                            f"O arquivo '{path.name}' é protegido por senha."
                        )
                    if not doc.authenticate(password):
                        raise InvalidPasswordError(f"Senha incorreta para '{path.name}'.")

                page_count = doc.page_count
                if page_count <= 0:
                    raise CorruptedPdfError(f"O PDF '{path.name}' não possui páginas válidas.")
            finally:
                doc.close()

            return SourceDocument(
                id=uuid4().hex[:12],
                path=path,
                source_type=PageSourceType.PDF,
                page_count=page_count,
                file_size_bytes=file_size,
                color_hex=color_hex,
                password=password,
            )

        if ext in SUPPORTED_IMAGE_EXTENSIONS:
            try:
                with Image.open(path) as img:
                    img.verify()
            except Exception as exc:
                raise CorruptedPdfError(
                    f"Não foi possível ler a imagem '{path.name}': {exc}"
                ) from exc

            return SourceDocument(
                id=uuid4().hex[:12],
                path=path,
                source_type=PageSourceType.IMAGE,
                page_count=1,
                file_size_bytes=file_size,
                color_hex=color_hex,
            )

        raise UnsupportedFileError(
            f"Formato não suportado: '{path.name}' ({ext or 'sem extensão'})."
        )

    @staticmethod
    def render_page(
        page_item: PageItem,
        source_doc: SourceDocument | None,
        max_side_px: int = 320,
    ) -> RenderedImage:
        """Renderiza uma página (PDF, imagem ou página em branco) em RGB com rotação aplicada."""
        max_side_px = max(64, max_side_px)

        if page_item.source_type == PageSourceType.BLANK:
            return PdfEngine._render_blank(page_item, max_side_px)

        if source_doc is None:
            raise PdfError("Documento fonte não encontrado para renderização.")

        if page_item.source_type == PageSourceType.IMAGE:
            return PdfEngine._render_image(source_doc.path, page_item.rotation, max_side_px)

        return PdfEngine._render_pdf_page(
            source_doc=source_doc,
            page_index=page_item.source_page_index,
            extra_rotation=page_item.rotation,
            max_side_px=max_side_px,
        )

    @staticmethod
    def _render_blank(page_item: PageItem, max_side_px: int) -> RenderedImage:
        w_pt, h_pt = page_item.blank_width_pt, page_item.blank_height_pt
        if page_item.rotation in (90, 270):
            w_pt, h_pt = h_pt, w_pt
        scale = max_side_px / max(w_pt, h_pt)
        width = max(1, round(w_pt * scale))
        height = max(1, round(h_pt * scale))
        data = bytes([255]) * (width * height * 3)
        return RenderedImage(width=width, height=height, bytes_per_line=width * 3, data=data)

    @staticmethod
    def _normalize_image(raw: Image.Image, extra_rotation: int) -> Image.Image:
        """Normaliza qualquer modo de imagem (RGBA, CMYK, P, L, 1, 16-bit, EXIF) para RGB seguro."""
        img = ImageOps.exif_transpose(raw)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            rgba = img.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[3])
            img = bg
        elif img.mode.startswith("I;16"):
            img = img.point(lambda v: v * (1 / 256)).convert("RGB")
        else:
            img = img.convert("RGB")

        if extra_rotation:
            # PIL gira no sentido anti-horário; negativo aplica sentido horário igual ao PDF
            img = img.rotate(-extra_rotation, expand=True)
        return img

    @staticmethod
    def _render_image(path: Path, extra_rotation: int, max_side_px: int) -> RenderedImage:
        with Image.open(path) as raw:
            img = PdfEngine._normalize_image(raw, extra_rotation)
            img.thumbnail((max_side_px, max_side_px), Image.Resampling.LANCZOS)
            width, height = img.size
            return RenderedImage(
                width=width,
                height=height,
                bytes_per_line=width * 3,
                data=img.tobytes("raw", "RGB"),
            )

    @staticmethod
    def _render_pdf_page(
        source_doc: SourceDocument,
        page_index: int,
        extra_rotation: int,
        max_side_px: int,
    ) -> RenderedImage:
        doc = pymupdf.open(source_doc.path)
        try:
            if doc.needs_pass and source_doc.password is not None:
                doc.authenticate(source_doc.password)
            page = doc.load_page(page_index)
            rect = page.rect
            longest = max(rect.width, rect.height, 1.0)
            zoom = max_side_px / longest
            matrix = pymupdf.Matrix(zoom, zoom).prerotate(extra_rotation)
            pix = page.get_pixmap(matrix=matrix, alpha=False, colorspace=pymupdf.csRGB)
            return RenderedImage(
                width=pix.width,
                height=pix.height,
                bytes_per_line=pix.stride,
                data=bytes(pix.samples),
            )
        finally:
            doc.close()

    @staticmethod
    def ensure_pdf_extension(output_path: str | Path) -> Path:
        """Garante extensão .pdf (RN-004)."""
        path = Path(output_path)
        if path.suffix.lower() != ".pdf":
            path = path.with_suffix(f"{path.suffix}.pdf" if path.suffix else ".pdf")
        return path

    @staticmethod
    def export_pages(
        pages: list[PageItem],
        documents: dict[str, SourceDocument],
        output_path: str | Path,
        options: ExportOptions | None = None,
        progress_cb: ProgressCallback | None = None,
        is_cancelled: CancelCheck | None = None,
    ) -> Path:
        """Exporta as páginas para um único PDF com gravação atômica (RN-002, RN-013).

        Preserva qualidade vetorial original de páginas PDF, converte imagens sem perda
        de orientação e insere páginas em branco quando solicitado.
        """
        if not pages:
            raise PdfError("Não há páginas para exportar.")

        opts = options or ExportOptions()
        dest_path = PdfEngine.ensure_pdf_extension(output_path).resolve()
        dest_path.parent.mkdir(parents=True, exist_ok=True)

        total = len(pages)
        opened_pdfs: dict[str, pymupdf.Document] = {}
        out_doc = pymupdf.open()
        toc_entries: list[list[object]] = []
        last_source_id: str | None = None
        tmp_path: Path | None = None

        try:
            for out_idx, page_item in enumerate(pages):
                if is_cancelled is not None and is_cancelled():
                    raise InterruptedError("Exportação cancelada pelo usuário.")

                if progress_cb is not None:
                    progress_cb(
                        out_idx,
                        total,
                        f"Processando página {out_idx + 1} de {total}...",
                    )

                if page_item.source_type == PageSourceType.BLANK:
                    w_pt, h_pt = page_item.blank_width_pt, page_item.blank_height_pt
                    if page_item.rotation in (90, 270):
                        w_pt, h_pt = h_pt, w_pt
                    out_doc.new_page(width=w_pt, height=h_pt)
                    last_source_id = None
                    continue

                src_doc = documents.get(page_item.source_id or "")
                if src_doc is None:
                    raise PdfError(f"Documento fonte indisponível para a página {out_idx + 1}.")

                if opts.create_bookmarks and src_doc.id != last_source_id:
                    toc_entries.append([1, src_doc.path.stem, out_idx + 1])
                    last_source_id = src_doc.id

                if page_item.source_type == PageSourceType.PDF:
                    if not src_doc.path.exists():
                        raise PdfError(
                            f"O arquivo original '{src_doc.name}' não foi encontrado no disco "
                            "(pode ter sido movido ou excluído)."
                        )
                    src_pdf = opened_pdfs.get(src_doc.id)
                    if src_pdf is None:
                        try:
                            src_pdf = pymupdf.open(src_doc.path)
                        except Exception as exc:
                            raise CorruptedPdfError(
                                f"Erro ao reabrir '{src_doc.name}': {exc}"
                            ) from exc
                        if (
                            src_pdf.needs_pass
                            and src_doc.password is not None
                            and not src_pdf.authenticate(src_doc.password)
                        ):
                            src_pdf.close()
                            raise InvalidPasswordError(f"Falha ao autenticar '{src_doc.name}'.")
                        opened_pdfs[src_doc.id] = src_pdf

                    PdfEngine._insert_pdf_page_resilient(
                        out_doc=out_doc,
                        src_pdf=src_pdf,
                        page_index=page_item.source_page_index,
                        source_name=src_doc.name,
                    )
                    if page_item.rotation:
                        inserted_page = out_doc[-1]
                        new_rot = (inserted_page.rotation + page_item.rotation) % 360
                        inserted_page.set_rotation(new_rot)
                elif page_item.source_type == PageSourceType.IMAGE:
                    if not src_doc.path.exists():
                        raise PdfError(
                            f"A imagem original '{src_doc.name}' não foi encontrada no disco."
                        )
                    PdfEngine._append_image_page(out_doc, src_doc.path, page_item.rotation)

            if opts.create_bookmarks and len(toc_entries) > 1:
                out_doc.set_toc(toc_entries)

            if is_cancelled is not None and is_cancelled():
                raise InterruptedError("Exportação cancelada pelo usuário.")

            if progress_cb is not None:
                progress_cb(total, total, "Gravando arquivo PDF final...")

            # Fecha todos os arquivos fonte antes de gravar/substituir destino (RN-003)
            for src_pdf in opened_pdfs.values():
                src_pdf.close()
            opened_pdfs.clear()

            # Gravação atômica via arquivo temporário no diretório de destino (RN-002)
            fd, raw_tmp = tempfile.mkstemp(
                prefix=".dv_pdf_tmp_",
                suffix=".pdf",
                dir=str(dest_path.parent),
            )
            os.close(fd)
            tmp_path = Path(raw_tmp)

            out_doc.save(
                str(tmp_path),
                garbage=opts.garbage_level,
                deflate=opts.deflate,
            )
            out_doc.close()
            os.replace(tmp_path, dest_path)
            tmp_path = None
            return dest_path
        except Exception:
            if not out_doc.is_closed:
                out_doc.close()
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
        finally:
            for src_pdf in opened_pdfs.values():
                if not src_pdf.is_closed:
                    src_pdf.close()

    @staticmethod
    def _insert_pdf_page_resilient(
        out_doc: pymupdf.Document,
        src_pdf: pymupdf.Document,
        page_index: int,
        source_name: str,
    ) -> None:
        """Insere página PDF preservando tudo, com fallbacks seguros para PDFs problemáticos."""
        # Tentativa 1: inserção completa (vetorial + links + anotações + formulários)
        try:
            out_doc.insert_pdf(src_pdf, from_page=page_index, to_page=page_index)
            return
        except Exception as first_exc:
            _log.warning(
                "Inserção completa falhou na página %d de '%s' (%s); tentando modo seguro.",
                page_index + 1,
                source_name,
                first_exc,
            )

        # Tentativa 2: ignora links/anotações/widgets malformados mantendo texto e vetores
        try:
            out_doc.insert_pdf(
                src_pdf,
                from_page=page_index,
                to_page=page_index,
                links=False,
                annots=False,
                widgets=False,
            )
            return
        except Exception as second_exc:
            _log.warning(
                "Fallback sem anotações falhou na página %d de '%s' (%s); "
                "tentando reconstrução limpa em memória.",
                page_index + 1,
                source_name,
                second_exc,
            )

        # Tentativa 3: reconstrói a página via show_pdf_page (isola streams corrompidos)
        try:
            src_page = src_pdf.load_page(page_index)
            rect = src_page.rect
            new_page = out_doc.new_page(width=rect.width, height=rect.height)
            new_page.show_pdf_page(new_page.rect, src_pdf, page_index)
        except Exception as final_exc:
            raise CorruptedPdfError(
                f"Falha ao processar a página {page_index + 1} de '{source_name}': {final_exc}"
            ) from final_exc

    @staticmethod
    def _append_image_page(
        out_doc: pymupdf.Document, image_path: Path, extra_rotation: int
    ) -> None:
        """Insere uma imagem como página PDF respeitando orientação EXIF e rotação do usuário."""
        with Image.open(image_path) as raw:
            dpi_x, dpi_y = raw.info.get("dpi", (150, 150))
            img = PdfEngine._normalize_image(raw, extra_rotation)

            dpi_x = dpi_x if dpi_x and dpi_x >= 36 else 150
            dpi_y = dpi_y if dpi_y and dpi_y >= 36 else 150
            width_pt = img.width * 72.0 / float(dpi_x)
            height_pt = img.height * 72.0 / float(dpi_y)

            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=92, optimize=True)
            img_bytes = buf.getvalue()

        page = out_doc.new_page(width=width_pt, height=height_pt)
        page.insert_image(page.rect, stream=img_bytes)
