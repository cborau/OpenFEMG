import time
import logging
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,
    QComboBox,QLineEdit,QPushButton,QLabel,QCheckBox,QDoubleSpinBox,QMessageBox,QGroupBox)
from app.acquisition.manager import AcquisitionManager
from app.acquisition.simulator import Simulator
from app.acquisition.ble_emg import BLESource
from app.camera.camera_manager import CameraManager
from app.widgets.camera_widget import CameraWidget
from app.widgets.emg_plot import EMGPanel
from app.data.recording import Recorder
from app.processing.filters import DisplayProcessor
from .user_dialog import UserDialog
from .session_dialog import SessionDialog
from .theme import set_button_icon

class MainWindow(QMainWindow):
    def __init__(self, repo, user, source="simulator", camera=True):
        super().__init__()
        self.repo,self.user = repo,user
        self.acquisition = AcquisitionManager()
        self.camera = CameraManager()
        self.recorder = None
        self.sid = None
        self.stopping_source = False
        self.setWindowTitle("OpenFEMG — facial EMG biofeedback")
        self.resize(1400,850)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.profile = QPushButton(user['name'])
        self.profile.clicked.connect(self.change_user)
        controls.addWidget(self.profile)
        self.source = QComboBox()
        self.source.addItems(["Simulator","BLE HC-05"])
        self.source.setCurrentIndex(1 if source == "ble" else 0)
        controls.addWidget(self.source)
        self.protocol = QComboBox()
        self.protocol.addItems(["1 sensor (512)","2 sensors (512,430)","2 sensors + time (1.250,512,430)"])
        self.protocol.setToolTip(
            "Arduino message format — each message ends with a newline.\n"
            "1 sensor: channel 1 only, e.g. 512\n"
            "2 sensors: channel 1, channel 2, e.g. 512,430\n"
            "2 sensors + time: seconds, channel 1, channel 2, e.g. 1.250,512,430\n"
            "Match your Arduino firmware. The simulator does not use this setting.")
        controls.addWidget(self.protocol)
        self.connect_button = QPushButton("Connect / reconnect")
        self.connect_button.clicked.connect(self.connect_source)
        controls.addWidget(self.connect_button)
        self.stop_source_button = QPushButton("Stop search")
        set_button_icon(self.stop_source_button,"SP_MediaStop")
        self.stop_source_button.setToolTip("Stop Bluetooth discovery and automatic retries; disconnect if connected.")
        self.stop_source_button.clicked.connect(self.stop_source)
        controls.addWidget(self.stop_source_button)
        self.status = QLabel("Disconnected")
        controls.addWidget(self.status,1)
        self.history = QPushButton("Previous sessions / export")
        self.history.clicked.connect(lambda: SessionDialog(repo,self.user['id'],self).exec())
        controls.addWidget(self.history)
        form = QHBoxLayout()
        layout.addLayout(form)
        self.exercise = QComboBox()
        self.exercise.setEditable(True)
        self.exercise.addItems(repo.exercises())
        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Session notes (optional)")
        self.signal = QComboBox()
        self.signal.addItems(["ENV","RAW","RECT","Other"])
        self.signal.setEditable(True)
        form.addWidget(QLabel("Exercise / facial region"))
        form.addWidget(self.exercise,2)
        form.addWidget(QLabel("Hardware output"))
        form.addWidget(self.signal)
        form.addWidget(self.notes,2)
        self.display = QComboBox()
        self.display.addItems(["Lines + activity bars","Lines","Activity bars"])
        form.addWidget(self.display)
        center = QHBoxLayout()
        layout.addLayout(center,1)
        self.panels = [EMGPanel("LEFT", "#38bdf8"),EMGPanel("RIGHT", "#fb923c")]
        self.channels = []
        self.metadata_controls = []
        for side in range(2):
            column = QVBoxLayout()
            group = QGroupBox("Left assignment" if side == 0 else "Right assignment")
            fields = QFormLayout(group)
            channel = QComboBox()
            channel.addItems(["Channel 1","Channel 2","Disabled"])
            channel.setCurrentIndex(side)
            role = QComboBox()
            role.addItems(["Unspecified","Affected","Unaffected"])
            location = QLineEdit()
            location.setPlaceholderText("Anatomical location")
            baseline = QDoubleSpinBox()
            baseline.setRange(-100000,100000)
            scale = QDoubleSpinBox()
            scale.setDecimals(3)
            scale.setRange(.001,1000)
            scale.setValue(1)
            fields.addRow("Sensor",channel)
            fields.addRow("Role",role)
            fields.addRow("Location",location)
            fields.addRow("Display baseline",baseline)
            fields.addRow("Display scale",scale)
            fields.addRow("Y / bar limits",self.panels[side].limits_widget)
            column.addWidget(group)
            column.addWidget(self.panels[side],1)
            self.channels.append((channel,role,location,baseline,scale))
            channel.currentIndexChanged.connect(self.panels[side].reset_peak)
            baseline.valueChanged.connect(self.panels[side].reset_peak)
            scale.valueChanged.connect(self.panels[side].reset_peak)
            self.metadata_controls.extend([channel,role,location,baseline,scale])
            center.addLayout(column,1)
            if side == 0:
                camera_layout = QVBoxLayout()
                self.camera_enabled = QCheckBox("Camera")
                self.camera_enabled.setChecked(camera)
                self.mirror = QCheckBox("Mirror")
                self.mirror.setChecked(repo.setting("mirror","true") == "true")
                options = QHBoxLayout()
                options.addWidget(self.camera_enabled)
                options.addWidget(self.mirror)
                camera_layout.addLayout(options)
                self.camera_widget = CameraWidget()
                camera_layout.addWidget(self.camera_widget,1)
                center.addLayout(camera_layout,3)
        footer = QHBoxLayout()
        layout.addLayout(footer)
        self.record_button = QPushButton("Start recording")
        self.record_button.clicked.connect(self.start_recording)
        self.stop_button = QPushButton("Stop recording / save session")
        self.stop_button.clicked.connect(self.stop_recording)
        self.stop_button.setEnabled(False)
        footer.addWidget(self.record_button)
        footer.addWidget(self.stop_button)
        self.record_status = QLabel("Preview only — nothing is being recorded")
        footer.addWidget(self.record_status,1)
        self.camera_enabled.toggled.connect(self.toggle_camera)
        self.mirror.toggled.connect(lambda value: repo.set_setting("mirror",str(value).lower()))
        self.display.currentIndexChanged.connect(self.display_changed)
        self.source.currentIndexChanged.connect(self.source_changed)
        self.protocol.currentIndexChanged.connect(self.connect_source)
        for button, icon in [(self.profile,"SP_FileDialogInfoView"),
                             (self.connect_button,"SP_BrowserReload"),
                             (self.history,"SP_DirOpenIcon"),
                             (self.record_button,"SP_MediaPlay"),
                             (self.stop_button,"SP_DialogSaveButton")]:
            set_button_icon(button,icon)
        self.update_source_controls()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(40)
        if camera:
            self.camera.start()
        self.connect_source()
    def display_changed(self):
        for panel in self.panels:
            panel.plot.setVisible(self.display.currentIndex() != 2)
            panel.bar.setVisible(self.display.currentIndex() != 1)
    def toggle_camera(self,enabled):
        if enabled:
            self.camera.start()
        else:
            self.camera.stop()
            self.camera_widget.clear()
            self.camera_widget.setText("Camera disabled")
    def change_user(self):
        dialog = UserDialog(self.repo,self)
        if dialog.exec():
            self.user = dialog.user
            self.profile.setText(self.user['name'])
            for panel in self.panels:
                panel.reset_peak()
    def connect_source(self):
        if self.stopping_source:
            return
        try:
            mode = ["single","dual","timestamped"][self.protocol.currentIndex()]
            self.acquisition.start(Simulator() if self.source.currentIndex() == 0 else BLESource(mode))
            for panel in self.panels:
                panel.reset_peak()
        except Exception as exc:
            logging.exception("Source switch failed")
            QMessageBox.warning(self,"Source error",str(exc))
    def source_changed(self):
        self.update_source_controls()
        self.connect_source()
    def update_source_controls(self):
        available = self.recorder is None and not self.stopping_source
        self.protocol.setEnabled(available and self.source.currentIndex() == 1)
        self.source.setEnabled(available)
        self.connect_button.setEnabled(available)
        self.stop_source_button.setEnabled(available and self.source.currentIndex() == 1)
    def stop_source(self):
        self.stopping_source = True
        self.acquisition.request_stop()
        self.update_source_controls()
        self.status.setText("BLE: stopping…")
    def update_connection_status(self):
        if self.stopping_source:
            if self.acquisition.thread and self.acquisition.thread.is_alive():
                text = "BLE: stopping…"
            else:
                self.stopping_source = False
                self.acquisition.status = "BLE: search stopped"
                self.update_source_controls()
                text = self.acquisition.status
        else:
            text = self.acquisition.status
        lower = text.lower()
        if "not found" in lower or "error" in lower or "disconnected" in lower:
            color = "#f87171"
        elif "found;" in lower or "connected" in lower:
            color = "#4ade80"
        elif "scanning" in lower or "stopping" in lower:
            color = "#facc15"
        else:
            color = "#94a3b8"
        self.status.setText(text)
        self.status.setStyleSheet(f"color:{color};font-weight:600")
        running = bool(self.acquisition.thread and self.acquisition.thread.is_alive())
        self.stop_source_button.setEnabled(running and not self.stopping_source and self.recorder is None
                                          and self.source.currentIndex() == 1)
        self.stop_source_button.setText("Disconnect" if lower.startswith("ble:") and "connected" in lower and "disconnected" not in lower else "Stop search")
    def freeze_metadata(self,recording):
        for widget in self.metadata_controls + [self.profile,self.source,self.protocol,self.connect_button,
                                                 self.exercise,self.notes,self.signal]:
            widget.setEnabled(not recording)
        self.record_button.setEnabled(not recording)
        self.stop_button.setEnabled(recording)
        self.update_source_controls()
    def start_recording(self):
        if not self.exercise.currentText().strip():
            QMessageBox.warning(self,"Exercise required","Enter an exercise or facial region.")
            return
        metadata = {"source":self.source.currentText(),"protocol":self.protocol.currentText() if self.source.currentIndex() else "Not applicable (simulator)",
                    "hardware_signal":self.signal.currentText(),"display_processor":"baseline and scale",
                    "channels":[],"time_basis":"host perf_counter seconds; UTC session start stored separately"}
        for side,(channel,role,location,baseline,scale) in zip(["left","right"],self.channels):
            metadata['channels'].append(dict(side=side,channel=channel.currentText(),role=role.currentText(),
                location=location.text(),baseline=baseline.value(),scale=scale.value()))
        metadata['initial_display_settings'] = [panel.display_settings() for panel in self.panels]
        sid = None
        try:
            sid,path = self.repo.begin_session(self.user['id'],self.exercise.currentText().strip(),self.notes.text(),metadata)
            recorder = Recorder(path)
            with self.acquisition.lock:
                self.recorder,self.sid = recorder,sid
                self.acquisition.consumer = recorder.accept
            self.freeze_metadata(True)
            for panel in self.panels:
                panel.reset_peak()
        except Exception as exc:
            if sid:
                self.repo.finish(sid,0,"error")
            logging.exception("Recording start failed")
            QMessageBox.warning(self,"Recording error",str(exc))
    def stop_recording(self):
        if not self.recorder:
            return
        with self.acquisition.lock:
            self.acquisition.consumer = None
        recorder = self.recorder
        recorder.stop()
        self.repo.finish(self.sid,recorder.count,"error" if recorder.error else "saved")
        self.recorder = None
        self.freeze_metadata(False)
        self.record_status.setText(f"Saved {recorder.count} samples. Browse previous sessions to review or export.")
        if recorder.error:
            QMessageBox.warning(self,"Incomplete recording",recorder.error)
    def refresh(self):
        now = time.perf_counter()
        self.update_connection_status()
        samples = [s for s in self.acquisition.snapshot() if now-s.host_time <= 10]
        # Keep full-resolution samples for feedback; each panel downsamples only its curve.
        for panel,(channel,role,location,baseline,scale) in zip(self.panels,self.channels):
            processor = DisplayProcessor(baseline.value(),scale.value())
            index = channel.currentIndex()
            values = [processor.process(s.channel_1 if index == 0 else s.channel_2 if index == 1 else None) for s in samples]
            panel.update_data([s.host_time-now for s in samples],
                              [float('nan') if v is None else v for v in values],
                              [s.host_time for s in samples])
        if self.recorder:
            self.record_status.setText(f"RECORDING • {self.recorder.count} samples • {now-self.recorder.origin:.1f} s")
            if self.recorder.error:
                self.stop_recording()
        if self.camera_enabled.isChecked():
            frame = self.camera.frame
            if frame is not None:
                self.camera_widget.show_frame(frame,self.mirror.isChecked())
            else:
                self.camera_widget.setText(self.camera.error or "Waiting for camera")
    def closeEvent(self,event):
        try:
            self.stop_recording()
            self.acquisition.stop()
            self.camera.stop()
            self.repo.db.connection.close()
        except Exception as exc:
            logging.exception("Shutdown failed")
            QMessageBox.warning(self,"Shutdown error",str(exc))
            event.ignore()
            return
        event.accept()
