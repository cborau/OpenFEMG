"""Compose independent EMG and webcam modes, sharing profiles, games and recording."""

import logging
import sqlite3
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.acquisition.ble_emg import DEVICE_NAME, BLESource
from app.acquisition.manager import AcquisitionManager
from app.acquisition.simulator import Simulator
from app.camera.camera_manager import CameraManager
from app.data.database import EXERCISES
from app.data.recording import Recorder
from app.face.model import DEFAULT_MODEL, SHA256
from app.games.input import emg_controls, face_controls
from app.processing.feedback import MAX_AGE
from app.widgets.camera_widget import CameraWidget, Preview
from app.widgets.emg_side import EMGSide
from app.widgets.face_overlay import LEFT, RIGHT
from app.widgets.face_panel import FacePanel
from app.widgets.game_preview import GamePreview

from .game_dialog import GameDialog
from .session_dialog import SessionDialog
from .theme import set_button_icon
from .user_dialog import UserDialog


class MainWindow(QMainWindow):
    def __init__(
        self,
        repo,
        user,
        source="simulator",
        camera=True,
        ble_name=DEVICE_NAME,
        model_path=DEFAULT_MODEL,
    ):
        super().__init__()
        self.repo, self.user = repo, user
        self.acquisition = AcquisitionManager()
        self.camera = CameraManager()
        self.ble_name = ble_name
        self.recorder = None
        self.sid = None
        self.stopping_source = False
        self.restart_source = False
        self.camera_pending = False
        self.last_frame = 0.0
        self.setWindowTitle("OpenFEMG — facial biofeedback")
        screen = self.screen().availableGeometry()
        self.resize(min(1400, screen.width() - 40), min(850, screen.height() - 75))
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.addLayout(self._toolbar(source))
        layout.addLayout(self._session_fields())
        center = QHBoxLayout()
        layout.addLayout(center, 1)
        self.sides = (EMGSide("left", "#38bdf8", 0), EMGSide("right", "#fb923c", 1))
        center.addWidget(self.sides[0], 1)
        camera_layout = QVBoxLayout()
        self.camera_enabled = QCheckBox("Camera")
        self.camera_enabled.setChecked(camera)
        self.mirror = QCheckBox("Mirror preview")
        self.mirror.setChecked(repo.setting("mirror", "true") == "true")
        self.markers = QCheckBox("Tracking markers")
        self.markers.setChecked(repo.setting("markers", "true") == "true")
        self.markers.setToolTip(
            "Show the points used for each measurement. This changes the preview only."
        )
        options = QHBoxLayout()
        options.addWidget(self.camera_enabled)
        options.addWidget(self.mirror)
        options.addWidget(self.markers)
        options.addStretch(1)
        camera_layout.addLayout(options)
        self.preview = Preview()
        self.camera_widget = CameraWidget(self.preview)
        camera_layout.addWidget(self.camera_widget, 1)
        self.legend = QLabel(
            f'<b style="color:{LEFT}">L &nbsp; Your left</b> &nbsp;&nbsp; '
            f'<b style="color:{RIGHT}">R &nbsp; Your right</b> &nbsp;&nbsp; '
            "Dashed line = eye span (100%) &nbsp; · &nbsp; White ticks = rest"
        )
        self.legend.setWordWrap(True)
        camera_layout.addWidget(self.legend)
        center.addLayout(camera_layout, 3)
        center.addWidget(self.sides[1], 1)
        self.face = FacePanel(model_path)
        center.addWidget(self.face, 2)
        layout.addLayout(self._footer())
        self.camera_enabled.toggled.connect(self.toggle_camera)
        self.mirror.toggled.connect(lambda value: repo.set_setting("mirror", str(value).lower()))
        self.markers.toggled.connect(lambda value: repo.set_setting("markers", str(value).lower()))
        self.markers.toggled.connect(self.update_marker_controls)
        self.face.metric_choice.currentIndexChanged.connect(self.update_focus)
        self.display.currentIndexChanged.connect(self.display_changed)
        self.source.currentIndexChanged.connect(self.source_changed)
        self.protocol.currentIndexChanged.connect(self.connect_source)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(40)
        self.toggle_camera(camera)
        self.source_changed()

    def _toolbar(self, source):
        controls = QHBoxLayout()
        self.profile = QPushButton(self.user["name"])
        self.profile.setMaximumWidth(185)
        self.profile.clicked.connect(self.change_user)
        controls.addWidget(self.profile)
        controls.addWidget(QLabel("Mode"))
        self.source = QComboBox()
        for label, key in (
            ("EMG · simulator", "simulator"),
            ("EMG · BLE", "ble"),
            ("Face tracking", "face"),
        ):
            self.source.addItem(label, key)
        self.source.setCurrentIndex(self.source.findData(source))
        controls.addWidget(self.source)
        self.protocol = QComboBox()
        self.protocol.addItems(
            ["1 sensor (512)", "2 sensors (512,430)", "2 sensors + time (1.250,512,430)"]
        )
        self.protocol.setToolTip(
            "Match the newline-terminated Arduino message. Examples\n"
            "1 sensor sends 512\n2 sensors send 512,430\n"
            "2 sensors + time sends seconds first, e.g. 1.250,512,430"
        )
        controls.addWidget(self.protocol)
        self.connect_button = QPushButton("Reconnect")
        self.connect_button.clicked.connect(self.connect_source)
        controls.addWidget(self.connect_button)
        self.stop_source_button = QPushButton("Stop search")
        self.stop_source_button.clicked.connect(self.stop_source)
        controls.addWidget(self.stop_source_button)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setMinimumWidth(128)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        controls.addWidget(self.status, 1)
        self.games = QPushButton("Games")
        self.games.clicked.connect(self.open_games)
        controls.addWidget(self.games)
        self.history = QPushButton("Sessions / export")
        self.history.clicked.connect(self.open_history)
        controls.addWidget(self.history)
        for button, icon in [
            (self.profile, "SP_FileDialogInfoView"),
            (self.games, "SP_MediaPlay"),
            (self.connect_button, "SP_BrowserReload"),
            (self.stop_source_button, "SP_MediaStop"),
            (self.history, "SP_DirOpenIcon"),
        ]:
            set_button_icon(button, icon)
        return controls

    def _session_fields(self):
        form = QHBoxLayout()
        self.exercise = QComboBox()
        self.exercise.setEditable(True)
        self.exercise.addItems(self.repo.exercises(self.user["id"]))
        self.exercise.setCurrentText(EXERCISES[0])
        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Session notes (optional)")
        self.signal_label = QLabel("Hardware output")
        self.signal = QComboBox()
        self.signal.addItems(["ENV", "RAW", "RECT", "Other"])
        self.signal.setEditable(True)
        self.signal.setToolTip(
            "Describes the physical output. This label cannot change firmware or wiring."
        )
        form.addWidget(QLabel("Exercise"))
        form.addWidget(self.exercise, 2)
        form.addWidget(self.signal_label)
        form.addWidget(self.signal)
        form.addWidget(self.notes, 2)
        self.display = QComboBox()
        self.display.addItems(["Lines + activity bars", "Lines", "Activity bars"])
        form.addWidget(self.display)
        return form

    def _footer(self):
        footer = QHBoxLayout()
        self.record_button = QPushButton("Start recording")
        self.record_button.clicked.connect(self.start_recording)
        self.stop_button = QPushButton("Stop recording / save session")
        self.stop_button.clicked.connect(self.stop_recording)
        self.stop_button.setEnabled(False)
        set_button_icon(self.record_button, "SP_MediaPlay")
        set_button_icon(self.stop_button, "SP_DialogSaveButton")
        footer.addWidget(self.record_button)
        footer.addWidget(self.stop_button)
        self.record_status = QLabel()
        self.record_status.setWordWrap(True)
        footer.addWidget(self.record_status, 1)
        return footer

    @property
    def face_mode(self):
        return self.source.currentData() == "face"

    def display_changed(self):
        for side in self.sides:
            side.panel.plot.setVisible(self.display.currentIndex() != 2)
            side.panel.bar.setVisible(self.display.currentIndex() != 1)

    def toggle_camera(self, enabled):
        self.last_frame = 0
        self.mirror.setEnabled(enabled)
        self.update_marker_controls()
        if enabled:
            self.camera_pending = not self.camera.start()
            if self.face_mode:
                self.face.start()
        else:
            self.camera_pending = False
            self.face.stop()
            self.camera.stop()
            self.preview.clear("Camera disabled")

    def update_marker_controls(self):
        self.markers.setVisible(self.face_mode)
        self.markers.setEnabled(self.camera_enabled.isChecked())
        self.legend.setVisible(
            self.face_mode and self.camera_enabled.isChecked() and self.markers.isChecked()
        )

    def update_focus(self):
        self.camera_widget.set_focus(self.face.metric.key)

    def change_user(self):
        dialog = UserDialog(self.repo, self)
        if not dialog.exec():
            return
        self.user = dialog.user
        self.profile.setText(self.user["name"])
        self.notes.clear()
        self.exercise.clear()
        self.exercise.addItems(self.repo.exercises(self.user["id"]))
        self.exercise.setCurrentText(EXERCISES[0])
        self.signal.setCurrentIndex(0)
        self.record_status.setText("Preview only")
        for side in self.sides:
            side.clear_profile()
        with self.acquisition.lock:
            self.acquisition.samples.clear()
        # Do not reuse the previous profile's rest capture or pending inference.
        self.face.stop()
        if self.camera_enabled.isChecked():
            self.preview.clear("Waiting for camera")
        if self.face_mode and self.camera_enabled.isChecked():
            self.face.start()

    def open_games(self):
        if self.face_mode:
            controls = face_controls(lambda: self.face.tracker.reading)
        else:
            limits = [(s.panel.bar.minimum, s.panel.bar.maximum) for s in self.sides]
            controls = emg_controls(lambda i: self.sides[i].level, limits)
        camera = None
        if self.face_mode or self.camera_enabled.isChecked():
            camera = GamePreview(
                self.preview,
                self.camera_enabled,
                self.mirror,
                self.markers,
                self.face if self.face_mode else None,
            )
        dialog = GameDialog(
            controls,
            self.source.currentText(),
            self,
            lambda: bool(self.recorder),
            camera=camera,
            unavailable=self.game_problem,
            simulated=self.source.currentData() == "simulator",
        )
        dialog.exec()
        dialog.deleteLater()

    def game_problem(self, index):
        """Report the source's actual refusal and the next step while setup is open."""
        if self.face_mode:
            if not self.camera_enabled.isChecked():
                return "Turn on Camera, then choose Capture rest."
            if self.face.worker and self.face.worker.error:
                return self.face.worker.error
            if self.camera.error:
                return self.camera.error
            tracker = self.face.tracker
            if tracker.calibrating:
                return f"Capturing rest · {tracker.status}"
            if not tracker.reference:
                if tracker.calibration_error:
                    return f"{tracker.calibration_error}. Choose Capture rest again."
                if self.face.observation:
                    return (
                        "Relax your face, keep your eyes comfortably open and click Capture rest."
                    )
                return f"{tracker.status}. Face the camera, then choose Capture rest."
            if tracker.status in ("Tracking", "Calibrated"):
                return "Waiting for a fresh camera measurement."
            if tracker.status == "No face detected":
                return "No face detected. Centre your whole face in the camera."
            return tracker.status
        side = self.sides[index]
        if side.channel.currentIndex() == 2:
            return f"{side.side.title()} EMG is disabled. Choose the other side or exit to assign a channel."
        if self.source.currentData() == "ble":
            if self.acquisition.status != "BLE: connected":
                return self.acquisition.status + ". Check the device or exit to reconnect."
            if self.protocol.currentIndex() == 0 and side.channel.currentIndex() == 1:
                return "One-sensor mode has no channel 2. Choose the side assigned to channel 1."
        return "Waiting for a fresh EMG signal. Check the sensor assignment and message format."

    def open_history(self):
        dialog = SessionDialog(self.repo, self.user["id"], self)
        dialog.exec()
        dialog.deleteLater()

    def source_changed(self):
        face = self.face_mode
        self.update_marker_controls()
        self.last_frame = 0
        for widget in (
            *self.sides,
            self.signal,
            self.signal_label,
            self.display,
            self.protocol,
            self.connect_button,
        ):
            widget.setVisible(not face)
        self.stop_source_button.setVisible(self.source.currentData() == "ble")
        self.face.setVisible(face)
        if face and self.camera_enabled.isChecked():
            self.face.start()
        elif not face:
            self.face.stop()
        self.record_status.setText("Preview only · nothing is being recorded")
        self.connect_source()

    def connect_source(self):
        # Poll cancellation to avoid blocking Qt on a pending Bluetooth scan.
        self.restart_source = not self.face_mode
        if self.acquisition.thread:
            self.stopping_source = True
            self.acquisition.request_stop()
        elif self.restart_source:
            self._start_emg()
        self.update_source_controls()

    def _start_emg(self):
        self.restart_source = False
        mode = ["single", "dual", "timestamped"][self.protocol.currentIndex()]
        source = (
            Simulator()
            if self.source.currentData() == "simulator"
            else BLESource(mode, name=self.ble_name)
        )
        self.acquisition.start(source)
        for side in self.sides:
            side.reset()

    def update_source_controls(self):
        available = self.recorder is None and not self.stopping_source
        self.protocol.setEnabled(available and self.source.currentData() == "ble")
        self.source.setEnabled(available)
        self.connect_button.setEnabled(available)
        self.stop_source_button.setEnabled(available and self.source.currentData() == "ble")
        self.record_button.setEnabled(available and self._ready())
        # Calibration and troubleshooting are also available inside the game window.
        self.games.setEnabled(not self.stopping_source)

    def stop_source(self):
        self.restart_source = False
        self.stopping_source = True
        self.acquisition.request_stop()
        self.update_source_controls()

    def _ready(self):
        if self.face_mode:
            return self.face.ready
        if self.source.currentData() == "simulator":
            return True
        return (
            self.acquisition.status == "BLE: connected"
            and bool(self.acquisition.samples)
            and time.perf_counter() - self.acquisition.samples[-1].host_time <= MAX_AGE
        )

    def update_connection_status(self):
        if self.stopping_source and not self.acquisition.thread.is_alive():
            self.acquisition.stop()
            self.stopping_source = False
            self.acquisition.samples.clear()
            if self.restart_source:
                self._start_emg()
            else:
                self.acquisition.status = "BLE: search stopped"
        self.update_source_controls()
        if self.face_mode:
            text = "Camera only · no EMG or video saved"
        else:
            text = "Stopping…" if self.stopping_source else self.acquisition.status
        lower = text.lower()
        if any(s in lower for s in ("not found", "error", "disconnected", "multiple")):
            color = "#f87171"
        elif "found" in lower or "connected" in lower:
            color = "#4ade80"
        elif "scanning" in lower or "stopping" in lower:
            color = "#facc15"
        else:
            color = "#94a3b8"
        if text != self.status.text():
            self.status.setText(text)
            self.status.setStyleSheet(f"color:{color};font-weight:600")
        running = bool(self.acquisition.thread and self.acquisition.thread.is_alive())
        self.stop_source_button.setEnabled(
            running
            and not self.stopping_source
            and self.recorder is None
            and self.source.currentData() == "ble"
        )
        self.stop_source_button.setText("Disconnect" if text == "BLE: connected" else "Stop search")

    def freeze_metadata(self, recording):
        for widget in (self.profile, self.exercise, self.notes, self.signal, self.history):
            widget.setEnabled(not recording)
        for side in self.sides:
            side.set_recording(recording)
        self.face.set_recording(recording)
        self.camera_enabled.setEnabled(not (recording and self.face_mode))
        self.stop_button.setEnabled(recording)
        self.update_source_controls()

    def _metadata(self):
        if self.face_mode:
            return {**self.face.tracker.metadata(), "model_sha256": SHA256}
        return {
            "source": self.source.currentText(),
            "protocol": self.protocol.currentText()
            if self.source.currentData() == "ble"
            else "Simulator",
            "hardware_signal": self.signal.currentText(),
            "display_processor": "baseline and scale",
            "channels": [s.metadata() for s in self.sides],
            "initial_display_settings": [s.panel.display_settings() for s in self.sides],
            "time_basis": "host perf_counter seconds, UTC session start stored separately",
        }

    def start_recording(self):
        if self.recorder or self.stopping_source or not self._ready():
            return
        exercise = self.exercise.currentText().strip()
        if not exercise:
            QMessageBox.warning(self, "Exercise required", "Enter an exercise or facial region.")
            return
        sid = None
        try:
            sid, path = self.repo.begin_session(
                self.user["id"], exercise, self.notes.text(), self._metadata()
            )
            recorder = Recorder(path, face=self.face_mode)
        except Exception as exc:
            if sid:
                self.repo.finish(sid, 0, "error")
            logging.getLogger(__name__).exception("Recording start failed")
            QMessageBox.warning(self, "Recording error", str(exc))
            return
        self.recorder, self.sid = recorder, sid
        if not self.face_mode:
            with self.acquisition.lock:
                self.acquisition.consumer = recorder.accept
        self.freeze_metadata(True)
        if self.face_mode:
            self.face.reset_peaks(recorder.origin)
        for side in self.sides:
            side.reset()

    def stop_recording(self):
        recorder = self.recorder
        if not recorder:
            return
        with self.acquisition.lock:
            self.acquisition.consumer = None
        recorder.stop()
        summary = recorder.summary.result() if recorder.summary is not None else None
        if summary is not None and not summary["valid"] and not recorder.error:
            recorder.error = "No valid face readings were recorded."
        try:
            self.repo.finish(
                self.sid, recorder.count, "error" if recorder.error else "saved", summary
            )
        except sqlite3.Error:
            logging.getLogger(__name__).exception("Could not finalize session metadata")
            recorder.error = (
                "Could not update session history. Check local storage before recording again."
            )
        self.recorder = self.sid = None
        self.freeze_metadata(False)
        if recorder.error:
            self.record_status.setText("Incomplete recording · check session history")
            QMessageBox.warning(self, "Incomplete recording", recorder.error)
        else:
            self.record_status.setText(
                f"Saved {recorder.count} samples · open Sessions to review or export"
            )

    def _update_camera(self, now):
        if not self.camera_enabled.isChecked():
            return
        if self.camera_pending:
            self.camera_pending = not self.camera.start()
        latest = self.camera.latest
        fresh = latest is not None and now - latest[0] <= MAX_AGE
        if not fresh:
            self.preview.clear(self.camera.error or "Waiting for camera")
        elif latest[0] != self.last_frame:
            self.last_frame, rgb = latest
            if self.face_mode and self.face.worker:
                self.face.worker.submit(self.last_frame, rgb)
        if self.face_mode:
            reading = self.face.refresh(now, fresh)
            if reading and self.recorder:
                self.recorder.accept(reading)
            if self.recorder and self.face.worker.error:
                self.recorder.error = "Face tracking stopped. Check the model and application log."
            if self.recorder and self.camera.thread and not self.camera.thread.is_alive():
                self.recorder.error = "Camera disconnected. Re-enable the camera before recording."
        if fresh:
            observation = (
                self.face.observation if self.face_mode and self.markers.isChecked() else None
            )
            if observation and observation.markers:
                # The newest camera frame may already be ahead of inference.
                image = self.face.worker.image_for(observation)
                if image is not None:
                    self.preview.publish(
                        observation.host_time,
                        image,
                        self.mirror.isChecked(),
                        observation.markers,
                        self.face.tracker.reference,
                    )
                    return
            self.preview.publish(*latest, self.mirror.isChecked())

    def refresh(self):
        now = time.perf_counter()
        self._update_camera(now)
        self.update_connection_status()
        if not self.face_mode:
            samples = [s for s in self.acquisition.snapshot() if now - s.host_time <= 10]
            times = [s.host_time for s in samples]
            relative = [t - now for t in times]
            live = (
                not self.stopping_source
                and self._ready()
                and bool(relative)
                and relative[-1] >= -MAX_AGE
            )
            for side in self.sides:
                side.refresh(samples, times, relative, live)
        if self.recorder:
            self.record_status.setText(
                f"RECORDING · {self.recorder.count} samples · {now - self.recorder.origin:.1f} s"
            )
            if self.recorder.error:
                self.stop_recording()

    def closeEvent(self, event):
        self.timer.stop()
        try:
            self.stop_recording()
            self.camera.stop()
            self.preview.clear("Camera disabled")
            self.face.stop()
            self.acquisition.stop()
            self.repo.db.connection.close()
        except Exception as exc:
            logging.getLogger(__name__).exception("Shutdown failed")
            QMessageBox.warning(self, "Shutdown error", str(exc))
            self.timer.start()
            event.ignore()
            return
        event.accept()
