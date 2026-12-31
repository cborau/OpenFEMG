"""Shared stage and normalized input meter for the game catalog."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class Stage(QWidget):
    """Letterbox the logical stage and draw a shared, accessible control meter."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(420, 210)
        self.spec = self.play = self.level = None
        self.setAccessibleName("Game scene and live input level")

    def paintEvent(self, event):
        if self.play is None:
            return
        painter = QPainter(self)
        try:
            painter.fillRect(self.rect(), QColor("#0a1120"))
            painter.setRenderHint(QPainter.Antialiasing)
            scale = min(self.width() / 800, self.height() / 400)
            painter.translate((self.width() - 800 * scale) / 2, (self.height() - 400 * scale) / 2)
            painter.scale(scale, scale)
            painter.setClipRect(QRectF(0, 0, 800, 400))
            painter.save()
            self.spec.paint(painter, self.play.game)
            painter.restore()
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#c2071628"))
            painter.drawRoundedRect(QRectF(20, 54, 24, 292), 10, 10)
            target = self.spec.target(self.play.game)
            if target:
                low, high = target
                painter.fillRect(
                    QRectF(20, 340 - 280 * high, 24, 280 * (high - low)), QColor("#24ae81")
                )
            if self.level is not None:
                marker = int(340 - 280 * self.level)
                painter.setPen(QPen(QColor("#ffffff"), 4))
                painter.drawLine(16, marker, 48, marker)
        finally:
            painter.end()
