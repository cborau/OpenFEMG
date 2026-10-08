import pyqtgraph as pg
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
from .activity_bar import ActivityBar

class EMGPanel(QWidget):
    def __init__(self, title, color):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(title))
        self.value = QLabel("No samples")
        self.value.setStyleSheet("font-size:24px;font-weight:bold")
        layout.addWidget(self.value)
        self.bar = ActivityBar()
        layout.addWidget(self.bar)
        self.plot = pg.PlotWidget()
        self.plot.setLabel("bottom","Time relative to now",units="s")
        self.plot.setLabel("left","ADC / display units")
        self.plot.showGrid(x=True,y=True,alpha=.2)
        self.curve = self.plot.plot(pen=pg.mkPen(color,width=2), connect="finite")
        layout.addWidget(self.plot)
    def update_data(self,t,values):
        self.curve.setData(t,values)
        self.plot.setXRange(-10,0,padding=0)
        import math
        valid = [v for v in values[-1:] if math.isfinite(v)]
        self.value.setText(f"{valid[0]:.1f}" if valid else "No samples")
        self.bar.setValue(round(max(0,min(1023,valid[0]))) if valid else 0)
