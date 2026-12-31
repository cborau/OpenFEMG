"""One side's assignment, display transform and game signal."""

from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from app.games.input import Level
from app.processing.filters import DisplayProcessor

from .emg_plot import EMGPanel


class EMGSide(QWidget):
    def __init__(self, side, color, index):
        super().__init__()
        self.side = side
        self.level = None
        self.panel = EMGPanel(side.upper(), color)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        group = QGroupBox(f"{side.title()} assignment")
        fields = QFormLayout(group)
        self.channel = QComboBox()
        self.channel.addItems(["Channel 1", "Channel 2", "Disabled"])
        self.channel.setCurrentIndex(index)
        self.role = QComboBox()
        self.role.addItems(["Unspecified", "Affected", "Unaffected"])
        self.location = QLineEdit()
        self.location.setPlaceholderText("Anatomical location")
        self.baseline = QDoubleSpinBox()
        self.baseline.setRange(-100000, 100000)
        self.scale = QDoubleSpinBox()
        self.scale.setDecimals(3)
        self.scale.setRange(0.001, 1000)
        self.scale.setValue(1)
        fields.addRow("Sensor", self.channel)
        fields.addRow("Role", self.role)
        fields.addRow("Location", self.location)
        fields.addRow("Display baseline", self.baseline)
        fields.addRow("Display scale", self.scale)
        fields.addRow("Y / bar limits", self.panel.limits_widget)
        layout.addWidget(group)
        layout.addWidget(self.panel, 1)
        self.channel.currentIndexChanged.connect(self.reset)
        self.baseline.valueChanged.connect(self.reset)
        self.scale.valueChanged.connect(self.reset)

    def reset(self):
        self.panel.reset_peak()
        self.level = None

    def clear_profile(self):
        self.location.clear()
        self.role.setCurrentIndex(0)
        self.channel.setCurrentIndex(0 if self.side == "left" else 1)
        self.baseline.setValue(0)
        self.scale.setValue(1)
        self.reset()

    def set_recording(self, enabled):
        for widget in (self.channel, self.role, self.location, self.baseline, self.scale):
            widget.setEnabled(not enabled)

    def metadata(self):
        return {
            "side": self.side,
            "channel": self.channel.currentText(),
            "role": self.role.currentText(),
            "location": self.location.text(),
            "baseline": self.baseline.value(),
            "scale": self.scale.value(),
        }

    def refresh(self, samples, times, relative, live=True):
        processor = DisplayProcessor(self.baseline.value(), self.scale.value())
        index = self.channel.currentIndex()
        attribute = ("channel_1", "channel_2")[index] if index < 2 else None
        values = []
        for sample in samples:
            value = processor.process(getattr(sample, attribute) if attribute else None)
            values.append(float("nan") if value is None else value)
        current = self.panel.update_data(relative, values, times, live)
        self.level = Level(current, times[-1]) if current is not None else None
