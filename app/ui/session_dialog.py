"""Review local sessions, export the original CSV and compare repeat exercises."""

import json
import logging
import math
import shutil
from pathlib import Path

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.data.session_files import preview
from app.face.metrics import METRICS

from .theme import set_button_icon


class SessionDialog(QDialog):
    def __init__(self, repo, uid, parent=None):
        super().__init__(parent)
        self.repo, self.uid = repo, uid
        self.setWindowTitle("Sessions and export")
        self.resize(min(1080, self.screen().availableGeometry().width() - 40), 640)
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setMaximumHeight(155)
        layout.addWidget(self.list)
        options = QHBoxLayout()
        self.metric_choice = QComboBox()
        self.metric_choice.addItems([f"{m.label}  ·  {m.unit}" for m in METRICS])
        options.addWidget(self.metric_choice)
        self.related = QComboBox()
        self.related.addItem("Single plot")
        for item in METRICS:
            self.related.addItem(f"Also show {item.label.lower()}", item.key)
        options.addWidget(self.related)
        self.info = QLabel()
        self.info.setTextFormat(Qt.PlainText)
        self.info.setWordWrap(True)
        options.addWidget(self.info, 1)
        layout.addLayout(options)

        self.tabs = QTabWidget()
        self.plot = pg.PlotWidget()
        self.plot.setLabel("bottom", "Elapsed time", units="s")
        plots = QWidget()
        plots_layout = QVBoxLayout(plots)
        plots_layout.setContentsMargins(0, 0, 0, 0)
        plots_layout.addWidget(self.plot)
        self.second = pg.PlotWidget()
        self.second.setLabel("bottom", "Elapsed time", units="s")
        self.second.setXLink(self.plot)
        plots_layout.addWidget(self.second)
        self.tabs.addTab(plots, "Time series")
        comparisons = QWidget()
        comparison_layout = QVBoxLayout(comparisons)
        explanation = QLabel(
            "Means and peaks use valid frames only. Left and right peaks may occur at different times. "
            "Peak |L − R| is the largest simultaneous difference. Earlier sessions without peaks show a dash."
        )
        explanation.setWordWrap(True)
        comparison_layout.addWidget(explanation)
        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            [
                "Started (UTC)",
                "Valid /\ntotal",
                "Rest L / R\n(% span)",
                "Mean\nleft",
                "Mean\nright",
                "Mean\n|L − R|",
                "Peak\nleft",
                "Peak\nright",
                "Peak\n|L − R|",
            ]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setMinimumSectionSize(59)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        comparison_layout.addWidget(self.table)
        self.tabs.addTab(comparisons, "Compare exercise")
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.tabs.addTab(self.details, "Notes and settings")
        layout.addWidget(self.tabs, 1)
        actions = QHBoxLayout()
        self.export_button = QPushButton("Export selected CSV")
        set_button_icon(self.export_button, "SP_DialogSaveButton")
        self.export_button.clicked.connect(self.export)
        actions.addWidget(self.export_button)
        self.delete_button = QPushButton("Delete session")
        set_button_icon(self.delete_button, "SP_TrashIcon")
        self.delete_button.clicked.connect(self.delete_session)
        actions.addWidget(self.delete_button)
        layout.addLayout(actions)
        self.list.currentRowChanged.connect(self.review)
        self.metric_choice.currentIndexChanged.connect(lambda: self.review(self.list.currentRow()))
        self.related.currentIndexChanged.connect(lambda: self.review(self.list.currentRow()))
        self.reload()

    def reload(self):
        self.list.blockSignals(True)
        self.rows = self.repo.sessions(self.uid)
        self.metadata = [json.loads(row["metadata"] or "{}") for row in self.rows]
        self.list.clear()
        for row, meta in zip(self.rows, self.metadata):
            source = meta.get("source", "EMG")
            self.list.addItem(
                f"{row['started'][:19]} UTC   ·   {source}   ·   {row['exercise']}   ·   "
                f"{row['state']}   ·   {row['samples']} samples"
            )
        self.list.blockSignals(False)
        self.review(-1)

    def review(self, index):
        self.plot.clear()
        self.second.clear()
        self.second.hide()
        self.table.setRowCount(0)
        self.details.clear()
        selected = 0 <= index < len(self.rows)
        face = selected and self.metadata[index].get("schema") == "face-v1"
        self.metric_choice.setVisible(face)
        self.related.setVisible(face)
        self.tabs.setTabEnabled(1, face)
        if not face and self.tabs.currentIndex() == 1:
            self.tabs.setCurrentIndex(0)
        available = selected and self.rows[index]["state"] != "recording"
        self.export_button.setEnabled(available)
        self.delete_button.setEnabled(available)
        if not selected:
            self.info.setText(
                "Select a session to review." if self.rows else "No sessions for this profile."
            )
            return
        row, meta = self.rows[index], self.metadata[index]
        self.details.setPlainText(
            f"{row['notes'] or ''}\n\n" + json.dumps(meta, indent=2, ensure_ascii=False)
        )
        if not available:
            self.info.setText("Stop recording before opening this session.")
            return
        key = None
        if face:
            metric = METRICS[self.metric_choice.currentIndex()]
            key = metric.key
            self.plot.setLabel("left", metric.label, units=metric.unit)
            self._compare(row["exercise"], key)
            peaks = meta.get("summary", {}).get("maxima", {}).get(key)
            self.info.setText(
                f"Peak left {peaks['left']:+.2f} (blue)   ·   right {peaks['right']:+.2f} (orange)"
                if peaks
                else "Blue · left     Orange · right     Gaps mark unavailable measurements."
            )
        else:
            self.plot.setLabel("left", "Source units")
            self.info.setText(
                "Blue · channel 1     Orange · channel 2     See settings for the original side assignments."
            )
        try:
            path = self.repo.recording_path(row["id"], self.uid)
            t, a, b = preview(path, key)
            self._plot_pair(self.plot, t, a, b)
            extra = self.related.currentData()
            if face and extra and extra != key:
                secondary = METRICS[self.related.currentIndex() - 1]
                self.second.setLabel("left", secondary.label, units=secondary.unit)
                self.second.show()
                self._plot_pair(self.second, *preview(path, extra))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            self.info.setText(f"Could not read recording. {exc}")

    @staticmethod
    def _plot_pair(plot, t, a, b):
        plot.plot(t, a, pen="#38bdf8", connect="finite")
        plot.plot(t, b, pen="#fb923c", connect="finite")
        valid = [v for v in a + b if math.isfinite(v)]
        lower, upper = (min(valid), max(valid)) if valid else (0, 0)
        margin = max(1.0, (upper - lower) * 0.05)
        plot.setYRange(lower - margin, upper + margin, padding=0)
        if t:
            plot.setXRange(0, max(0.1, t[-1]), padding=0.02)

    def _compare(self, exercise, key):
        for row, meta in zip(self.rows, self.metadata):
            if (
                row["exercise"] != exercise
                or row["state"] != "saved"
                or meta.get("schema") != "face-v1"
            ):
                continue
            summary = meta.get("summary", {})
            values = summary.get("means", {}).get(key)
            if not values:
                continue
            i = self.table.rowCount()
            self.table.insertRow(i)
            rest = meta.get("reference", {}).get("measurements", {}).get(key)
            peaks = summary.get("maxima", {}).get(key, {})
            cells = (
                row["started"][:19].replace("T", " "),
                f"{summary['valid']} / {row['samples']}",
                f"{rest['left']:.2f} / {rest['right']:.2f}" if rest else "—",
                *(f"{values[k]:.2f}" for k in ("left", "right", "absolute_gap")),
                *(
                    f"{peaks[k]:.2f}" if k in peaks else "—"
                    for k in ("left", "right", "absolute_gap")
                ),
            )
            for j, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignCenter if j < 3 else Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(i, j, item)

    def export(self):
        index = self.list.currentRow()
        if index < 0:
            return
        sid = self.rows[index]["id"]
        destination, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", sid + ".csv", "CSV (*.csv)"
        )
        if not destination:
            return
        try:
            target = Path(destination).resolve()
            if target.is_relative_to(self.repo.db.root.resolve()):
                raise ValueError("Choose a destination outside the application data directory.")
            shutil.copyfile(self.repo.recording_path(sid, self.uid), target)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Export failed", str(exc))

    def delete_session(self):
        index = self.list.currentRow()
        if index < 0:
            return
        row = self.rows[index]
        answer = QMessageBox.question(
            self,
            "Delete session?",
            f"Permanently delete the selected session and its local recording?\n\n"
            f"{row['started']}\n\nPreviously exported copies will be kept.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.repo.delete_session(row["id"], self.uid)
        except Exception as exc:
            logging.getLogger(__name__).exception("Session deletion failed")
            QMessageBox.warning(self, "Could not delete session", str(exc))
            return
        self.reload()
