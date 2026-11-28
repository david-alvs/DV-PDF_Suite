"""Ferramentas avançadas de PDF da Fase 4 (100% puras, sem imports de PySide6).

Inclui:
- Compressão e otimização com 3 perfis + comparativo antes/depois (RF-05.1, RF-05.2);
- Proteção com criptografia AES-256 + permissões e Desbloqueio (RF-07.1, RF-07.2);
- Marca d'água de texto ou imagem/logo com prévia real (RF-08.1);
- Numeração de páginas configurável com prévia real (RF-08.2);
- Inspeção, edição e limpeza de metadados (RF-09.1, RF-09.2).
"""

from __future__ import annotations

import io
import logging
import os
import tempfile
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from uuid import uuid4

import pymupdf
from PIL import Image

from dv_pdf_suite.core.cache import RenderedImage
from dv_pdf_suite.core.exceptions import PdfError
from dv_pdf_suite.core.pdf_engine import CancelCheck, PdfEngine, ProgressCallback
from dv_pdf_suite.models.document import PageItem, PageSourceType, SourceDocument

_log = logging.getLogger("dv_pdf_suite.pdf_tools")


def format_file_size(num_bytes: int) -> str:
    """Formata bytes em string legível (B, KB, MB, GB)."""
    size = max(0, int(num_bytes))
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.2f} MB"
    return f"{size / (1024 * 1024 * 1024):.2f} GB"


def _hex_to_rgb01(color_hex: str) -> tuple[float, float, float]:
    """Converte cor '#RRGGBB' em tupla RGB normalizada [0.0, 1.0]."""
    cleaned = color_hex.strip().lstrip("#")
    if len(cleaned) != 6:
        return (0.88, 0.11, 0.28)
    try:
        r = int(cleaned[0:2], 16) / 255.0
        g = int(cleaned[2:4], 16) / 255.0
        b = int(cleaned[4:6], 16) / 255.0
        return (r, g, b)
    except ValueError:
        return (0.88, 0.11, 0.28)


def _build_workspace_doc(
    pages: list[PageItem],
    documents: dict[str, SourceDocument],
    opened_pdfs: dict[str, pymupdf.Document],
    progress_cb: ProgressCallback | None = None,
    is_cancelled: CancelCheck | None = None,
    progress_prefix: str = "Preparando página",
    total_steps_override: int | None = None,
) -> pymupdf.Document:
    """Monta um pymupdf.Document em memória a partir das páginas do workspace."""
    if not pages:
        raise PdfError("Não há páginas carregadas no workspace.")

    out_doc = pymupdf.open()
    total = total_steps_override or len(pages)
    try:
        for idx, page_item in enumerate(pages):
            if is_cancelled is not None and is_cancelled():
                raise InterruptedError("Operação cancelada pelo usuário.")
            if progress_cb is not None:
                progress_cb(idx, total, f"{progress_prefix} {idx + 1} de {len(pages)}...")
            PdfEngine._append_workspace_page(
                out_doc=out_doc,
                page_item=page_item,
                documents=documents,
                opened_pdfs=opened_pdfs,
                display_page_num=idx + 1,
            )
        return out_doc
    except Exception:
        if not out_doc.is_closed:
            out_doc.close()
        raise


def _save_doc_atomic_advanced(
    out_doc: pymupdf.Document,
    output_path: str | Path,
    opened_pdfs: dict[str, pymupdf.Document],
    documents: dict[str, SourceDocument],
    *,
    garbage: int = 3,
    deflate: bool = True,
    deflate_images: bool = False,
    deflate_fonts: bool = False,
    clean: bool = False,
    use_objstms: bool = False,
    encryption: int = pymupdf.PDF_ENCRYPT_NONE,
    permissions: int = 4095,
    user_pw: str | None = None,
    owner_pw: str | None = None,
) -> Path:
    """Grava PDF de forma atômica (RN-002), liberando handles antes de substituir (RN-003)."""
    resolved = PdfEngine.ensure_pdf_extension(output_path).resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)

    for src_pdf in opened_pdfs.values():
        if not src_pdf.is_closed:
            src_pdf.close()
    opened_pdfs.clear()

    # Garante referência aos documentos caso precisemos no futuro (RN-003 atendido acima)
    _ = documents

    tmp_path: Path | None = None
    try:
        fd, raw_tmp = tempfile.mkstemp(
            prefix=".dv_pdf_tmp_",
            suffix=".pdf",
            dir=str(resolved.parent),
        )
        os.close(fd)
        tmp_path = Path(raw_tmp)

        save_kwargs: dict[str, object] = {
            "garbage": garbage,
            "deflate": deflate,
            "deflate_images": deflate_images,
            "deflate_fonts": deflate_fonts,
            "clean": clean,
            "use_objstms": use_objstms,
            "encryption": encryption,
        }
        if encryption != pymupdf.PDF_ENCRYPT_NONE:
            save_kwargs["permissions"] = permissions
            if user_pw is not None:
                save_kwargs["user_pw"] = user_pw
            if owner_pw is not None:
                save_kwargs["owner_pw"] = owner_pw

        out_doc.save(str(tmp_path), **save_kwargs)  # type: ignore[arg-type]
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


