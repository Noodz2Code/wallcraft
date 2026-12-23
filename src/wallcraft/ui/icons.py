"""A small drawn icon set (one stroke weight, 20×20 grid), and badges painted over thumbnails.

Drawn instead of font glyphs, which render in whatever symbol font each system happens to have.
Colours are read from the current style tokens at paint time, so icons follow light/dark switches
without rebuilding.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QIconEngine, QPainter, QPainterPath, QPen, QPixmap

from .style import color


def _star_path(cx: float, cy: float, outer: float, inner: float) -> QPainterPath:
    path = QPainterPath()
    for i in range(10):
        r = outer if i % 2 == 0 else inner
        a = math.radians(-90 + i * 36)
        pt = QPointF(cx + r * math.cos(a), cy + r * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    return path


def paint_icon(p: QPainter, rect: QRectF, name: str, color: QColor, fill: QColor | None = None) -> None:
    """Draw icon ``name`` into ``rect`` (any size; geometry is defined on a 20×20 grid)."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(rect.x(), rect.y())
    p.scale(rect.width() / 20, rect.height() / 20)
    pen = QPen(color, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    lines = {
        "close": ((6, 6, 14, 14), (14, 6, 6, 14)),
        "plus": ((10, 5, 10, 15), (5, 10, 15, 10)),
    }
    polylines = {
        "chevron-left": ((12, 5), (7, 10), (12, 15)),
        "chevron-right": ((8, 5), (13, 10), (8, 15)),
    }
    if name in lines:
        for x1, y1, x2, y2 in lines[name]:
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    elif name in polylines:
        path = QPainterPath()
        pts = polylines[name]
        path.moveTo(QPointF(*pts[0]))
        for pt in pts[1:]:
            path.lineTo(QPointF(*pt))
        p.drawPath(path)
    elif name == "refresh":
        # Open circle (gap at the upper right) with an arrowhead on its leading end.
        ring = QRectF(4.5, 4.5, 11, 11)
        arc = QPainterPath()
        arc.arcMoveTo(ring, 40)
        arc.arcTo(ring, 40, 290)
        p.drawPath(arc)
        head = QPainterPath()
        head.moveTo(QPointF(15.6, 3.6))
        head.lineTo(QPointF(14.4, 7.3))
        head.lineTo(QPointF(10.7, 6.2))
        p.drawPath(head)
    elif name == "star":
        if fill is not None:
            p.setPen(QPen(fill, 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(fill)
        p.drawPath(_star_path(10, 10.6, 7.2, 3.1))
    p.restore()


class _IconEngine(QIconEngine):
    def __init__(self, name: str, role: str, on_fill: str | None) -> None:
        super().__init__()
        self._name = name
        self._role = role
        self._on_fill = on_fill

    def paint(self, painter: QPainter, rect: QRect, mode: QIcon.Mode, state: QIcon.State) -> None:
        if mode == QIcon.Mode.Disabled:
            c = color("muted")
            c.setAlphaF(0.6)
        else:
            c = color(self._role)
        fill = None
        if self._on_fill and state == QIcon.State.On and mode != QIcon.Mode.Disabled:
            c = fill = color(self._on_fill)
        paint_icon(painter, QRectF(rect), self._name, c, fill)

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QPixmap:
        pix = QPixmap(size)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        self.paint(p, QRect(0, 0, size.width(), size.height()), mode, state)
        p.end()
        return pix

    def clone(self) -> QIconEngine:
        return _IconEngine(self._name, self._role, self._on_fill)


def icon(name: str, role: str = "text", on_fill: str | None = None) -> QIcon:
    """Themed icon: ``close``, ``plus``, ``chevron-left``, ``chevron-right``, ``refresh`` or ``star``.

    ``role`` is the colour token for the stroke; ``on_fill`` fills the shape in that token
    when a checkable button is checked (e.g. a filled star for favourites).
    """
    return QIcon(_IconEngine(name, role, on_fill))


def draw_badge(painter: QPainter, x: float, y: float, text: str, bg: QColor, fg: QColor) -> float:
    """Pill-shaped label (file type, IN USE) painted over a thumbnail. Returns the x after it."""
    fm = painter.fontMetrics()
    w = fm.horizontalAdvance(text) + 12
    h = fm.height() + 4
    rect = QRectF(x, y, w, h)
    path = QPainterPath()
    path.addRoundedRect(rect, h / 2, h / 2)
    painter.fillPath(path, bg)
    painter.setPen(fg)
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
    return x + w + 6
