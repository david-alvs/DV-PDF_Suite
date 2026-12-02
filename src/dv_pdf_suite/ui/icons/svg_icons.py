"""Biblioteca embutida de ícones SVG (estilo Lucide) renderizados com nitidez HiDPI."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer

_ICON_PATHS: dict[str, str] = {
    "plus": ('<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>'),
    "save": (
        '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>'
        '<polyline points="17 21 17 13 7 13 7 21"/>'
        '<polyline points="7 3 7 8 15 8"/>'
    ),
    "undo": ('<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>'),
    "redo": ('<path d="M21 7v6h-6"/><path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3L21 13"/>'),
    "rotate_cw": (
        '<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>'
    ),
    "rotate_ccw": (
        '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>'
    ),
    "copy": (
        '<rect x="9" y="9" width="13" height="13" rx="2" ry="2"/>'
        '<path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>'
    ),
    "trash": (
        '<polyline points="3 6 5 6 21 6"/>'
        '<path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>'
        '<path d="M10 11v6"/>'
        '<path d="M14 11v6"/>'
        '<path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>'
    ),
    "extract": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="17 8 12 3 7 8"/>'
        '<line x1="12" y1="3" x2="12" y2="15"/>'
    ),
    "upload": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="17 8 12 3 7 8"/>'
        '<line x1="12" y1="3" x2="12" y2="15"/>'
    ),
    "download": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="7 10 12 15 17 10"/>'
        '<line x1="12" y1="15" x2="12" y2="3"/>'
    ),
    "refresh_cw": (
        '<path d="M21 2v6h-6"/>'
        '<path d="M3 12a9 9 0 0 1 15-6.7L21 8"/>'
        '<path d="M3 22v-6h6"/>'
        '<path d="M21 12a9 9 0 0 1-15 6.7L3 16"/>'
    ),
    "file_plus": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/>'
        '<line x1="12" y1="18" x2="12" y2="12"/>'
        '<line x1="9" y1="15" x2="15" y2="15"/>'
    ),
    "file_text": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/>'
        '<line x1="16" y1="13" x2="8" y2="13"/>'
        '<line x1="16" y1="17" x2="8" y2="17"/>'
    ),
    "sun": (
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2"/><path d="M12 20v2"/>'
        '<path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/>'
        '<path d="M2 12h2"/><path d="M20 12h2"/>'
        '<path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>'
    ),
    "moon": '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
    "sidebar": (
        '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>'
        '<line x1="9" y1="3" x2="9" y2="21"/>'
    ),
    "search": ('<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>'),
    "eye": (
        '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>'
    ),
    "x": '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
    "info": (
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="12" y1="16" x2="12" y2="12"/>'
        '<line x1="12" y1="8" x2="12.01" y2="8"/>'
    ),
    "arrows_reverse": ('<path d="m7 16-4-4 4-4"/><path d="M3 12h18"/><path d="m17 8 4 4-4 4"/>'),
    "zoom_in": (
        '<circle cx="11" cy="11" r="8"/>'
        '<line x1="21" y1="21" x2="16.65" y2="16.65"/>'
        '<line x1="11" y1="8" x2="11" y2="14"/>'
        '<line x1="8" y1="11" x2="14" y2="11"/>'
    ),
    "zoom_out": (
        '<circle cx="11" cy="11" r="8"/>'
        '<line x1="21" y1="21" x2="16.65" y2="16.65"/>'
        '<line x1="8" y1="11" x2="14" y2="11"/>'
    ),
    "chevron_left": '<polyline points="15 18 9 12 15 6"/>',
    "chevron_right": '<polyline points="9 18 15 12 9 6"/>',
    "check_square": (
        '<polyline points="9 11 12 14 22 4"/>'
        '<path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>'
    ),
    "filter": '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>',
    "win_minimize": '<line x1="5" y1="12" x2="19" y2="12"/>',
    "win_maximize": '<rect x="5" y="5" width="14" height="14" rx="1.5"/>',
    "win_restore": (
        '<rect x="5" y="8" width="11" height="11" rx="1.5"/>'
        '<path d="M8 8V6.5A1.5 1.5 0 0 1 9.5 5H18a1.5 1.5 0 0 1 '
        '1.5 1.5V15a1.5 1.5 0 0 1-1.5 1.5H16"/>'
    ),
    "check_circle": (
        '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>'
    ),
    "alert_triangle": (
        '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 '
        '0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
        '<line x1="12" y1="9" x2="12" y2="13"/>'
        '<line x1="12" y1="17" x2="12.01" y2="17"/>'
    ),
    "alert_circle": (
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="12" y1="8" x2="12" y2="12"/>'
        '<line x1="12" y1="16" x2="12.01" y2="16"/>'
    ),
    "folder_open": (
        '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>'
    ),
    "scissors": (
        '<circle cx="6" cy="6" r="3"/>'
        '<circle cx="6" cy="18" r="3"/>'
        '<line x1="20" y1="4" x2="8.12" y2="15.88"/>'
        '<line x1="14.47" y1="14.48" x2="20" y2="20"/>'
        '<line x1="8.12" y1="8.12" x2="12" y2="12"/>'
    ),
    "image": (
        '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>'
        '<circle cx="8.5" cy="8.5" r="1.5"/>'
        '<polyline points="21 15 16 10 5 21"/>'
    ),
    "layers": (
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/>'
        '<polyline points="2 17 12 22 22 17"/>'
        '<polyline points="2 12 12 17 22 12"/>'
    ),
    "sliders": (
        '<line x1="4" y1="21" x2="4" y2="14"/>'
        '<line x1="4" y1="10" x2="4" y2="3"/>'
        '<line x1="12" y1="21" x2="12" y2="12"/>'
        '<line x1="12" y1="8" x2="12" y2="3"/>'
        '<line x1="20" y1="21" x2="20" y2="16"/>'
        '<line x1="20" y1="12" x2="20" y2="3"/>'
        '<line x1="1" y1="14" x2="7" y2="14"/>'
        '<line x1="9" y1="8" x2="15" y2="8"/>'
        '<line x1="17" y1="16" x2="23" y2="16"/>'
    ),
    "minimize_2": (
        '<polyline points="4 14 10 14 10 20"/>'
        '<polyline points="20 10 14 10 14 4"/>'
        '<line x1="14" y1="10" x2="21" y2="3"/>'
        '<line x1="3" y1="21" x2="10" y2="14"/>'
    ),
    "lock": (
        '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"/>'
    ),
    "unlock": (
        '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>'
        '<path d="M7 11V7a5 5 0 0 1 9.9-1"/>'
    ),
    "droplet": ('<path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/>'),
    "hash": (
        '<line x1="4" y1="9" x2="20" y2="9"/>'
        '<line x1="4" y1="15" x2="20" y2="15"/>'
        '<line x1="10" y1="3" x2="8" y2="21"/>'
        '<line x1="16" y1="3" x2="14" y2="21"/>'
    ),
    "tag": (
        '<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 '
        '8.59a2 2 0 0 1 0 2.82z"/>'
        '<line x1="7" y1="7" x2="7.01" y2="7"/>'
    ),
    "sparkles": (
        '<path d="M12 3l1.91 5.8L20 10.7l-6.09 1.9L12 18.4l-1.91-5.8L4 10.7l6.09-1.9L12 3z"/>'
    ),
    "keyboard": (
        '<rect x="2" y="4" width="20" height="16" rx="2" ry="2"/>'
        '<path d="M6 8h.001"/><path d="M10 8h.001"/><path d="M14 8h.001"/><path d="M18 8h.001"/>'
        '<path d="M8 12h.001"/><path d="M12 12h.001"/><path d="M16 12h.001"/>'
        '<path d="M7 16h10"/>'
    ),
}

_SVG_PIXMAP_CACHE: dict[tuple[str, str, int, float], QPixmap] = {}
_SVG_PIXMAP_CACHE_MAX = 256


def clear_icon_cache() -> None:
    """Limpa o cache em memória de ícones SVG renderizados."""
    _SVG_PIXMAP_CACHE.clear()


def render_svg_pixmap(
    name: str,
    color: str,
    size: int = 18,
    stroke_width: float = 2.0,
) -> QPixmap:
    """Renderiza um ícone SVG nítido (2x supersampling HiDPI) com cache leve."""
    cache_key = (name, color, size, stroke_width)
    cached = _SVG_PIXMAP_CACHE.get(cache_key)
    if cached is not None and not cached.isNull():
        return cached

    inner = _ICON_PATHS.get(name, _ICON_PATHS["file_text"])
    svg_xml = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="{stroke_width}" '
        f'stroke-linecap="round" stroke-linejoin="round">{inner}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg_xml.encode("utf-8")))
    dpr = 2
    pixmap = QPixmap(size * dpr, size * dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(float(dpr))

    if len(_SVG_PIXMAP_CACHE) >= _SVG_PIXMAP_CACHE_MAX:
        _SVG_PIXMAP_CACHE.pop(next(iter(_SVG_PIXMAP_CACHE)), None)
    _SVG_PIXMAP_CACHE[cache_key] = pixmap
    return pixmap


def svg_icon(name: str, color: str, size: int = 18, stroke_width: float = 2.0) -> QIcon:
    """Retorna um QIcon vetorial pronto para botões, menus e ações."""
    return QIcon(render_svg_pixmap(name, color, size=size, stroke_width=stroke_width))


def make_app_logo_pixmap(accent_hex: str = "#E11D48", size: int = 32, dpr: int = 2) -> QPixmap:
    """Desenha o 'Emblema DV Rubi Limpo' (folha dobrada + gradiente rubi + monograma DV)."""
    px = size * dpr
    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    # Normaliza o sistema de coordenadas para 64x64 (mesma geometria da vitrine aprovada)
    scale = px / 64.0
    painter.scale(scale, scale)

    # Corpo em folha arredondada com canto superior direito chanfrado/dobrado
    r = 15.0
    body = QPainterPath()
    body.moveTo(3.0 + r, 3.0)
    body.lineTo(44.0, 3.0)
    body.lineTo(61.0, 20.0)
    body.lineTo(61.0, 61.0 - r)
    body.arcTo(QRectF(61.0 - 2 * r, 61.0 - 2 * r, 2 * r, 2 * r), 0.0, -90.0)
    body.lineTo(3.0 + r, 61.0)
    body.arcTo(QRectF(3.0, 61.0 - 2 * r, 2 * r, 2 * r), -90.0, -90.0)
    body.lineTo(3.0, 3.0 + r)
    body.arcTo(QRectF(3.0, 3.0, 2 * r, 2 * r), 180.0, -90.0)
    body.closeSubpath()

    grad = QLinearGradient(QPointF(3.0, 3.0), QPointF(61.0, 61.0))
    grad.setColorAt(0.0, QColor("#F43F5E"))
    grad.setColorAt(0.50, QColor(accent_hex))
    grad.setColorAt(1.0, QColor("#881337"))
    painter.fillPath(body, grad)

    # Canto dobrado translúcido elegante no topo direito
    fold = QPainterPath()
    fold.moveTo(44.0, 3.0)
    fold.lineTo(44.0, 14.0)
    fold.arcTo(QRectF(44.0, 8.0, 12.0, 12.0), 180.0, 90.0)
    fold.lineTo(61.0, 20.0)
    fold.closeSubpath()
    painter.fillPath(fold, QColor(255, 255, 255, 86))

    # Monograma "DV" em alto contraste branco
    font = QFont("Segoe UI")
    font.setPixelSize(25)
    font.setWeight(QFont.Weight.Black)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, -0.6)
    painter.setFont(font)
    painter.setPen(QColor("#FFFFFF"))
    painter.drawText(QRectF(3.0, 15.5, 56.0, 31.0), Qt.AlignmentFlag.AlignCenter, "DV")

    # Barra de acento inferior suave
    bar = QPainterPath()
    bar.addRoundedRect(QRectF(19.0, 47.0, 24.0, 3.2), 1.6, 1.6)
    painter.fillPath(bar, QColor(255, 255, 255, 145))

    painter.end()
    pixmap.setDevicePixelRatio(float(dpr))
    return pixmap


def make_app_window_icon(accent_hex: str = "#E11D48") -> QIcon:
    """Cria QIcon multi-resolução para nitidez impecável na barra de tarefas do Windows."""
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(make_app_logo_pixmap(accent_hex=accent_hex, size=sz, dpr=1))
    return icon