# ===========================================================================
# 1. COMPRESSÃO E OTIMIZAÇÃO (RF-05.1, RF-05.2)
# ===========================================================================
class CompressionProfile(StrEnum):
    """Perfis de compressão disponíveis."""

    LIGHT = "light"  # Sem perda de imagens: limpeza estrutural + deflate
    BALANCED = "balanced"  # Recomendado: imagens até 150 DPI, JPEG 75% + limpeza
    MAXIMUM = "maximum"  # Web/E-mail: imagens até 105 DPI, JPEG 55% + limpeza máxima


@dataclass(frozen=True, slots=True)
class CompressionOptions:
    """Opções de compressão de PDF."""

    profile: CompressionProfile = CompressionProfile.BALANCED
    strip_metadata: bool = False


@dataclass(frozen=True, slots=True)
class CompressionResult:
    """Resultado da compressão com métricas antes/depois (RF-05.2)."""

    output_path: Path
    original_bytes: int
    compressed_bytes: int
    images_recompressed: int

    @property
    def saved_bytes(self) -> int:
        return max(0, self.original_bytes - self.compressed_bytes)

    @property
    def saved_percent(self) -> float:
        if self.original_bytes <= 0:
            return 0.0
        return max(0.0, (self.saved_bytes / self.original_bytes) * 100.0)


def _estimate_baseline_bytes(
    pages: list[PageItem],
    documents: dict[str, SourceDocument],
    out_doc: pymupdf.Document,
) -> int:
    """Calcula o tamanho de referência honesto antes da compressão."""
    unique_ids = {p.source_id for p in pages if p.source_id is not None}
    has_blanks = any(p.source_type == PageSourceType.BLANK for p in pages)
    if len(unique_ids) == 1 and not has_blanks:
        only_id = next(iter(unique_ids))
        src_doc = documents.get(only_id)
        if (
            src_doc is not None
            and src_doc.source_type == PageSourceType.PDF
            and len(pages) == src_doc.page_count
        ):
            return src_doc.file_size_bytes

    return len(out_doc.tobytes(garbage=0, deflate=False))


def _recompress_embedded_images(
    doc: pymupdf.Document,
    max_dpi: int,
    jpeg_quality: int,
    is_cancelled: CancelCheck | None,
) -> int:
    """Reamostra imagens embutidas sem afetar transparência (smask) nem aumentar tamanho."""
    processed_xrefs: set[int] = set()
    replaced_count = 0

    for page in doc:
        if is_cancelled is not None and is_cancelled():
            raise InterruptedError("Compressão cancelada pelo usuário.")

        for info in page.get_images(full=True):
            xref = int(info[0])
            smask = int(info[1])
            if xref in processed_xrefs or smask > 0:
                continue
            processed_xrefs.add(xref)

            try:
                extracted = doc.extract_image(xref)
            except Exception:
                continue
            if not extracted:
                continue

            raw_bytes: bytes = extracted.get("image", b"")
            orig_w = int(extracted.get("width", 0))
            orig_h = int(extracted.get("height", 0))
            if not raw_bytes or (orig_w < 96 and orig_h < 96):
                continue

            # Calcula a dimensão máxima útil na página para o DPI alvo
            rects = page.get_image_rects(xref)
            if rects:
                max_w_in = max(r.width for r in rects) / 72.0
                max_h_in = max(r.height for r in rects) / 72.0
                target_w = max(96, round(max_w_in * max_dpi))
                target_h = max(96, round(max_h_in * max_dpi))
            else:
                cap = 1600 if max_dpi >= 140 else 1150
                target_w = cap
                target_h = cap

            try:
                with Image.open(io.BytesIO(raw_bytes)) as pil_img:
                    if pil_img.mode in ("RGBA", "LA") or (
                        pil_img.mode == "P" and "transparency" in pil_img.info
                    ):
                        # Preserva imagens com canal alfa para evitar fundo preto
                        continue
                    rgb = pil_img.convert("RGB")
                    if rgb.width > target_w or rgb.height > target_h:
                        rgb.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)

                    buf = io.BytesIO()
                    rgb.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
                    candidate = buf.getvalue()
            except Exception:
                continue

            if len(candidate) < len(raw_bytes) * 0.96:
                try:
                    page.replace_image(xref, stream=candidate)
                    replaced_count += 1
                except Exception as exc:
                    _log.debug("Ignorando replace_image xref=%d: %s", xref, exc)

    return replaced_count


