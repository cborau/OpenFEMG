"""A single in-memory camera preview can be painted by the main and game views."""

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from app.face.metrics import Face, Markers

from .face_overlay import draw_markers, project


class Preview(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.image = QImage()
        self.stamp = None
        self.message = "Camera disabled"
        self.mirror = True
        self.markers: Markers | None = None
        self.reference: Face | None = None

    def clear(self, message):
        if self.image.isNull() and message == self.message:
            return
        self.image = QImage()
        self.stamp = self.markers = self.reference = None
        self.message = message
        self.changed.emit()

    def publish(self, stamp, frame, mirror, markers=None, reference=None):
        if (
            stamp == self.stamp
            and self.mirror == mirror
            and self.markers is markers
            and self.reference is reference
        ):
            return
        if stamp != self.stamp:
            h, w, _ = frame.shape
            image = QImage(frame.data, w, h, frame.strides[0], QImage.Format_RGB888)
            self.image = image.copy()
        self.stamp, self.mirror = stamp, mirror
        self.markers, self.reference = markers, reference
        self.message = ""
        self.changed.emit()


class CameraWidget(QWidget):
    """Letterbox the live image and paint guides after scaling for crisp dots."""

    def __init__(self, preview: Preview):
        super().__init__()
        self.preview = preview
        self.focus = ("brow", None)
        self.setMinimumSize(200, 150)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setAccessibleName("Live camera preview")
        self.preview.changed.connect(self.update)

    def set_focus(self, metric, side=None):
        if self.focus != (metric, side):
            self.focus = metric, side
            self.update()

    def paintEvent(self, event):
        view = self.preview
        painter = QPainter(self)
        try:
            painter.fillRect(self.rect(), QColor("#0a1120"))
            if view.image.isNull():
                painter.setPen(QColor("#cdd9e5"))
                painter.drawText(
                    self.rect().adjusted(12, 12, -12, -12),
                    Qt.AlignCenter | Qt.TextWordWrap,
                    view.message,
                )
                return
            image = view.image
            scale = min(self.width() / image.width(), self.height() / image.height())
            rect = QRectF(0, 0, image.width() * scale, image.height() * scale)
            rect.moveCenter(QRectF(self.rect()).center())
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.save()
            if view.mirror:
                painter.translate(self.width(), 0)
                painter.scale(-1, 1)
            painter.drawImage(rect, image)
            painter.restore()
            if view.markers:
                painter.setClipRect(rect)
                points = project(view.markers, image.width(), rect, view.mirror)
                draw_markers(painter, points, *self.focus, view.reference)
        finally:
            painter.end()
