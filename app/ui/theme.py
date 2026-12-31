"""Shared application palette and native Qt action icons."""

from pathlib import Path

import pyqtgraph as pg
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPalette
from PySide6.QtWidgets import QStyle


def apply_theme(app):
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 9))
    palette = QPalette()
    colors = {
        "Window": "#111827",
        "WindowText": "#e5edf7",
        "Base": "#172232",
        "AlternateBase": "#1e293b",
        "Text": "#e5edf7",
        "Button": "#253247",
        "ButtonText": "#e5edf7",
        "Highlight": "#2563eb",
        "HighlightedText": "#ffffff",
        "ToolTipBase": "#253247",
        "ToolTipText": "#e5edf7",
        "PlaceholderText": "#94a3b8",
        "Link": "#38bdf8",
    }
    for role, color in colors.items():
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(color))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        palette.setColor(QPalette.Disabled, role, QColor("#64748b"))
    app.setPalette(palette)
    app.setStyleSheet("""
        QGroupBox { border: 1px solid #334155; border-radius: 8px;
                    margin-top: 12px; padding: 12px 5px 5px; }
        QGroupBox::title { subcontrol-origin: margin; left: 10px; }
        QPushButton { padding: 7px 10px; border-radius: 5px;
                      border: 1px solid #475569; background: #253247; }
        QPushButton:hover { background: #334766; border-color: #60a5fa; }
        QPushButton:pressed { background: #172232; }
        QPushButton:disabled { color: #64748b; border-color: #293549; background: #1a2434; }
        QComboBox, QLineEdit, QDoubleSpinBox { padding: 4px; }
        QToolTip { border: 1px solid #475569; padding: 6px; }
    """)
    pg.setConfigOptions(background="#101b2b", foreground="#aebed2")
    app.setWindowIcon(QIcon(str(Path(__file__).parents[1] / "assets" / "openfemg.svg")))


def set_button_icon(button, name):
    icon = button.style().standardIcon(getattr(QStyle.StandardPixmap, name))
    if name in ("SP_MediaPlay", "SP_MediaStop"):
        pixmap = icon.pixmap(24, 24)
        painter = QPainter(pixmap)
        painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), QColor("#4ade80" if name == "SP_MediaPlay" else "#f87171"))
        painter.end()
        icon = QIcon(pixmap)
    button.setIcon(icon)