def compress_workspace(
    pages: list[PageItem],
    documents: dict[str, SourceDocument],
    output_path: str | Path,
    options: CompressionOptions | None = None,
    progress_cb: ProgressCallback | None = None,
    is_cancelled: CancelCheck | None = None,
) -> CompressionResult:
    """Comprime o workspace aplicando o perfil selecionado e retorna estatísticas de economia."""
    opts = options or CompressionOptions()
    opened_pdfs: dict[str, pymupdf.Document] = {}
    total_steps = len(pages) + 2

    out_doc = _build_workspace_doc(
        pages=pages,
        documents=documents,
        opened_pdfs=opened_pdfs,
        progress_cb=progress_cb,
        is_cancelled=is_cancelled,
        progress_prefix="Montando página",
        total_steps_override=total_steps,
    )

    try:
        original_bytes = _estimate_baseline_bytes(pages, documents, out_doc)
        images_recompressed = 0

        if opts.profile in (CompressionProfile.BALANCED, CompressionProfile.MAXIMUM):
            if progress_cb is not None:
                progress_cb(
                    len(pages),
                    total_steps,
                    "Otimizando e reamostrando imagens embutidas...",
                )
            max_dpi = 150 if opts.profile == CompressionProfile.BALANCED else 105
            quality = 75 if opts.profile == CompressionProfile.BALANCED else 55
            images_recompressed = _recompress_embedded_images(
                doc=out_doc,
                max_dpi=max_dpi,
                jpeg_quality=quality,
                is_cancelled=is_cancelled,
            )

        if opts.strip_metadata:
            out_doc.set_metadata({})
            out_doc.del_xml_metadata()

        if is_cancelled is not None and is_cancelled():
            raise InterruptedError("Compressão cancelada pelo usuário.")

        if progress_cb is not None:
            progress_cb(len(pages) + 1, total_steps, "Aplicando compactação estrutural...")

        saved_path = _save_doc_atomic_advanced(
            out_doc=out_doc,
            output_path=output_path,
            opened_pdfs=opened_pdfs,
            documents=documents,
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            clean=True,
            use_objstms=True,
        )
        compressed_bytes = saved_path.stat().st_size

        if progress_cb is not None:
            progress_cb(total_steps, total_steps, "Compressão concluída!")

        return CompressionResult(
            output_path=saved_path,
            original_bytes=original_bytes,
            compressed_bytes=compressed_bytes,
            images_recompressed=images_recompressed,
        )
    except Exception:
        if not out_doc.is_closed:
            out_doc.close()
        raise
    finally:
        for src_pdf in opened_pdfs.values():
            if not src_pdf.is_closed:
                src_pdf.close()


# ===========================================================================
# 2. SEGURANÇA E PROTEÇÃO AES-256 / DESBLOQUEIO (RF-07.1, RF-07.2)
# ===========================================================================
@dataclass(frozen=True, slots=True)
class SecurityOptions:
    """Configuração de criptografia AES-256 e permissões de acesso."""

    user_password: str = ""
    owner_password: str = ""
    allow_print: bool = True
    allow_copy: bool = True
    allow_modify: bool = False
    allow_annotate: bool = True


