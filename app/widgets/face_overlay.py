"""Render only the landmarks measured by the tracker, in preview coordinates."""

from math import hypot

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from app.face.metrics import SIDE_NAMES, SIDES, Face, Markers

LEFT = "#38bdf8"
RIGHT = "#fb923c"
INK = QColor(7, 18, 30, 210)
WHITE = QColor("#f8fafc")


def project(markers: Markers, image_width: int, rect: QRectF, mirror: bool) -> dict[int, QPointF]:
    """The preview is scaled uniformly within rect. Mirror the display, never the data."""
    scale = rect.width() / image_width
    return {
        i: QPointF(rect.left() + (image_width - x if mirror else x) * scale, rect.top() + y * scale)
        for i, (x, y) in markers.items()
    }


def draw_markers(
    painter: QPainter,
    points: dict[int, QPointF],
    metric: str,
    side: str | None,
    reference: Face | None,
):
    """Show the current measurement axis and a short white tick at calibrated rest."""
    eye = points[263] - points[33]
    span = hypot(eye.x(), eye.y())
    if not span:
        return
    across = eye / span
    down = QPointF(-across.y(), across.x()) * (1 if across.x() > 0 else -1)
    midpoint = (points[263] + points[33]) / 2
    radius = min(3.6, max(2.2, span / 60))

    def line(a, b, color, width=1.6, style=Qt.SolidLine):
        painter.setPen(QPen(INK, width + 1.8))
        painter.drawLine(a, b)
        painter.setPen(QPen(color, width, style))
        painter.drawLine(a, b)

    def dot(p, color, size):
        painter.setBrush(color)
        painter.setPen(QPen(INK, 1.2))
        painter.drawEllipse(p, size, size)

    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    line(points[33], points[263], WHITE, 1.1, Qt.DashLine)
    for i in (33, 263, 2):
        dot(points[i], WHITE, radius)
    dot(midpoint, WHITE, 1.9)
    for name, sign, color, indices in zip(SIDE_NAMES, (1, -1), (LEFT, RIGHT), SIDES, strict=True):
        brows, lids, nose, mouth = indices
        outward = across * sign
        focus = side is None or side == name
        ink = QColor(color)
        active = set()

        def ruler(start, end, direction, ink=ink, name=name):
            line(start, end, ink, 2.0)
            if reference is not None:
                rest = getattr(reference.measurements[metric], name)
                tick = start + direction * (rest * span / 100)
                offset = QPointF(-direction.y(), direction.x()) * (radius + 3.5)
                line(tick - offset, tick + offset, WHITE, 1.7)

        if focus and metric == "brow":
            center = sum((points[i] for i in brows), QPointF()) / len(brows)
            base = midpoint + across * QPointF.dotProduct(center - midpoint, across)
            ruler(base, center, -down)
            active.update(brows)
        elif focus and metric == "closure":
            for upper, lower in lids:
                a, b = points[upper], points[lower]
                line(a, a + down * QPointF.dotProduct(b - a, down), ink)
                active.update((upper, lower))
            # The stored reference is the mean aperture, not three separate gaps.
            top = sum((points[a] for a, _ in lids), QPointF()) / len(lids)
            bottom = sum((points[b] for _, b in lids), QPointF()) / len(lids)
            ruler(top, top + down * max(0, QPointF.dotProduct(bottom - top, down)), down)
        elif focus and metric in ("nose", "spread"):
            i, origin = (nose, points[2]) if metric == "nose" else (mouth, midpoint)
            start = origin + down * QPointF.dotProduct(points[i] - origin, down)
            ruler(start, points[i], outward)
            active.add(i)
        elif focus and metric == "smile":
            start = midpoint + across * QPointF.dotProduct(points[mouth] - midpoint, across)
            ruler(start, points[mouth], -down)
            active.add(mouth)

        other = QColor(ink)
        other.setAlpha(185 if focus else 110)
        all_points = {*brows, nose, mouth, *(i for pair in lids for i in pair)}
        for i in all_points - active:
            dot(points[i], other, radius * 0.78)
        for i in active:
            dot(points[i], ink, radius * 1.15)

        # Letters stay readable in both mirror settings and on monochrome displays.
        center = midpoint + outward * (span / 2 + 14)
        painter.setPen(Qt.NoPen)
        painter.setBrush(INK)
        painter.drawEllipse(center, 9.5, 9.5)
        font = painter.font()
        font.setPixelSize(12)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(ink)
        painter.drawText(
            QRectF(center.x() - 10, center.y() - 10, 20, 20), Qt.AlignCenter, name[0].upper()
        )
    painter.restore()
