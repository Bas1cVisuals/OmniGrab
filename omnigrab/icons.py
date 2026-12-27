"""Crisp procedural vector icon system for OmniGrab (DPI-sharp, zero emoji)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

# Bounded in-memory cache so icons are rendered once per (name, color, size)
_ICON_CACHE: Dict[Tuple[str, str, int], QIcon] = {}
_PIXMAP_CACHE: Dict[Tuple[str, str, int], QPixmap] = {}


def _make_pen(color: str, stroke: float) -> QPen:
    pen = QPen(
        QColor(color),
        stroke,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    return pen


def _draw_glyph(p: QPainter, name: str, s: float, color: str, stroke_scale: float = 1.0) -> None:
    """Draw a 24x24 normalized minimalist geometric vector glyph."""
    u = s / 24.0
    pen = _make_pen(color, max(1.3, 1.85 * u * stroke_scale))
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    def pt(x: float, y: float) -> QPointF:
        return QPointF(x * u, y * u)

    def path_of(*coords: Tuple[float, float], closed: bool = False) -> QPainterPath:
        path = QPainterPath()
        if not coords:
            return path
        path.moveTo(pt(*coords[0]))
        for cx, cy in coords[1:]:
            path.lineTo(pt(cx, cy))
        if closed:
            path.closeSubpath()
        return path

    if name == "download":
        p.drawLine(pt(12, 4), pt(12, 15))
        p.drawPath(path_of((7.5, 11), (12, 15.5), (16.5, 11)))
        p.drawPath(path_of((4.5, 16.5), (4.5, 18.5), (5.5, 19.5), (18.5, 19.5), (19.5, 18.5), (19.5, 16.5)))

    elif name == "queue":
        p.drawPath(path_of((4, 8), (12, 4), (20, 8), (12, 12), closed=True))
        p.drawPath(path_of((4, 12.5), (12, 16.5), (20, 12.5)))
        p.drawPath(path_of((4, 16.5), (12, 20.5), (20, 16.5)))

    elif name == "history":
        p.drawArc(QRectF(4 * u, 4 * u, 16 * u, 16 * u), 90 * 16, -300 * 16)
        p.drawPath(path_of((4, 5), (4, 9.2), (8.2, 9.2)))
        p.drawPath(path_of((12, 7.8), (12, 12.2), (15.2, 14)))

    elif name == "globe":
        p.drawEllipse(QRectF(3.5 * u, 3.5 * u, 17 * u, 17 * u))
        p.drawEllipse(QRectF(8.2 * u, 3.5 * u, 7.6 * u, 17 * u))
        p.drawLine(pt(3.8, 12), pt(20.2, 12))
        p.drawLine(pt(5.5, 8), pt(18.5, 8))
        p.drawLine(pt(5.5, 16), pt(18.5, 16))

    elif name == "settings":
        # Clean geometric sliders/gear-hybrid (ultra sharp at 16-20px)
        p.drawEllipse(QRectF(8.8 * u, 8.8 * u, 6.4 * u, 6.4 * u))
        gear = QPainterPath()
        cx, cy = 12.0, 12.0
        for i in range(8):
            a = i * math.pi / 4.0
            a_left = a - 0.16
            a_right = a + 0.16
            r_in = 6.9
            r_out = 9.0
            pts = [
                (cx + r_in * math.cos(a_left), cy + r_in * math.sin(a_left)),
                (cx + r_out * math.cos(a_left * 0.999), cy + r_out * math.sin(a_left * 0.999)),
                (cx + r_out * math.cos(a_right), cy + r_out * math.sin(a_right)),
                (cx + r_in * math.cos(a_right), cy + r_in * math.sin(a_right)),
            ]
            if i == 0:
                gear.moveTo(pt(*pts[0]))
            else:
                gear.lineTo(pt(*pts[0]))
            for px, py in pts[1:]:
                gear.lineTo(pt(px, py))
        gear.closeSubpath()
        p.drawPath(gear)

    elif name == "terminal":
        p.drawRoundedRect(QRectF(3.5 * u, 4.5 * u, 17 * u, 15 * u), 3 * u, 3 * u)
        p.drawPath(path_of((7.5, 9.5), (10.5, 12), (7.5, 14.5)))
        p.drawLine(pt(12.5, 14.5), pt(16.5, 14.5))

    elif name == "folder":
        fp = QPainterPath()
        fp.moveTo(pt(3.5, 8))
        fp.lineTo(pt(3.5, 18.2))
        fp.quadTo(pt(3.5, 19.5), pt(4.8, 19.5))
        fp.lineTo(pt(19.2, 19.5))
        fp.quadTo(pt(20.5, 19.5), pt(20.5, 18.2))
        fp.lineTo(pt(20.5, 9.2))
        fp.quadTo(pt(20.5, 8), pt(19.2, 8))
        fp.lineTo(pt(12, 8))
        fp.lineTo(pt(10, 5.5))
        fp.lineTo(pt(4.8, 5.5))
        fp.quadTo(pt(3.5, 5.5), pt(3.5, 6.8))
        fp.closeSubpath()
        p.drawPath(fp)

    elif name == "plus":
        p.drawLine(pt(12, 5), pt(12, 19))
        p.drawLine(pt(5, 12), pt(19, 12))

    elif name == "paste":
        p.drawRoundedRect(QRectF(5 * u, 5.5 * u, 14 * u, 15 * u), 2.5 * u, 2.5 * u)
        p.drawRoundedRect(QRectF(8.5 * u, 3.2 * u, 7 * u, 3.6 * u), 1.4 * u, 1.4 * u)
        p.drawLine(pt(8.5, 11.5), pt(15.5, 11.5))
        p.drawLine(pt(8.5, 15.2), pt(13.5, 15.2))

    elif name == "search":
        p.drawEllipse(QRectF(4.5 * u, 4.5 * u, 11.5 * u, 11.5 * u))
        p.drawLine(pt(14.6, 14.6), pt(19.5, 19.5))

    elif name == "refresh":
        p.drawArc(QRectF(4.5 * u, 4.5 * u, 15 * u, 15 * u), 35 * 16, 290 * 16)
        p.drawPath(path_of((15.2, 5.4), (19.2, 6.2), (18.4, 10.2)))

    elif name == "stop":
        p.drawRoundedRect(QRectF(6.5 * u, 6.5 * u, 11 * u, 11 * u), 2.2 * u, 2.2 * u)

    elif name == "open":
        p.drawPath(path_of((14, 5), (19, 5), (19, 10)))
        p.drawLine(pt(19, 5), pt(11, 13))
        p.drawPath(path_of((10, 6), (5.8, 6), (4.8, 7), (4.8, 18.2), (5.8, 19.2), (17, 19.2), (18, 18.2), (18, 14)))

    elif name == "close":
        p.drawLine(pt(6.5, 6.5), pt(17.5, 17.5))
        p.drawLine(pt(17.5, 6.5), pt(6.5, 17.5))

    elif name == "trash":
        p.drawLine(pt(4.5, 7), pt(19.5, 7))
        p.drawPath(path_of((9, 7), (9, 4.8), (15, 4.8), (15, 7)))
        p.drawPath(path_of((6.5, 7), (7.2, 19.2), (16.8, 19.2), (17.5, 7)))
        p.drawLine(pt(10.3, 10.8), pt(10.3, 15.8))
        p.drawLine(pt(13.7, 10.8), pt(13.7, 15.8))

    elif name == "check":
        p.drawPath(path_of((5, 12.6), (9.8, 17.4), (19.2, 7.2)))

    elif name == "chevron_down":
        p.drawPath(path_of((6.5, 9.2), (12, 14.8), (17.5, 9.2)))

    elif name == "chevron_up":
        p.drawPath(path_of((6.5, 14.8), (12, 9.2), (17.5, 14.8)))

    elif name == "arrow_right":
        p.drawLine(pt(5, 12), pt(18.5, 12))
        p.drawPath(path_of((13, 6.5), (18.5, 12), (13, 17.5)))

    elif name == "shield":
        sp = QPainterPath()
        sp.moveTo(pt(12, 3.5))
        sp.lineTo(pt(19, 6.5))
        sp.lineTo(pt(19, 12.2))
        sp.quadTo(pt(19, 17.5), pt(12, 20.6))
        sp.quadTo(pt(5, 17.5), pt(5, 12.2))
        sp.lineTo(pt(5, 6.5))
        sp.closeSubpath()
        p.drawPath(sp)
        p.drawPath(path_of((8.8, 12), (11, 14.2), (15.4, 9.8)))

    elif name == "link":
        p.drawPath(path_of((10, 13.5), (14, 9.5)))
        p.drawArc(QRectF(4.2 * u, 9.2 * u, 7.6 * u, 7.6 * u), 90 * 16, 180 * 16)
        p.drawArc(QRectF(12.2 * u, 7.2 * u, 7.6 * u, 7.6 * u), -90 * 16, 180 * 16)

    elif name == "copy":
        p.drawRoundedRect(QRectF(8.5 * u, 8.5 * u, 11 * u, 11 * u), 2.2 * u, 2.2 * u)
        p.drawPath(path_of((15.5, 8.5), (15.5, 5.5), (5.5, 5.5), (5.5, 15.5), (8.5, 15.5)))

    elif name == "spark":
        sp = QPainterPath()
        sp.moveTo(pt(12, 3.5))
        sp.quadTo(pt(12.8, 11.2), pt(20.5, 12))
        sp.quadTo(pt(12.8, 12.8), pt(12, 20.5))
        sp.quadTo(pt(11.2, 12.8), pt(3.5, 12))
        sp.quadTo(pt(11.2, 11.2), pt(12, 3.5))
        sp.closeSubpath()
        p.drawPath(sp)


def get_pixmap(name: str, color: str = "#98A2B3", size: int = 18, stroke_scale: float = 1.0) -> QPixmap:
    key = (name, color, size)
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached
    # Render at 2x for crisp HiDPI edges
    render_sz = size * 2
    pm = QPixmap(render_sz, render_sz)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    _draw_glyph(p, name, float(render_sz), color, stroke_scale=stroke_scale)
    p.end()
    pm.setDevicePixelRatio(2.0)
    _PIXMAP_CACHE[key] = pm
    return pm


def get_icon(name: str, color: str = "#98A2B3", size: int = 18, active_color: str = "") -> QIcon:
    key = (name, f"{color}|{active_color}", size)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached
    icon = QIcon()
    pm_norm = get_pixmap(name, color, size)
    icon.addPixmap(pm_norm, QIcon.Mode.Normal, QIcon.State.Off)
    if active_color:
        pm_on = get_pixmap(name, active_color, size)
        icon.addPixmap(pm_on, QIcon.Mode.Normal, QIcon.State.On)
        icon.addPixmap(pm_on, QIcon.Mode.Active, QIcon.State.On)
    _ICON_CACHE[key] = icon
    return icon


def create_app_pixmap(size: int = 256) -> QPixmap:
    """Create OmniGrab's minimalist obsidian-indigo rounded squircle app icon."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    margin = size * 0.06
    rect = QRectF(margin, margin, size - margin * 2, size - margin * 2)
    radius = size * 0.25

    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor("#5E6AD2"))
    grad.setColorAt(1.0, QColor("#3B6BA5"))

    bg_path = QPainterPath()
    bg_path.addRoundedRect(rect, radius, radius)
    p.fillPath(bg_path, grad)

    # Soft inner specular ring
    p.setPen(QPen(QColor(255, 255, 255, 48), max(1.0, size * 0.015)))
    inner = rect.adjusted(size * 0.015, size * 0.015, -size * 0.015, -size * 0.015)
    inner_path = QPainterPath()
    inner_path.addRoundedRect(inner, radius * 0.92, radius * 0.92)
    p.drawPath(inner_path)

    # Clean white download glyph
    pad = size * 0.20
    p.save()
    p.translate(pad, pad)
    _draw_glyph(p, "download", size - pad * 2, "#F2F5FA", stroke_scale=1.18)
    p.restore()
    p.end()
    return pm