def protect_workspace(
    pages: list[PageItem],
    documents: dict[str, SourceDocument],
    output_path: str | Path,
    options: SecurityOptions,
    progress_cb: ProgressCallback | None = None,
    is_cancelled: CancelCheck | None = None,
) -> Path:
    """Exporta o workspace protegido com criptografia AES-256 e controle de permissões."""
    user_pw = options.user_password
    owner_pw = options.owner_password
    if not user_pw and not owner_pw:
        raise PdfError("Informe ao menos uma senha de abertura ou senha de proprietário.")

    perms = int(pymupdf.PDF_PERM_ACCESSIBILITY)
    if options.allow_print:
        perms |= int(pymupdf.PDF_PERM_PRINT)
    if options.allow_copy:
        perms |= int(pymupdf.PDF_PERM_COPY)
    if options.allow_modify:
        perms |= int(pymupdf.PDF_PERM_MODIFY)
    if options.allow_annotate:
        perms |= int(pymupdf.PDF_PERM_ANNOTATE)

    # Se não houver senha de proprietário explícita, gera uma distinta para manter permissões ativas
    effective_owner_pw = owner_pw if owner_pw else uuid4().hex

    opened_pdfs: dict[str, pymupdf.Document] = {}
    out_doc = _build_workspace_doc(
        pages=pages,
        documents=documents,
        opened_pdfs=opened_pdfs,
        progress_cb=progress_cb,
        is_cancelled=is_cancelled,
        progress_prefix="Protegendo página",
        total_steps_override=len(pages) + 1,
    )
    try:
        if is_cancelled is not None and is_cancelled():
            raise InterruptedError("Operação cancelada pelo usuário.")
        if progress_cb is not None:
            progress_cb(len(pages), len(pages) + 1, "Criptografando PDF com AES-256...")

        saved = _save_doc_atomic_advanced(
            out_doc=out_doc,
            output_path=output_path,
            opened_pdfs=opened_pdfs,
            documents=documents,
            garbage=3,
            deflate=True,
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            permissions=perms,
            user_pw=user_pw,
            owner_pw=effective_owner_pw,
        )
        if progress_cb is not None:
            progress_cb(len(pages) + 1, len(pages) + 1, "PDF protegido com sucesso!")
        return saved
    except Exception:
        if not out_doc.is_closed:
            out_doc.close()
        raise
    finally:
        for src_pdf in opened_pdfs.values():
            if not src_pdf.is_closed:
                src_pdf.close()


def unlock_workspace(
    pages: list[PageItem],
    documents: dict[str, SourceDocument],
    output_path: str | Path,
    progress_cb: ProgressCallback | None = None,
    is_cancelled: CancelCheck | None = None,
) -> Path:
    """Exporta o workspace sem criptografia/senha (RF-07.2)."""
    opened_pdfs: dict[str, pymupdf.Document] = {}
    out_doc = _build_workspace_doc(
        pages=pages,
        documents=documents,
        opened_pdfs=opened_pdfs,
        progress_cb=progress_cb,
        is_cancelled=is_cancelled,
        progress_prefix="Desbloqueando página",
        total_steps_override=len(pages) + 1,
    )
    try:
        if is_cancelled is not None and is_cancelled():
            raise InterruptedError("Operação cancelada pelo usuário.")
        if progress_cb is not None:
            progress_cb(len(pages), len(pages) + 1, "Gravando PDF desbloqueado...")

        saved = _save_doc_atomic_advanced(
            out_doc=out_doc,
            output_path=output_path,
            opened_pdfs=opened_pdfs,
            documents=documents,
            garbage=3,
            deflate=True,
            encryption=pymupdf.PDF_ENCRYPT_NONE,
        )
        if progress_cb is not None:
            progress_cb(len(pages) + 1, len(pages) + 1, "PDF desbloqueado com sucesso!")
        return saved
    except Exception:
        if not out_doc.is_closed:
            out_doc.close()
        raise
    finally:
        for src_pdf in opened_pdfs.values():
            if not src_pdf.is_closed:
                src_pdf.close()


# ===========================================================================
# 3. MARCA D'ÁGUA (RF-08.1)
# ===========================================================================
class WatermarkType(StrEnum):
    TEXT = "text"
    IMAGE = "image"


class WatermarkPosition(StrEnum):
    CENTER = "center"
    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"
    TILE = "tile"


@dataclass(frozen=True, slots=True)
class WatermarkOptions:
    """Configuração visual e de posicionamento da marca d'água."""

    watermark_type: WatermarkType = WatermarkType.TEXT
    text: str = "CONFIDENCIAL"
    image_path: Path | None = None
    opacity: float = 0.25
    rotation: int = 45
    font_size: int = 48
    image_scale: float = 0.35
    color_hex: str = "#E11D48"
    position: WatermarkPosition = WatermarkPosition.CENTER
    behind_content: bool = False
    page_indices: tuple[int, ...] | None = None  # None = todas as páginas


def _prepare_watermark_image(
    image_path: Path,
    opacity: float,
    rotation: int,
) -> tuple[bytes, int, int]:
    """Carrega imagem de marca d'água, aplica opacidade no canal alfa e rotação."""
    if not image_path.exists() or not image_path.is_file():
        raise PdfError(f"Imagem de marca d'água não encontrada: '{image_path.name}'.")

    with Image.open(image_path) as raw:
        rgba = raw.convert("RGBA")
        alpha = rgba.getchannel("A")
        factor = max(0.05, min(1.0, opacity))
        alpha = alpha.point(lambda a: int(a * factor))
        rgba.putalpha(alpha)
        if rotation % 360 != 0:
            rgba = rgba.rotate(rotation, expand=True, resample=Image.Resampling.BICUBIC)
        buf = io.BytesIO()
        rgba.save(buf, format="PNG")
        return buf.getvalue(), rgba.width, rgba.height


