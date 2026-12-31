"""Show the full display range with a muted gradient above the current reading."""

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget


class ActivityBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.value = 0
        self.minimum = 0
        self.maximum = 1023
        self.peak = None
        self.setMinimumHeight(42)
        self.setToolTip(
            "White: averaged activity. Red: highest unsmoothed sample since reset.\n"
            "Markers outside the selected range are clipped to the bar ends."
        )

    def sizeHint(self):
        return QSize(220, 42)

    def setValue(self, value):
        self.value = value
        self.update()

    def setRange(self, minimum, maximum):
        if minimum >= maximum:
            raise ValueError("Minimum must be below maximum")
        self.minimum, self.maximum = minimum, maximum
        self.update()

    def setPeak(self, value):
        self.peak = value
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(2, 3, self.width() - 4, 19)
        gradient = QLinearGradient(rect.topLeft(), rect.topRight())
        for position, color in [
            (0, "#2455ff"),
            (0.25, "#00d5ff"),
            (0.5, "#28e884"),
            (0.75, "#ffe33b"),
            (1, "#f43f43"),
        ]:
            gradient.setColorAt(position, QColor(color))
        painter.setPen(Qt.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, 4, 4)

        def position(value):
            fraction = (value - self.minimum) / (self.maximum - self.minimum)
            return rect.left() + rect.width() * max(0, min(1, fraction))

        x = position(self.value)
        painter.fillRect(
            QRectF(x, rect.top(), rect.right() - x, rect.height()), QColor(15, 23, 42, 165)
        )
        painter.setPen(QPen(QColor("#f8fafc"), 2))
        painter.drawLine(int(x), 1, int(x), 25)
        if self.peak is not None:
            peak_x = int(position(self.peak))
            painter.setPen(QPen(QColor("#111827"), 5))
            painter.drawLine(peak_x, 0, peak_x, 25)
            painter.setPen(QPen(QColor("#ff4d64"), 3))
            painter.drawLine(peak_x, 0, peak_x, 25)
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(2, 25, self.width() - 4, 16), Qt.AlignLeft, f"{self.minimum:g}")
        painter.drawText(QRectF(2, 25, self.width() - 4, 16), Qt.AlignRight, f"{self.maximum:g}")
