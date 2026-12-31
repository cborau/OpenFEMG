"""Original vector artwork for the built-in games on an 800 × 400 logical stage."""

from math import cos, sin, tau

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF

from .garden import Garden
from .glider import Glider


def _sky(p, top, bottom):
    gradient = QLinearGradient(0, 0, 0, 400)
    gradient.setColorAt(0, QColor(top))
    gradient.setColorAt(1, QColor(bottom))
    p.fillRect(QRectF(0, 0, 800, 400), gradient)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#adffffff"))
    for i in range(35):
        radius = (i % 3 + 1) * 0.52
        p.drawEllipse(QPointF((73 * i + 3) % 800, (37 * i + 17) % 210), radius, radius)
    p.setBrush(QColor("#28ffeead"))
    p.drawEllipse(QPointF(676, 84), 51, 51)
    p.setBrush(QColor("#fff2c4"))
    p.drawEllipse(QPointF(676, 84), 34, 34)


def _hill(p, y, offset, color):
    path = QPainterPath(QPointF(0, 400))
    path.lineTo(0, y)
    path.cubicTo(180, y - offset, 260, y + offset, 420, y)
    path.cubicTo(660, y - offset, 650, y + offset, 800, y - 15)
    path.lineTo(800, 400)
    p.fillPath(path, QColor(color))


def _caption(p, text):
    p.setPen(QColor("#f8fafc"))
    font = QFont(p.font())
    font.setPixelSize(18)
    font.setBold(True)
    p.setFont(font)
    p.drawText(QRectF(24, 10, 750, 28), Qt.AlignLeft | Qt.AlignVCenter, text)


def _polygon(p, color, *points):
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))


def draw_glider(p: QPainter, game: Glider):
    _sky(p, "#142449", "#4a9eb2")
    _hill(p, 338, 95, "#365c81")
    _hill(p, 373, -73, "#20375b")
    left = 154
    y = 340 - 280 * game.height
    if not game.finished:
        # Draw the exact scoring window around the ring center.
        x = left + (1 - game.phase) * 590
        goal = 340 - 280 * game.targets[game.index]
        radius = 280 * game.tolerance
        p.setPen(QPen(QColor("#85d0eb"), 1.5, Qt.DashLine))
        p.drawLine(QPointF(left, goal), QPointF(x, goal))
        p.setBrush(QColor("#33ffd253"))
        p.setPen(QPen(QColor("#ffe387"), 7))
        p.drawEllipse(QPointF(x, goal), 21, radius)
        p.setPen(QPen(QColor("#fff8cb"), 2))
        p.drawEllipse(QPointF(x, goal), 18, radius - 3)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#b1dbff"))
    for i in range(5):
        p.drawEllipse(
            QPointF(left - 53 - 16 * i, y + sin(i + game.phase * 5) * 4), 3 - i * 0.4, 3 - i * 0.4
        )
    p.save()
    p.translate(left, y)
    _polygon(p, "#effaff", (-44, -19), (44, 0), (-35, 14), (-21, 0))
    _polygon(p, "#97cbff", (-21, 0), (44, 0), (-15, 20))
    _polygon(p, "#3981bc", (-21, 0), (-15, 20), (-10, 6), (44, 0))
    p.restore()
    done = f"{game.index} of {len(game.targets)} rings"
    if game.finished:
        message = "Flight complete"
    elif game.phase < 0.28 and game.last_hit is not None:
        message = "Through the ring!" if game.last_hit else "Next ring ahead"
    else:
        message = "Lift to rise  ·  relax to glide down"
    _caption(p, f"{message}     /     {done}")


def _flower(p, x, base, growth):
    y = base - 30 - 102 * growth
    p.setPen(QPen(QColor("#76ddad"), 6))
    p.drawLine(QPointF(x, base), QPointF(x, y))
    p.setPen(Qt.NoPen)
    for sign in (-1, 1):
        p.save()
        p.translate(x, base - 10 - 10 * growth)
        p.rotate(sign * 32)
        p.setBrush(QColor("#52b998"))
        p.drawEllipse(QPointF(-sign * 17, 0), 20, 8)
        p.restore()
    p.setBrush(QColor("#ffd58c" if growth >= 1 else "#9be9c8"))
    radius = 4 + 10 * growth
    for i in range(8):
        p.drawEllipse(
            QPointF(x + 1.5 * radius * cos(tau * i / 8), y + 1.5 * radius * sin(tau * i / 8)),
            radius,
            radius,
        )
    p.setBrush(QColor("#ff9767"))
    p.drawEllipse(QPointF(x, y), radius, radius)


def draw_garden(p: QPainter, game: Garden):
    _sky(p, "#142d49", "#31877e")
    _hill(p, 280, 86, "#246163")
    _hill(p, 323, -73, "#164959")
    _hill(p, 355, 41, "#0c353e")
    for i in range(game.flowers):
        growth = 1.0 if i < game.score else 0
        if i == game.score:
            growth = 0.68 + 0.32 * game.progress if game.releasing else game.progress * 0.68
        _flower(p, 150 + 162 * i, 341, growth)
    if game.finished:
        _caption(p, "Garden complete")
    else:
        _caption(p, "Relax into the lower band" if game.releasing else "Stay inside the green band")
    p.setBrush(QColor("#143244"))
    p.drawRoundedRect(QRectF(150, 66, 424, 14), 7, 7)
    p.setBrush(QColor("#7ce7bc"))
    p.drawRoundedRect(QRectF(150, 66, 424 * game.progress, 14), 7, 7)