def _watermark_anchor_points(
    rect: pymupdf.Rect,
    position: WatermarkPosition,
    margin_x: float = 48.0,
    margin_y: float = 54.0,
) -> list[pymupdf.Point]:
    """Retorna os centros (em pontos PDF) onde a marca d'água deve ser desenhada."""
    w, h = rect.width, rect.height
    if position == WatermarkPosition.CENTER:
        return [pymupdf.Point(w / 2.0, h / 2.0)]
    if position == WatermarkPosition.TOP_LEFT:
        return [pymupdf.Point(w * 0.26 + margin_x * 0.2, h * 0.14 + margin_y * 0.2)]
    if position == WatermarkPosition.TOP_RIGHT:
        return [pymupdf.Point(w * 0.74 - margin_x * 0.2, h * 0.14 + margin_y * 0.2)]
    if position == WatermarkPosition.BOTTOM_LEFT:
        return [pymupdf.Point(w * 0.26 + margin_x * 0.2, h * 0.86 - margin_y * 0.2)]
    if position == WatermarkPosition.BOTTOM_RIGHT:
        return [pymupdf.Point(w * 0.74 - margin_x * 0.2, h * 0.86 - margin_y * 0.2)]

    # TILE (Mosaico 3x3 bem distribuído)
    return [pymupdf.Point(w * fx, h * fy) for fy in (0.20, 0.50, 0.80) for fx in (0.22, 0.52, 0.82)]


def _draw_watermark_on_page(
    page: pymupdf.Page,
    options: WatermarkOptions,
    prepared_image: tuple[bytes, int, int] | None,
) -> None:
    """Aplica a marca d'água (texto vetorial ou imagem PNG) sobre uma página PyMuPDF."""
    rect = page.rect
    opacity = max(0.05, min(1.0, options.opacity))
    anchors = _watermark_anchor_points(rect, options.position)
    overlay = not options.behind_content

    if options.watermark_type == WatermarkType.TEXT:
        text = options.text.strip()
        if not text:
            raise PdfError("Informe o texto da marca d'água.")

        fontsize = max(10, min(140, options.font_size))
        if options.position == WatermarkPosition.TILE:
            fontsize = max(12, round(fontsize * 0.58))

        rgb = _hex_to_rgb01(options.color_hex)
        text_w = pymupdf.get_text_length(text, fontname="hebo", fontsize=fontsize)
        # Ajuste de linha base para centralizar visualmente no ponto pivô
        baseline_offset = fontsize * 0.34
        rot_matrix = pymupdf.Matrix(-options.rotation)

        for center in anchors:
            origin = pymupdf.Point(center.x - text_w / 2.0, center.y + baseline_offset)
            page.insert_text(
                origin,
                text,
                fontsize=fontsize,
                fontname="hebo",
                color=rgb,
                fill_opacity=opacity,
                morph=(center, rot_matrix),
                overlay=overlay,
            )
        return

    if prepared_image is None:
        raise PdfError("Selecione uma imagem válida para a marca d'água.")

    img_bytes, img_w, img_h = prepared_image
    scale = max(0.08, min(0.95, options.image_scale))
    if options.position == WatermarkPosition.TILE:
        scale = min(scale, 0.24)

    target_w = rect.width * scale
    aspect = img_h / max(1, img_w)
    target_h = target_w * aspect
    if target_h > rect.height * 0.85:
        target_h = rect.height * 0.85
        target_w = target_h / max(0.01, aspect)

    for center in anchors:
        img_rect = pymupdf.Rect(
            center.x - target_w / 2.0,
            center.y - target_h / 2.0,
            center.x + target_w / 2.0,
            center.y + target_h / 2.0,
        )
        page.insert_image(img_rect, stream=img_bytes, overlay=overlay)


