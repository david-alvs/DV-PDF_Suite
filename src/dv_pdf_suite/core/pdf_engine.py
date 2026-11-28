"""Motor PDF puro baseado em PyMuPDF (import pymupdf) e Pillow.

Sem nenhum import de PySide6: totalmente testável em isolamento e seguro para
execução em threads de background.
"""

from __future__ import annotations

import io
import logging
import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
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
from dv_pdf_suite.models.workspace import parse_split_ranges

_log = logging.getLogger("dv_pdf_suite.pdf_engine")
_INVALID_FILENAME_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')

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


class SplitMode(StrEnum):
    """Modos suportados para divisão do documento em múltiplos PDFs (RF-03.3)."""

    RANGES = "ranges"
    EVERY_N_PAGES = "every_n_pages"
    SINGLE_PAGES = "single_pages"
    MAX_SIZE_MB = "max_size_mb"


@dataclass(frozen=True, slots=True)
class SplitOptions:
    """Parâmetros de configuração para divisão de PDFs."""

    mode: SplitMode = SplitMode.EVERY_N_PAGES
    ranges_expression: str = ""
    pages_per_file: int = 1
    max_size_mb: float = 5.0
    file_prefix: str = "documento"
    garbage_level: int = 3
    deflate: bool = True


class ImageExportFormat(StrEnum):
    """Formatos de saída suportados na exportação de páginas para imagens (RF-06.2)."""

    PNG = "png"
    JPEG = "jpeg"


