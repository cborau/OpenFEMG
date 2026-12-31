import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from app.processing.feedback import PeakHold, recent_average

from .activity_bar import ActivityBar


class EMGPanel(QWidget):
    def __init__(self, title, color):
        super().__init__()
        self.setAccessibleName(f"{title} EMG display")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.peak = PeakHold()
        settings = QFormLayout()
        # The main window places these controls inside the side's assignment box.
        self.limits_widget = QWidget(self)
        limits_container = QVBoxLayout(self.limits_widget)
        limits_container.setContentsMargins(0, 0, 0, 0)
        limits = QHBoxLayout()
        self.y_min = QDoubleSpinBox()
        self.y_max = QDoubleSpinBox()
        for field in (self.y_min, self.y_max):
            field.setRange(-1_000_000, 1_000_000)
            field.setDecimals(1)
            field.setKeyboardTracking(False)
        self.y_max.setValue(1023)
        limits.addWidget(self.y_min)
        limits.addWidget(QLabel("to"))
        limits.addWidget(self.y_max)
        limits_container.addLayout(limits)
        self.average_count = QSpinBox()
        self.average_count.setRange(1, 2000)
        self.average_count.setValue(10)
        self.average_count.setSuffix(" samples")
        self.average_count.setToolTip(
            "Average the latest N incoming samples for the bar and current value.\n"
            "1 = no smoothing. Plots, peak hold, and recordings remain unsmoothed."
        )
        settings.addRow("Bar average", self.average_count)
        layout.addLayout(settings)
        self.range_error = QLabel("Minimum must be below maximum")
        self.range_error.setStyleSheet("color:#f87171")
        self.range_error.hide()
        self.range_error.setWordWrap(True)
        limits_container.addWidget(self.range_error)
        feedback_row = QHBoxLayout()
        feedback_row.setSpacing(6)
        self.value = QLabel("—")
        self.value.setStyleSheet("font-size:18px;font-weight:bold")
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.value.setToolTip("Current activity using the selected bar average.")
        feedback_row.addWidget(self.value)
        self.bar = ActivityBar()
        self.bar.setMinimumWidth(80)
        feedback_row.addWidget(self.bar, 1)
        self.peak_label = QLabel("Peak: —")
        self.peak_label.setStyleSheet("color:#ff4d64;font-weight:bold")
        self.peak_label.setToolTip(
            "Highest individual sample since reset, after display baseline and scale.\n"
            "Reset also occurs on a new recording, source, profile, or channel/display transform."
        )
        feedback_row.addWidget(self.peak_label)
        self.reset_button = QPushButton()
        self.reset_button.setToolTip("Reset peak")
        self.reset_button.setAccessibleName("Reset peak")
        self.reset_button.setFixedWidth(32)
        self.reset_button.setStyleSheet("padding:5px")
        self.reset_button.setIcon(self.style().standardIcon(QStyle.SP_BrowserReload))
        self.reset_button.clicked.connect(self.reset_peak)
        feedback_row.addWidget(self.reset_button)
        layout.addLayout(feedback_row)
        self.plot = pg.PlotWidget()
        self.plot.setLabel("bottom", "Time relative to now", units="s")
        self.plot.setLabel("left", "ADC / display units")
        self.plot.showGrid(x=True, y=True, alpha=0.2)
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.setMenuEnabled(False)
        self.plot.hideButtons()
        self.curve = self.plot.plot(pen=pg.mkPen(color, width=2), connect="finite")
        layout.addWidget(self.plot, 1)
        self.y_min.valueChanged.connect(self.apply_limits)
        self.y_max.valueChanged.connect(self.apply_limits)
        self.apply_limits()

    def apply_limits(self):
        minimum, maximum = self.y_min.value(), self.y_max.value()
        valid = minimum < maximum
        self.range_error.setVisible(not valid)
        if valid:
            # Reserve numeric space from the configured range, never the live text.
            # This keeps both ends of the bar stationary as readings gain digits.
            digits = max(4, len(str(int(max(abs(minimum), abs(maximum))))))
            for label, prefix in ((self.value, ""), (self.peak_label, "Peak: ")):
                label.ensurePolished()
                metrics = label.fontMetrics()
                widest_digit = max("0123456789", key=metrics.horizontalAdvance)
                template = prefix + "-" + widest_digit * digits + "." + widest_digit
                label.setFixedWidth(metrics.horizontalAdvance(template) + 2)
            self.plot.disableAutoRange()
            self.plot.setYRange(minimum, maximum, padding=0)
            self.bar.setRange(minimum, maximum)

    def reset_peak(self):
        self.peak.reset()
        self.peak_label.setText("Peak: —")
        self.bar.setPeak(None)

    def display_settings(self):
        return {
            "y_min": self.bar.minimum,
            "y_max": self.bar.maximum,
            "bar_average_samples": self.average_count.value(),
            "peak_mode": "unsmoothed maximum",
        }

    def update_data(self, t, values, timestamps, live=True):
        # Feedback uses every available sample. Only curve rendering is downsampled.
        stride = max(1, (len(values) + 1999) // 2000)
        self.curve.setData(t[::stride], values[::stride])
        self.plot.setXRange(-10, 0, padding=0)
        current = recent_average(values, self.average_count.value(), t) if live else None
        self.value.setText(f"{current:.1f}" if current is not None else "—")
        self.bar.setValue(current if current is not None else self.bar.minimum)
        peak = self.peak.update(timestamps, values)
        self.peak_label.setText(f"Peak: {peak:.1f}" if peak is not None else "Peak: —")
        self.bar.setPeak(peak)
        return current