def create_app_icon() -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(create_app_pixmap(sz))
    return icon


def save_icon_assets(assets_dir: Path) -> Path:
    """Write app .ico/.png and crisp UI control glyphs (check, chevrons) for QSS."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    png_path = assets_dir / "omnigrab.png"
    ico_path = assets_dir / "omnigrab.ico"

    create_app_pixmap(256).save(str(png_path), "PNG")
    try:
        from PIL import Image

        img = Image.open(png_path).convert("RGBA")
        img.save(
            ico_path,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    except Exception:
        pass

    ui_dir = assets_dir / "ui"
    ui_dir.mkdir(parents=True, exist_ok=True)

    # Save crisp 2x rendered control glyphs for QSS image: urls
    glyph_specs = [
        ("check.png", "check", "#F4F6FB", 26, 1.45),
        ("chevron_down.png", "chevron_down", "#8B95A8", 24, 1.25),
        ("chevron_down_sm.png", "chevron_down", "#8B95A8", 18, 1.4),
        ("chevron_up_sm.png", "chevron_up", "#8B95A8", 18, 1.4),
    ]
    for fname, gname, col, sz, sc in glyph_specs:
        pm = QPixmap(sz, sz)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        _draw_glyph(p, gname, float(sz), col, stroke_scale=sc)
        p.end()
        pm.save(str(ui_dir / fname), "PNG")

    return ico_path