@dataclass(frozen=True, slots=True)
class ImageExportOptions:
    """Parâmetros de exportação de páginas para PNG ou JPEG."""

    image_format: ImageExportFormat = ImageExportFormat.PNG
    dpi: int = 150
    jpeg_quality: int = 90
    file_prefix: str = "pagina"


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
    def sanitize_filename_prefix(prefix: str, fallback: str = "documento") -> str:
        """Remove caracteres inválidos para nomes de arquivo no Windows/POSIX."""
        cleaned = _INVALID_FILENAME_CHARS_RE.sub("_", prefix.strip()).strip(" .")
        return cleaned or fallback

    @staticmethod
    def plan_split_groups(total_pages: int, options: SplitOptions) -> list[list[int]]:
        """Calcula os grupos de páginas (índices 0-based) para modos determinísticos de divisão."""
        if total_pages <= 0:
            raise ValueError("Não há páginas disponíveis para dividir.")

        if options.mode == SplitMode.RANGES:
            return parse_split_ranges(options.ranges_expression, total_pages)

        if options.mode == SplitMode.EVERY_N_PAGES:
            step = options.pages_per_file
            if step < 1:
                raise ValueError("A quantidade de páginas por arquivo deve ser pelo menos 1.")
            return [list(range(i, min(i + step, total_pages))) for i in range(0, total_pages, step)]

        if options.mode == SplitMode.SINGLE_PAGES:
            return [[i] for i in range(total_pages)]

        if options.mode == SplitMode.MAX_SIZE_MB:
            if options.max_size_mb < 0.1:
                raise ValueError("O tamanho máximo por parte deve ser de pelo menos 0,1 MB.")
            return [list(range(total_pages))]

        raise ValueError(f"Modo de divisão desconhecido: {options.mode}")

    @staticmethod
    def _append_workspace_page(
        out_doc: pymupdf.Document,
        page_item: PageItem,
        documents: dict[str, SourceDocument],
        opened_pdfs: dict[str, pymupdf.Document],
        display_page_num: int,
    ) -> SourceDocument | None:
        """Adiciona uma página virtual (PDF, imagem ou em branco) ao documento de saída."""
        if page_item.source_type == PageSourceType.BLANK:
            w_pt, h_pt = page_item.blank_width_pt, page_item.blank_height_pt
            if page_item.rotation in (90, 270):
                w_pt, h_pt = h_pt, w_pt
            out_doc.new_page(width=w_pt, height=h_pt)
            return None

        src_doc = documents.get(page_item.source_id or "")
        if src_doc is None:
            raise PdfError(f"Documento fonte indisponível para a página {display_page_num}.")

        if page_item.source_type == PageSourceType.PDF:
            if not src_doc.path.exists():
                raise PdfError(
                    f"O arquivo original '{src_doc.name}' não foi encontrado no disco "
                    "(pode ter sido movido ou excluído)."
                )
            src_pdf = opened_pdfs.get(src_doc.id)
            if src_pdf is None or src_pdf.is_closed:
                try:
                    src_pdf = pymupdf.open(src_doc.path)
                except Exception as exc:
                    raise CorruptedPdfError(f"Erro ao reabrir '{src_doc.name}': {exc}") from exc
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
            return src_doc

        if page_item.source_type == PageSourceType.IMAGE:
            if not src_doc.path.exists():
                raise PdfError(f"A imagem original '{src_doc.name}' não foi encontrada no disco.")
            PdfEngine._append_image_page(out_doc, src_doc.path, page_item.rotation)
            return src_doc

        raise PdfError(f"Tipo de página não suportado: {page_item.source_type}")

    @staticmethod
    def _save_pdf_atomic(
        out_doc: pymupdf.Document,
        dest_path: Path,
        opened_pdfs: dict[str, pymupdf.Document],
        documents: dict[str, SourceDocument],
        garbage_level: int = 3,
        deflate: bool = True,
    ) -> Path:
        """Grava um PDF de forma atômica (RN-002), liberando handle se coincidir com fonte."""
        resolved = dest_path.resolve()
        resolved.parent.mkdir(parents=True, exist_ok=True)

        # Se o arquivo destino coincidir com um PDF aberto em cache, libera o handle antes (RN-003)
        for doc_id, src_doc in documents.items():
            if src_doc.path.resolve() == resolved:
                handle = opened_pdfs.pop(doc_id, None)
                if handle is not None and not handle.is_closed:
                    handle.close()

        tmp_path: Path | None = None
        try:
            fd, raw_tmp = tempfile.mkstemp(
                prefix=".dv_pdf_tmp_",
                suffix=".pdf",
                dir=str(resolved.parent),
            )
            os.close(fd)
            tmp_path = Path(raw_tmp)

            out_doc.save(
                str(tmp_path),
                garbage=garbage_level,
                deflate=deflate,
            )
            out_doc.close()
            os.replace(tmp_path, resolved)
            tmp_path = None
            return resolved
        except Exception:
            if not out_doc.is_closed:
                out_doc.close()
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise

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

                src_doc = PdfEngine._append_workspace_page(
                    out_doc=out_doc,
                    page_item=page_item,
                    documents=documents,
                    opened_pdfs=opened_pdfs,
                    display_page_num=out_idx + 1,
                )
                if src_doc is None:
                    last_source_id = None
                elif opts.create_bookmarks and src_doc.id != last_source_id:
                    toc_entries.append([1, src_doc.path.stem, out_idx + 1])
                    last_source_id = src_doc.id

            if opts.create_bookmarks and len(toc_entries) > 1:
                out_doc.set_toc(toc_entries)

            if is_cancelled is not None and is_cancelled():
                raise InterruptedError("Exportação cancelada pelo usuário.")

            if progress_cb is not None:
                progress_cb(total, total, "Gravando arquivo PDF final...")

            # Fecha todos os arquivos fonte antes de gravar/substituir destino (RN-003)
            for src_pdf in opened_pdfs.values():
                if not src_pdf.is_closed:
                    src_pdf.close()
            opened_pdfs.clear()

            return PdfEngine._save_pdf_atomic(
                out_doc=out_doc,
                dest_path=dest_path,
                opened_pdfs=opened_pdfs,
                documents=documents,
                garbage_level=opts.garbage_level,
                deflate=opts.deflate,
            )
        except Exception:
            if not out_doc.is_closed:
                out_doc.close()
            raise
        finally:
            for src_pdf in opened_pdfs.values():
                if not src_pdf.is_closed:
                    src_pdf.close()

    @staticmethod
    def split_pdf(
        pages: list[PageItem],
        documents: dict[str, SourceDocument],
        output_dir: str | Path,
        options: SplitOptions,
        progress_cb: ProgressCallback | None = None,
        is_cancelled: CancelCheck | None = None,
    ) -> list[Path]:
        """Divide as páginas em múltiplos arquivos PDF com gravação atômica (RF-03.3, RN-002)."""
        if not pages:
            raise PdfError("Não há páginas para dividir.")

        dest_dir = Path(output_dir).resolve()
        dest_dir.mkdir(parents=True, exist_ok=True)
        prefix = PdfEngine.sanitize_filename_prefix(options.file_prefix, "documento")

        opened_pdfs: dict[str, pymupdf.Document] = {}
        created_paths: list[Path] = []

        try:
            if options.mode == SplitMode.MAX_SIZE_MB:
                if options.max_size_mb < 0.1:
                    raise PdfError("O tamanho máximo por parte deve ser de pelo menos 0,1 MB.")
                created_paths = PdfEngine._split_by_max_size(
                    pages=pages,
                    documents=documents,
                    opened_pdfs=opened_pdfs,
                    dest_dir=dest_dir,
                    prefix=prefix,
                    options=options,
                    progress_cb=progress_cb,
                    is_cancelled=is_cancelled,
                )
            else:
                try:
                    groups = PdfEngine.plan_split_groups(len(pages), options)
                except ValueError as exc:
                    raise PdfError(str(exc)) from exc

                total_parts = len(groups)
                pad = max(2, len(str(total_parts)))
                total_steps = sum(len(g) for g in groups)
                processed = 0

                for part_idx, page_indices in enumerate(groups, start=1):
                    if is_cancelled is not None and is_cancelled():
                        raise InterruptedError("Divisão cancelada pelo usuário.")

                    part_doc = pymupdf.open()
                    try:
                        for idx in page_indices:
                            if is_cancelled is not None and is_cancelled():
                                raise InterruptedError("Divisão cancelada pelo usuário.")
                            if progress_cb is not None:
                                progress_cb(
                                    processed,
                                    total_steps,
                                    f"Gerando parte {part_idx} de {total_parts} "
                                    f"(página {idx + 1})...",
                                )
                            PdfEngine._append_workspace_page(
                                out_doc=part_doc,
                                page_item=pages[idx],
                                documents=documents,
                                opened_pdfs=opened_pdfs,
                                display_page_num=idx + 1,
                            )
                            processed += 1

                        out_file = dest_dir / f"{prefix}_{part_idx:0{pad}d}.pdf"
                        saved = PdfEngine._save_pdf_atomic(
                            out_doc=part_doc,
                            dest_path=out_file,
                            opened_pdfs=opened_pdfs,
                            documents=documents,
                            garbage_level=options.garbage_level,
                            deflate=options.deflate,
                        )
                        created_paths.append(saved)
                    except Exception:
                        if not part_doc.is_closed:
                            part_doc.close()
                        raise

                if progress_cb is not None:
                    progress_cb(
                        total_steps,
                        total_steps,
                        f"{len(created_paths)} arquivo(s) PDF criado(s).",
                    )

            return created_paths
        except InterruptedError:
            for path in created_paths:
                path.unlink(missing_ok=True)
            raise
        finally:
            for src_pdf in opened_pdfs.values():
                if not src_pdf.is_closed:
                    src_pdf.close()

    @staticmethod
    def _split_by_max_size(
        pages: list[PageItem],
        documents: dict[str, SourceDocument],
        opened_pdfs: dict[str, pymupdf.Document],
        dest_dir: Path,
        prefix: str,
        options: SplitOptions,
        progress_cb: ProgressCallback | None,
        is_cancelled: CancelCheck | None,
    ) -> list[Path]:
        """Divide páginas sequencialmente respeitando limite aproximado em MB por parte."""
        max_bytes = int(options.max_size_mb * 1024 * 1024)
        total = len(pages)
        created: list[Path] = []
        part_num = 1
        current_doc = pymupdf.open()

        try:
            for idx, page_item in enumerate(pages):
                if is_cancelled is not None and is_cancelled():
                    raise InterruptedError("Divisão cancelada pelo usuário.")

                if progress_cb is not None:
                    progress_cb(
                        idx,
                        total,
                        f"Analisando página {idx + 1} de {total} (parte {part_num})...",
                    )

                PdfEngine._append_workspace_page(
                    out_doc=current_doc,
                    page_item=page_item,
                    documents=documents,
                    opened_pdfs=opened_pdfs,
                    display_page_num=idx + 1,
                )

                if current_doc.page_count > 1:
                    est_size = len(current_doc.tobytes(garbage=1, deflate=options.deflate))
                    if est_size > max_bytes:
                        exact_size = len(
                            current_doc.tobytes(
                                garbage=options.garbage_level,
                                deflate=options.deflate,
                            )
                        )
                        if exact_size > max_bytes:
                            # Remove a última página, grava a parte atual e inicia nova parte
                            current_doc.delete_page(current_doc.page_count - 1)
                            out_file = dest_dir / f"{prefix}_{part_num:02d}.pdf"
                            saved = PdfEngine._save_pdf_atomic(
                                out_doc=current_doc,
                                dest_path=out_file,
                                opened_pdfs=opened_pdfs,
                                documents=documents,
                                garbage_level=options.garbage_level,
                                deflate=options.deflate,
                            )
                            created.append(saved)
                            part_num += 1

                            current_doc = pymupdf.open()
                            PdfEngine._append_workspace_page(
                                out_doc=current_doc,
                                page_item=page_item,
                                documents=documents,
                                opened_pdfs=opened_pdfs,
                                display_page_num=idx + 1,
                            )

            if current_doc.page_count > 0:
                if is_cancelled is not None and is_cancelled():
                    raise InterruptedError("Divisão cancelada pelo usuário.")
                out_file = dest_dir / f"{prefix}_{part_num:02d}.pdf"
                saved = PdfEngine._save_pdf_atomic(
                    out_doc=current_doc,
                    dest_path=out_file,
                    opened_pdfs=opened_pdfs,
                    documents=documents,
                    garbage_level=options.garbage_level,
                    deflate=options.deflate,
                )
                created.append(saved)

            if progress_cb is not None:
                progress_cb(total, total, f"{len(created)} arquivo(s) PDF criado(s).")
            return created
        except InterruptedError:
            if not current_doc.is_closed:
                current_doc.close()
            for path in created:
                path.unlink(missing_ok=True)
            raise
        except Exception:
            if not current_doc.is_closed:
                current_doc.close()
            raise

    @staticmethod
    def export_as_images(
        pages: list[PageItem],
        documents: dict[str, SourceDocument],
        output_dir: str | Path,
        options: ImageExportOptions | None = None,
        progress_cb: ProgressCallback | None = None,
        is_cancelled: CancelCheck | None = None,
    ) -> list[Path]:
        """Exporta páginas do workspace como imagens PNG ou JPEG com gravação atômica (RF-06.2)."""
        if not pages:
            raise PdfError("Não há páginas para exportar como imagem.")

        opts = options or ImageExportOptions()
        if not (36 <= opts.dpi <= 600):
            raise PdfError("O DPI deve estar entre 36 e 600.")
        quality = max(10, min(100, opts.jpeg_quality))

        dest_dir = Path(output_dir).resolve()
        dest_dir.mkdir(parents=True, exist_ok=True)
        prefix = PdfEngine.sanitize_filename_prefix(opts.file_prefix, "pagina")
        ext = ".png" if opts.image_format == ImageExportFormat.PNG else ".jpg"
        total = len(pages)
        pad = max(3, len(str(total)))

        opened_pdfs: dict[str, pymupdf.Document] = {}
        created_paths: list[Path] = []
        tmp_path: Path | None = None

        try:
            for idx, page_item in enumerate(pages):
                if is_cancelled is not None and is_cancelled():
                    raise InterruptedError("Exportação de imagens cancelada pelo usuário.")

                if progress_cb is not None:
                    progress_cb(
                        idx,
                        total,
                        f"Renderizando página {idx + 1} de {total} ({opts.dpi} DPI)...",
                    )

                img = PdfEngine._render_page_pil(
                    page_item=page_item,
                    documents=documents,
                    opened_pdfs=opened_pdfs,
                    dpi=opts.dpi,
                    display_page_num=idx + 1,
                )

                dest_path = dest_dir / f"{prefix}_{idx + 1:0{pad}d}{ext}"
                fd, raw_tmp = tempfile.mkstemp(
                    prefix=".dv_img_tmp_",
                    suffix=ext,
                    dir=str(dest_dir),
                )
                os.close(fd)
                tmp_path = Path(raw_tmp)

                if opts.image_format == ImageExportFormat.PNG:
                    img.save(tmp_path, format="PNG", dpi=(opts.dpi, opts.dpi), optimize=True)
                else:
                    img.save(
                        tmp_path,
                        format="JPEG",
                        quality=quality,
                        optimize=True,
                        dpi=(opts.dpi, opts.dpi),
                    )
                os.replace(tmp_path, dest_path)
                tmp_path = None
                created_paths.append(dest_path)

            if progress_cb is not None:
                progress_cb(total, total, f"{len(created_paths)} imagem(ns) exportada(s).")
            return created_paths
        except InterruptedError:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            for path in created_paths:
                path.unlink(missing_ok=True)
            raise
        except Exception:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
        finally:
            for src_pdf in opened_pdfs.values():
                if not src_pdf.is_closed:
                    src_pdf.close()

    @staticmethod
    def _render_page_pil(
        page_item: PageItem,
        documents: dict[str, SourceDocument],
        opened_pdfs: dict[str, pymupdf.Document],
        dpi: int,
        display_page_num: int,
    ) -> Image.Image:
        """Renderiza uma página virtual para PIL.Image RGB na resolução DPI solicitada."""
        if page_item.source_type == PageSourceType.BLANK:
            w_pt, h_pt = page_item.blank_width_pt, page_item.blank_height_pt
            if page_item.rotation in (90, 270):
                w_pt, h_pt = h_pt, w_pt
            width = max(1, round(w_pt * dpi / 72.0))
            height = max(1, round(h_pt * dpi / 72.0))
            return Image.new("RGB", (width, height), (255, 255, 255))

        src_doc = documents.get(page_item.source_id or "")
        if src_doc is None:
            raise PdfError(f"Documento fonte indisponível para a página {display_page_num}.")

        if page_item.source_type == PageSourceType.IMAGE:
            if not src_doc.path.exists():
                raise PdfError(f"A imagem original '{src_doc.name}' não foi encontrada no disco.")
            with Image.open(src_doc.path) as raw:
                return PdfEngine._normalize_image(raw, page_item.rotation)

        if page_item.source_type == PageSourceType.PDF:
            if not src_doc.path.exists():
                raise PdfError(
                    f"O arquivo original '{src_doc.name}' não foi encontrado no disco "
                    "(pode ter sido movido ou excluído)."
                )
            src_pdf = opened_pdfs.get(src_doc.id)
            if src_pdf is None or src_pdf.is_closed:
                try:
                    src_pdf = pymupdf.open(src_doc.path)
                except Exception as exc:
                    raise CorruptedPdfError(f"Erro ao reabrir '{src_doc.name}': {exc}") from exc
                if (
                    src_pdf.needs_pass
                    and src_doc.password is not None
                    and not src_pdf.authenticate(src_doc.password)
                ):
                    src_pdf.close()
                    raise InvalidPasswordError(f"Falha ao autenticar '{src_doc.name}'.")
                opened_pdfs[src_doc.id] = src_pdf

            page = src_pdf.load_page(page_item.source_page_index)
            zoom = dpi / 72.0
            matrix = pymupdf.Matrix(zoom, zoom).prerotate(page_item.rotation)
            pix = page.get_pixmap(matrix=matrix, alpha=False, colorspace=pymupdf.csRGB)
            return Image.frombytes(
                "RGB",
                (pix.width, pix.height),
                pix.samples,
                "raw",
                "RGB",
                pix.stride,
                1,
            )

        raise PdfError(f"Tipo de página não suportado: {page_item.source_type}")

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
