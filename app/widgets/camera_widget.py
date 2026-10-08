from PySide6.QtWidgets import QLabel
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtCore import Qt

class CameraWidget(QLabel):
    def __init__(self):
        super().__init__("Camera disabled")
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(400, 320)
        self.setStyleSheet("background:#16202b;color:#cdd9e5;border-radius:8px")
    def show_frame(self, frame, mirror=True):
        h,w,_ = frame.shape
        image = QImage(frame.data,w,h,frame.strides[0],QImage.Format_RGB888).copy()
        if mirror:
            image = image.mirrored(True,False)
        self.setPixmap(QPixmap.fromImage(image).scaled(self.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
