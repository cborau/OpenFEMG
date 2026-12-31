"""A second view of the existing feed. Games never open another camera."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.games.input import Control

from .camera_widget import CameraWidget, Preview
from .face_overlay import LEFT, RIGHT
from .face_panel import FacePanel


def linked_checkbox(name: str, original: QCheckBox) -> QCheckBox:
    check = QCheckBox(name)
    check.setChecked(original.isChecked())
    check.toggled.connect(original.setChecked)
    original.toggled.connect(check.setChecked)
    return check


class GamePreview(QWidget):
    recalibrated = Signal()

    def __init__(
        self,
        feed: Preview,
        enabled: QCheckBox,
        mirror: QCheckBox,
        markers: QCheckBox,
        face: FacePanel | None,
    ):
        super().__init__()
        self.face = face
        self.enabled = enabled
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        options = QHBoxLayout()
        self.camera = linked_checkbox("Camera", enabled)
        self.mirror = linked_checkbox("Mirror", mirror)
        self.markers = linked_checkbox("Tracking markers", markers)
        options.addWidget(self.camera)
        options.addWidget(self.mirror)
        options.addWidget(self.markers)
        options.addStretch()
        self.markers.setVisible(face is not None)
        layout.addLayout(options)
        self.view = CameraWidget(feed)
        layout.addWidget(self.view, 1)
        bottom = QHBoxLayout()
        self.legend = QLabel()
        self.legend.setWordWrap(True)
        bottom.addWidget(self.legend, 1)
        self.capture = QPushButton("Capture rest")
        self.capture.setToolTip(
            "Relax with eyes comfortably open for 1.5 seconds. This resets the face reference and the round."
        )
        self.capture.clicked.connect(self.capture_rest)
        self.capture.setVisible(face is not None)
        bottom.addWidget(self.capture)
        layout.addLayout(bottom)

    def capture_rest(self):
        if self.face and self.face.calibrate.isEnabled():
            self.face.capture_rest()
            self.recalibrated.emit()

    def refresh(self, control: Control, active: bool):
        on = self.enabled.isChecked()
        self.camera.setEnabled(self.enabled.isEnabled() and (not active or not self.face))
        self.mirror.setEnabled(on)
        self.markers.setEnabled(on)
        if self.face:
            self.view.set_focus(control.metric, control.side)
            ready = self.face.tracker.reference is not None
            self.capture.setEnabled(not active and self.face.calibrate.isEnabled())
            self.capture.setText("Recapture rest" if ready else "Capture rest")
            if self.capture.property("calibrated") != ready:
                self.capture.setStyleSheet(
                    ""
                    if ready
                    else "QPushButton:enabled{background:#1d4ed8;color:white;font-weight:600}"
                )
                self.capture.setProperty("calibrated", ready)
            if not on:
                text = "Turn on Camera above to play."
            elif not ready:
                text = "Relax and keep your eyes comfortably open."
            elif self.markers.isChecked():
                text = (
                    f'<b style="color:{LEFT}">L &nbsp; Your left</b> &nbsp; '
                    f'<b style="color:{RIGHT}">R &nbsp; Your right</b><br>'
                    "White ticks mark rest."
                )
            else:
                text = "Markers hidden. Tracking is still active."
        else:
            text = "Mirror only. The selected EMG channel controls the game."
        self.legend.setText(text)