def apply_watermark_workspace(
    pages: list[PageItem],
    documents: dict[str, SourceDocument],
    output_path: str | Path,
    options: WatermarkOptions,
    progress_cb: ProgressCallback | None = None,
    is_cancelled: CancelCheck | None = None,
) -> Path:
    """Exporta o workspace com marca d'água aplicada nas páginas escolhidas (RF-08.1)."""
    prepared_image: tuple[bytes, int, int] | None = None
    if options.watermark_type == WatermarkType.IMAGE:
        if options.image_path is None:
            raise PdfError("Escolha uma imagem (PNG/JPG) para a marca d'água.")
        prepared_image = _prepare_watermark_image(
            options.image_path, options.opacity, options.rotation
        )
    elif not options.text.strip():
        raise PdfError("Informe o texto da marca d'água.")

    target_set = set(options.page_indices) if options.page_indices is not None else None
    opened_pdfs: dict[str, pymupdf.Document] = {}
    total_steps = len(pages) * 2 + 1

    out_doc = _build_workspace_doc(
        pages=pages,
        documents=documents,
        opened_pdfs=opened_pdfs,
        progress_cb=progress_cb,
        is_cancelled=is_cancelled,
        progress_prefix="Carregando página",
        total_steps_override=total_steps,
    )
    try:
        for idx in range(out_doc.page_count):
            if is_cancelled is not None and is_cancelled():
                raise InterruptedError("Operação cancelada pelo usuário.")
            if progress_cb is not None:
                progress_cb(
                    len(pages) + idx,
                    total_steps,
                    f"Aplicando marca d'água na página {idx + 1} de {out_doc.page_count}...",
                )
            if target_set is None or idx in target_set:
                _draw_watermark_on_page(out_doc[idx], options, prepared_image)

        if progress_cb is not None:
            progress_cb(total_steps - 1, total_steps, "Gravando PDF com marca d'água...")

        saved = _save_doc_atomic_advanced(
            out_doc=out_doc,
            output_path=output_path,
            opened_pdfs=opened_pdfs,
            documents=documents,
        )
        if progress_cb is not None:
            progress_cb(total_steps, total_steps, "Marca d'água aplicada com sucesso!")
        return saved
    except Exception:
        if not out_doc.is_closed:
            out_doc.close()
        raise
    finally:
        for src_pdf in opened_pdfs.values():
            if not src_pdf.is_closed:
                src_pdf.close()


def render_watermark_preview(
    page_item: PageItem,
    documents: dict[str, SourceDocument],
    options: WatermarkOptions,
    max_side_px: int = 340,
) -> RenderedImage:
    """Renderiza em memória uma prévia fiel de 1 página com a marca d'água aplicada."""
    opened_pdfs: dict[str, pymupdf.Document] = {}
    out_doc = pymupdf.open()
    try:
        PdfEngine._append_workspace_page(
            out_doc=out_doc,
            page_item=page_item,
            documents=documents,
            opened_pdfs=opened_pdfs,
            display_page_num=1,
        )
        page = out_doc[0]
        prepared_img: tuple[bytes, int, int] | None = None
        if (
            options.watermark_type == WatermarkType.IMAGE
            and options.image_path is not None
            and options.image_path.exists()
        ):
            prepared_img = _prepare_watermark_image(
                options.image_path, options.opacity, options.rotation
            )
        if (options.watermark_type == WatermarkType.TEXT and options.text.strip()) or (
            prepared_img is not None
        ):
            _draw_watermark_on_page(page, options, prepared_img)

        longest = max(page.rect.width, page.rect.height, 1.0)
        zoom = max(64, max_side_px) / longest
        pix = page.get_pixmap(
            matrix=pymupdf.Matrix(zoom, zoom), alpha=False, colorspace=pymupdf.csRGB
        )
        return RenderedImage(
            width=pix.width,
            height=pix.height,
            bytes_per_line=pix.stride,
            data=bytes(pix.samples),
        )
    finally:
        if not out_doc.is_closed:
            out_doc.close()
        for src_pdf in opened_pdfs.values():
            if not src_pdf.is_closed:
                src_pdf.close()


# ===========================================================================
# 4. NUMERAÇÃO DE PÁGINAS (RF-08.2)
# ===========================================================================
class PageNumberPosition(StrEnum):
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_CENTER = "bottom_center"
    BOTTOM_RIGHT = "bottom_right"
    TOP_LEFT = "top_left"
    TOP_CENTER = "top_center"
    TOP_RIGHT = "top_right"


@dataclass(frozen=True, slots=True)
class PageNumberOptions:
    """Opções para inserção de numeração de páginas no cabeçalho ou rodapé."""

    template: str = "Página {n} de {total}"
    position: PageNumberPosition = PageNumberPosition.BOTTOM_CENTER
    start_number: int = 1
    start_from_page: int = 1  # 1-based página do documento onde inicia a numeração
    font_size: int = 11
    margin_pt: float = 28.0
    color_hex: str = "#374151"


def format_page_number_label(template: str, current_num: int, total_num: int) -> str:
    """Formata o rótulo da página substituindo {n} e {total} de forma segura."""
    raw = template.strip() or "{n}"
    return raw.replace("{n}", str(current_num)).replace("{total}", str(total_num))


