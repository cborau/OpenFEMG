"""Fixed ADC color scale: the unfilled range remains visible as a muted gradient."""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget


class ActivityBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.value = 0
        self.setMinimumHeight(42)
        self.setToolTip("Activity in ADC / display units, 0–1023. The marker shows the current level.")

    def sizeHint(self):
        return QSize(220, 42)

    def setValue(self, value):
        self.value = max(0, min(1023, value))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(2, 3, self.width()-4, 19)
        gradient = QLinearGradient(rect.topLeft(), rect.topRight())
        for position, color in [(0,"#2455ff"),(.25,"#00d5ff"),(.5,"#28e884"),
                                (.75,"#ffe33b"),(1,"#f43f43")]:
            gradient.setColorAt(position,QColor(color))
        painter.setPen(Qt.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect,4,4)
        x = rect.left() + rect.width()*self.value/1023
        painter.fillRect(QRectF(x,rect.top(),rect.right()-x,rect.height()),QColor(15,23,42,165))
        painter.setPen(QPen(QColor("#f8fafc"),2))
        painter.drawLine(int(x),1,int(x),25)
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(2,25,self.width()-4,16),Qt.AlignLeft,"0")
        painter.drawText(QRectF(2,25,self.width()-4,16),Qt.AlignRight,"1023")
