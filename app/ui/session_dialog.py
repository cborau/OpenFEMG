import csv
import shutil
import logging
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QListWidget,QPushButton,QFileDialog,QMessageBox,QLabel
import pyqtgraph as pg
from .theme import set_button_icon

class SessionDialog(QDialog):
    def __init__(self, repo, uid, parent=None):
        super().__init__(parent)
        self.repo = repo
        self.uid = uid
        self.rows = repo.sessions(uid)
        self.setWindowTitle("Previous sessions")
        self.resize(850,600)
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        for r in self.rows:
            self.list.addItem(f"{r['started']} | {r['exercise']} | {r['state']} | {r['samples']} samples")
        layout.addWidget(self.list)
        self.info = QLabel("Select a session to review its source values. Large files are downsampled for preview.")
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.plot = pg.PlotWidget()
        self.plot.setLabel("bottom","Elapsed time",units="s")
        layout.addWidget(self.plot)
        self.list.currentRowChanged.connect(self.review)
        actions = QHBoxLayout()
        self.export_button = QPushButton("Export selected session to CSV")
        set_button_icon(self.export_button,"SP_DialogSaveButton")
        self.export_button.clicked.connect(self.export)
        actions.addWidget(self.export_button)
        self.delete_button = QPushButton("Delete session")
        set_button_icon(self.delete_button,"SP_TrashIcon")
        self.delete_button.clicked.connect(self.delete_session)
        actions.addWidget(self.delete_button)
        layout.addLayout(actions)
        self.list.currentRowChanged.connect(self.update_actions)
        self.update_actions()
    def update_actions(self):
        index = self.list.currentRow()
        selected = 0 <= index < len(self.rows)
        self.export_button.setEnabled(selected)
        self.delete_button.setEnabled(selected and self.rows[index]['state'] != 'recording')
    def delete_session(self):
        index = self.list.currentRow()
        if index < 0:
            return
        row = self.rows[index]
        answer = QMessageBox.question(
            self,"Delete session?",
            f"Permanently delete this session and its local recording?\n\n"
            f"{row['exercise']}\n{row['started']}\n\n"
            "Previously exported copies will be kept.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        try:
            self.repo.delete_session(row['id'],self.uid)
        except Exception as exc:
            logging.exception("Session deletion failed")
            QMessageBox.warning(self,"Could not delete session",str(exc))
            return
        self.list.blockSignals(True)
        self.rows = self.repo.sessions(self.uid)
        self.list.clear()
        for saved in self.rows:
            self.list.addItem(f"{saved['started']} | {saved['exercise']} | {saved['state']} | {saved['samples']} samples")
        self.list.blockSignals(False)
        self.plot.clear()
        self.info.setText("Session deleted. Select another session to review." if self.rows else "No saved sessions for this profile.")
        self.update_actions()
    def review(self,index):
        if index < 0:
            return
        row = self.rows[index]
        self.info.setText(f"Notes: {row['notes']}\nMetadata: {row['metadata']}")
        try:
            path = self.repo.db.root / row['file']
            # Two passes keep memory bounded even for long RAW recordings.
            with path.open(newline="",encoding="utf-8") as f:
                count = max(0,sum(1 for _ in f)-1)
            stride = max(1,(count+9999)//10000)
            t,a,b = [],[],[]
            with path.open(newline="",encoding="utf-8") as f:
                for i,r in enumerate(csv.DictReader(f)):
                    if i % stride == 0:
                        t.append(float(r['elapsed_seconds']))
                        a.append(float(r['channel_1']) if r['channel_1'] else float('nan'))
                        b.append(float(r['channel_2']) if r['channel_2'] else float('nan'))
            self.plot.clear()
            self.plot.plot(t,a,pen="#38bdf8",connect="finite")
            self.plot.plot(t,b,pen="#fb923c",connect="finite")
        except Exception as exc:
            QMessageBox.warning(self,"Review failed",str(exc))
    def export(self):
        index = self.list.currentRow()
        if index < 0:
            return
        row = self.rows[index]
        destination,_ = QFileDialog.getSaveFileName(self,"Export CSV",row['id']+'.csv',"CSV (*.csv)")
        if destination:
            try:
                shutil.copyfile(self.repo.db.root / row['file'],destination)
            except Exception as exc:
                QMessageBox.warning(self,"Export failed",str(exc))