def _draw_page_number_on_page(
    page: pymupdf.Page,
    label: str,
    options: PageNumberOptions,
) -> None:
    """Insere o texto de numeração vetorial na posição configurada com margens seguras."""
    rect = page.rect
    margin = max(10.0, min(120.0, options.margin_pt))
    fontsize = max(7, min(32, options.font_size))
    rgb = _hex_to_rgb01(options.color_hex)

    box_h = fontsize * 1.8
    is_top = options.position.value.startswith("top_")
    if is_top:
        y0 = margin
        y1 = min(rect.height - 4.0, y0 + box_h)
    else:
        y1 = max(box_h + 4.0, rect.height - margin + fontsize * 0.4)
        y0 = max(4.0, y1 - box_h)

    box = pymupdf.Rect(margin, y0, max(margin + 20.0, rect.width - margin), y1)

    if options.position.value.endswith("_left"):
        align = pymupdf.TEXT_ALIGN_LEFT
    elif options.position.value.endswith("_right"):
        align = pymupdf.TEXT_ALIGN_RIGHT
    else:
        align = pymupdf.TEXT_ALIGN_CENTER

    page.insert_textbox(
        box,
        label,
        fontsize=fontsize,
        fontname="helv",
        color=rgb,
        align=align,
        overlay=True,
    )


def apply_page_numbers_workspace(
    pages: list[PageItem],
    documents: dict[str, SourceDocument],
    output_path: str | Path,
    options: PageNumberOptions | None = None,
    progress_cb: ProgressCallback | None = None,
    is_cancelled: CancelCheck | None = None,
) -> Path:
    """Exporta o workspace inserindo numeração de páginas configurável (RF-08.2)."""
    opts = options or PageNumberOptions()
    start_from = max(1, opts.start_from_page)
    opened_pdfs: dict[str, pymupdf.Document] = {}
    total_steps = len(pages) * 2 + 1

    out_doc = _build_workspace_doc(
        pages=pages,
        documents=documents,
        opened_pdfs=opened_pdfs,
        progress_cb=progress_cb,
        is_cancelled=is_cancelled,
        progress_prefix="Carregando página",
        total_steps_override=total_steps,
    )
    try:
        numbered_count = max(0, out_doc.page_count - (start_from - 1))
        total_display = opts.start_number + max(0, numbered_count - 1)

        for idx in range(out_doc.page_count):
            if is_cancelled is not None and is_cancelled():
                raise InterruptedError("Operação cancelada pelo usuário.")
            page_num_1based = idx + 1
            if progress_cb is not None:
                progress_cb(
                    len(pages) + idx,
                    total_steps,
                    f"Numerando página {page_num_1based} de {out_doc.page_count}...",
                )
            if page_num_1based >= start_from:
                display_num = opts.start_number + (page_num_1based - start_from)
                label = format_page_number_label(opts.template, display_num, total_display)
                _draw_page_number_on_page(out_doc[idx], label, opts)

        if progress_cb is not None:
            progress_cb(total_steps - 1, total_steps, "Gravando PDF numerado...")

        saved = _save_doc_atomic_advanced(
            out_doc=out_doc,
            output_path=output_path,
            opened_pdfs=opened_pdfs,
            documents=documents,
        )
        if progress_cb is not None:
            progress_cb(total_steps, total_steps, "Numeração concluída com sucesso!")
        return saved
    except Exception:
        if not out_doc.is_closed:
            out_doc.close()
        raise
    finally:
        for src_pdf in opened_pdfs.values():
            if not src_pdf.is_closed:
                src_pdf.close()


def render_page_number_preview(
    page_item: PageItem,
    documents: dict[str, SourceDocument],
    options: PageNumberOptions,
    sample_number: int,
    sample_total: int,
    max_side_px: int = 340,
) -> RenderedImage:
    """Renderiza prévia visual de 1 página mostrando onde a numeração ficará."""
    opened_pdfs: dict[str, pymupdf.Document] = {}
    out_doc = pymupdf.open()
    try:
        PdfEngine._append_workspace_page(
            out_doc=out_doc,
            page_item=page_item,
            documents=documents,
            opened_pdfs=opened_pdfs,
            display_page_num=1,
        )
        page = out_doc[0]
        label = format_page_number_label(options.template, sample_number, sample_total)
        _draw_page_number_on_page(page, label, options)

        longest = max(page.rect.width, page.rect.height, 1.0)
        zoom = max(64, max_side_px) / longest
        pix = page.get_pixmap(
            matrix=pymupdf.Matrix(zoom, zoom), alpha=False, colorspace=pymupdf.csRGB
        )
        return RenderedImage(
            width=pix.width,
            height=pix.height,
            bytes_per_line=pix.stride,
            data=bytes(pix.samples),
        )
    finally:
        if not out_doc.is_closed:
            out_doc.close()
        for src_pdf in opened_pdfs.values():
            if not src_pdf.is_closed:
                src_pdf.close()


