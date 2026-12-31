"""Live, calibrated face feedback. This panel owns the optional tracker lifecycle."""

import time
from collections import deque

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.face.detector import FaceWorker
from app.face.metrics import METRICS, Geometry, Observation, update_peaks
from app.face.tracking import Tracker
from app.processing.feedback import MAX_AGE

from .face_overlay import LEFT, RIGHT


class FacePanel(QWidget):
    def __init__(self, model_path):
        super().__init__()
        self.model_path = model_path
        self.worker = None
        self.tracker = Tracker()
        self.history = deque(maxlen=400)
        self.observation: Observation | None = None
        self.peaks: Geometry = {}
        self.peaks_since = float("-inf")
        self._recording = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet("font-weight:600; color:#7dd3fc")
        self.status.setMinimumHeight(38)
        self.status.setTextFormat(Qt.PlainText)
        controls = QHBoxLayout()
        controls.addWidget(self.status, 1)
        self.calibrate = QPushButton("Capture rest · 1.5 s")
        self.calibrate.setToolTip("Face the camera with eyes comfortably open and relax the face.")
        self.calibrate.clicked.connect(self.capture_rest)
        controls.addWidget(self.calibrate)
        layout.addLayout(controls)

        grid = QGridLayout()
        grid.setVerticalSpacing(7)
        grid.setColumnStretch(0, 1)
        self.cells = []
        self.labels = []
        for column, (title, color) in enumerate(
            (
                ("Movement", "#cbd5e1"),
                ("Left", LEFT),
                ("Right", RIGHT),
                ("L − R", "#e2e8f0"),
                ("Peak L", LEFT),
                ("Peak R", RIGHT),
            )
        ):
            label = QLabel(title)
            if column:
                label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            label.setStyleSheet(f"font-weight:600;color:{color}")
            grid.addWidget(label, 0, column)
        for row, metric in enumerate(METRICS, 1):
            label = QLabel(metric.label)
            label.setToolTip(f"{metric.description} Measured in {metric.unit}.")
            self.labels.append(label)
            grid.addWidget(label, row, 0)
            cells = []
            for column, color in enumerate((LEFT, RIGHT, "#e2e8f0", LEFT, RIGHT), 1):
                cell = QLabel("—")
                cell.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                cell.setStyleSheet(f"font-size:14px;font-weight:600;color:{color}")
                cell.setMinimumWidth(51)
                if column >= 4:
                    cell.setToolTip(
                        "Highest valid signed change since reset, before game smoothing."
                    )
                grid.addWidget(cell, row, column)
                cells.append(cell)
            self.cells.append(cells)
        layout.addLayout(grid)
        note = QLabel(
            "Changes from rest in % of eye span. Lid narrowing uses % of the resting lid gap. L − R compares the same frame."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color:#a6bad2")
        actions = QHBoxLayout()
        actions.addWidget(note, 1)
        self.reset_button = QPushButton("Reset peaks")
        self.reset_button.clicked.connect(self.reset_live_peaks)
        self.reset_button.setToolTip(
            "Clear the live peaks only. Recorded peaks include the entire session."
        )
        actions.addWidget(self.reset_button)
        layout.addLayout(actions)
        self.metric_choice = QComboBox()
        self.metric_choice.addItems([f"{m.label}  ·  {m.unit}" for m in METRICS])
        focus = QHBoxLayout()
        focus.addWidget(QLabel("Show measurement"))
        focus.addWidget(self.metric_choice, 1)
        layout.addLayout(focus)
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.description.setMinimumHeight(34)
        layout.addWidget(self.description)
        self.baseline = QLabel()
        self.baseline.setWordWrap(True)
        self.baseline.setMinimumHeight(48)
        self.baseline.setStyleSheet("color:#cbd5e1")
        layout.addWidget(self.baseline)
        self.plot = pg.PlotWidget()
        self.plot.setMinimumHeight(110)
        self.plot.setLabel("bottom", "Time relative to now", units="s")
        self.plot.showGrid(x=True, y=True, alpha=0.2)
        self.plot.setXRange(-10, 0, padding=0)
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.setMenuEnabled(False)
        self.plot.hideButtons()
        self.curves = [
            self.plot.plot(pen=pg.mkPen(color, width=2), connect="finite")
            for color in (LEFT, RIGHT)
        ]
        layout.addWidget(self.plot, 1)
        self.metric_choice.currentIndexChanged.connect(self._select_metric)
        self._select_metric()
        self.reset()

    def start(self):
        if self.worker is None:
            self.worker = FaceWorker(self.model_path)
            self.status.setText("Starting face tracking…")

    def stop(self):
        if self.worker:
            self.worker.stop()
            self.worker = None
        self.reset()

    def reset(self):
        self.tracker = Tracker()
        self.observation = None
        self.reset_peaks()
        self.history.clear()
        self.status.setText("Enable the camera to track your face")
        self.calibrate.setEnabled(False)
        self._draw(0)

    def reset_live_peaks(self):
        self.reset_peaks(time.perf_counter())

    def reset_peaks(self, since=float("-inf")):
        self.peaks.clear()
        self.peaks_since = since
        self.reset_button.setEnabled(False)
        for cells in self.cells:
            for cell in cells[3:]:
                cell.setText("—")

    def capture_rest(self):
        if not self._recording and not self.tracker.calibrating:
            self.history.clear()
            self.reset_peaks()
            self.tracker.calibrate()
            self.status.setText(self.tracker.status)
            self.calibrate.setEnabled(False)
            self._draw(time.perf_counter())

    def set_recording(self, enabled):
        self._recording = enabled
        self.calibrate.setEnabled(not enabled and self.worker is not None)

    def refresh(self, now, camera_ready):
        """Consume the latest result at most once, including explicit refusals."""
        worker = self.worker
        if not worker:
            return None
        observation = worker.result()
        self.observation = None
        new = None
        if observation is not None:
            if not camera_ready or worker.error:
                observation = Observation(
                    observation.host_time, None, worker.error or "Camera unavailable"
                )
            new = self.tracker.accept(observation, now)
            if new is not None:
                self.history.append(new)
                if new.host_time >= self.peaks_since:
                    update_peaks(self.peaks, new)
            if (
                observation.face
                and now - observation.host_time <= MAX_AGE
                and (not self.tracker.reading or self.tracker.reading.movement)
            ):
                self.observation = observation
        self.tracker.expire(now)
        if not camera_ready or worker.error:
            self.tracker.reading = None
        self.status.setText(
            worker.error or (self.tracker.status if camera_ready else "Waiting for camera")
        )
        self.calibrate.setEnabled(
            not self._recording
            and not worker.error
            and camera_ready
            and not self.tracker.calibrating
        )
        self._draw(now)
        return new

    @property
    def ready(self):
        return bool(self.tracker.reading and self.tracker.reading.movement)

    @property
    def metric(self):
        return METRICS[self.metric_choice.currentIndex()]

    def _select_metric(self):
        for i, label in enumerate(self.labels):
            label.setStyleSheet(
                "color:#f8fafc;font-weight:700"
                if i == self.metric_choice.currentIndex()
                else "color:#b7c8da"
            )
        self.description.setText(self.metric.description)
        self._draw(time.perf_counter())

    def _explain(self):
        metric = self.metric
        reference = self.tracker.reference
        if not reference:
            formula = (
                "100 × (1 − gap now / gap at rest)"
                if metric.key == "closure"
                else "current value − resting value"
            )
            return f"Change = {formula}.\nCapture rest to see the calculation for each side."
        rest = reference.measurements[metric.key]
        text = f"Rest (% eye span)   L {rest.left:.2f}    R {rest.right:.2f}    L − R {rest.difference:+.2f}"
        if not self.ready or not self.observation:
            return text + "\nWaiting for a valid measurement."
        current = self.observation.face.measurements[metric.key]
        changes = self.tracker.reading.movement[metric.key]
        rows = [text]
        for name, value, base, change in zip(
            ("L", "R"), current.values(), rest.values(), changes.values(), strict=True
        ):
            if metric.key == "closure":
                calculation = f"100 × (1 − {value:.2f} / {base:.2f})"
            else:
                calculation = f"{value:.2f} − ({base:.2f})"
            rows.append(f"{name}    {calculation}  ≈  {change:+.1f} {metric.unit}")
        return "\n".join(rows)

    def _draw(self, now):
        reading = self.tracker.reading
        self.reset_button.setEnabled(bool(self.peaks))
        for metric, cells in zip(METRICS, self.cells):
            pair = reading.movement[metric.key] if self.ready else None
            values = (pair.left, pair.right, pair.difference) if pair else (None,) * 3
            peak = self.peaks.get(metric.key)
            values += peak.values() if peak else (None, None)
            for value, cell in zip(values, cells, strict=True):
                cell.setText(f"{value:+.1f}" if value is not None else "—")
        while self.history and now - self.history[0].host_time > 10:
            self.history.popleft()
        key = self.metric.key
        self.baseline.setText(self._explain())
        times, values = [], [[], []]
        for item in self.history:
            t = item.host_time - now
            if times and t - times[-1] > MAX_AGE:
                times.append(t)
                for side in values:
                    side.append(float("nan"))
            times.append(t)
            pair = item.movement[key].values() if item.movement else (float("nan"),) * 2
            for side, value in zip(values, pair):
                side.append(value)
        for curve, side in zip(self.curves, values):
            curve.setData(times, side)
