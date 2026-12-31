"""Example extension for docs/games.md. Import it from the registry to enable it."""

from dataclasses import dataclass
from math import cos, tau

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter


@dataclass
class Lantern:
    elapsed: float = 0
    on_target: float = 0
    light: float = 0
    duration = 16.0

    @property
    def score(self):
        return int(self.on_target)

    @property
    def finished(self):
        return self.elapsed >= self.duration

    def band(self):
        center = 0.35 - 0.25 * cos(tau * self.elapsed / 8)
        return center - 0.1, center + 0.1

    def step(self, dt, level):
        if self.finished:
            return
        dt = min(dt, self.duration - self.elapsed)
        self.elapsed += dt
        self.light = level
        low, high = self.band()
        if low <= level <= high:
            self.on_target += dt


def draw_lantern(p: QPainter, game: Lantern):
    p.fillRect(QRectF(0, 0, 800, 400), QColor("#172442"))
    low, high = game.band()
    p.fillRect(QRectF(90, 340 - 280 * high, 620, 280 * (high - low)), QColor("#278471"))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffcc70"))
    p.drawEllipse(QPointF(400, 340 - 280 * game.light), 18, 24)
    p.setPen(QColor("#ffffff"))
    p.drawText(QRectF(70, 12, 660, 28), Qt.AlignCenter, "Follow the moving band")