# ===========================================================================
# 5. METADADOS E INSPEÇÃO (RF-09.1, RF-09.2)
# ===========================================================================
@dataclass(frozen=True, slots=True)
class PdfMetadataInfo:
    """Propriedades e informações técnicas inspecionadas do workspace/documento principal."""

    title: str
    author: str
    subject: str
    keywords: str
    creator: str
    producer: str
    pdf_version: str
    page_count: int
    total_size_bytes: int
    is_encrypted: bool
    source_name: str


@dataclass(frozen=True, slots=True)
class PdfMetadataUpdate:
    """Novos valores de metadados a gravar (ou limpeza total para privacidade)."""

    title: str = ""
    author: str = ""
    subject: str = ""
    keywords: str = ""
    creator: str = ""
    clear_all: bool = False


def inspect_workspace_metadata(
    pages: list[PageItem],
    documents: list[SourceDocument],
) -> PdfMetadataInfo:
    """Inspeciona metadados e propriedades técnicas do PDF principal do workspace."""
    total_size = sum(d.file_size_bytes for d in documents)
    pdf_docs = [d for d in documents if d.source_type == PageSourceType.PDF]

    if not pdf_docs:
        return PdfMetadataInfo(
            title="",
            author="",
            subject="",
            keywords="",
            creator="",
            producer="",
            pdf_version="PDF 1.7 (Novo)",
            page_count=len(pages),
            total_size_bytes=total_size,
            is_encrypted=False,
            source_name=documents[0].name if documents else "Workspace atual",
        )

    primary = pdf_docs[0]
    meta: dict[str, str] = {}
    is_encrypted = primary.password is not None

    if primary.path.exists():
        doc = pymupdf.open(primary.path)
        try:
            is_encrypted = bool(doc.is_encrypted)
            if doc.needs_pass and primary.password is not None:
                doc.authenticate(primary.password)
            raw_meta = doc.metadata or {}
            meta = {k: str(v or "") for k, v in raw_meta.items()}
        finally:
            doc.close()

    return PdfMetadataInfo(
        title=meta.get("title", ""),
        author=meta.get("author", ""),
        subject=meta.get("subject", ""),
        keywords=meta.get("keywords", ""),
        creator=meta.get("creator", ""),
        producer=meta.get("producer", ""),
        pdf_version=meta.get("format", "PDF 1.7") or "PDF 1.7",
        page_count=len(pages),
        total_size_bytes=total_size,
        is_encrypted=is_encrypted,
        source_name=primary.name
        if len(documents) == 1
        else f"{primary.name} (+{len(documents) - 1})",
    )


def export_with_metadata(
    pages: list[PageItem],
    documents: dict[str, SourceDocument],
    output_path: str | Path,
    update: PdfMetadataUpdate,
    progress_cb: ProgressCallback | None = None,
    is_cancelled: CancelCheck | None = None,
) -> Path:
    """Exporta o workspace gravando os metadados editados ou limpando todos os rastros."""
    opened_pdfs: dict[str, pymupdf.Document] = {}
    out_doc = _build_workspace_doc(
        pages=pages,
        documents=documents,
        opened_pdfs=opened_pdfs,
        progress_cb=progress_cb,
        is_cancelled=is_cancelled,
        progress_prefix="Preparando página",
        total_steps_override=len(pages) + 1,
    )
    try:
        if is_cancelled is not None and is_cancelled():
            raise InterruptedError("Operação cancelada pelo usuário.")

        if update.clear_all:
            out_doc.set_metadata({})
            out_doc.del_xml_metadata()
        else:
            out_doc.set_metadata(
                {
                    "title": update.title.strip(),
                    "author": update.author.strip(),
                    "subject": update.subject.strip(),
                    "keywords": update.keywords.strip(),
                    "creator": update.creator.strip(),
                    "producer": "DV-PDF Suite",
                }
            )

        if progress_cb is not None:
            progress_cb(len(pages), len(pages) + 1, "Gravando PDF com metadados atualizados...")

        saved = _save_doc_atomic_advanced(
            out_doc=out_doc,
            output_path=output_path,
            opened_pdfs=opened_pdfs,
            documents=documents,
        )
        if progress_cb is not None:
            progress_cb(len(pages) + 1, len(pages) + 1, "Metadados gravados com sucesso!")
        return saved
    except Exception:
        if not out_doc.is_closed:
            out_doc.close()
        raise
    finally:
        for src_pdf in opened_pdfs.values():
            if not src_pdf.is_closed:
                src_pdf.close()
