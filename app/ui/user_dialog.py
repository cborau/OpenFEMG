from PySide6.QtWidgets import QComboBox, QDialog, QLabel, QLineEdit, QPushButton, QVBoxLayout

from .theme import set_button_icon


class UserDialog(QDialog):
    def __init__(self, repo, parent=None):
        super().__init__(parent)
        self.repo = repo
        self.user = None
        self.setWindowTitle("Select a profile — OpenFEMG")
        layout = QVBoxLayout(self)
        self.users = QComboBox()
        self.users.addItem("Create a new profile", None)
        for u in repo.users():
            self.users.addItem(u["name"], dict(u))
            if u["id"] == repo.setting("last_user"):
                self.users.setCurrentIndex(self.users.count() - 1)
        layout.addWidget(self.users)
        layout.addWidget(QLabel("Display name and optional notes (editable)"))
        self.name = QLineEdit()
        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Optional notes")
        layout.addWidget(self.name)
        layout.addWidget(self.notes)
        button = QPushButton("Use profile")
        set_button_icon(button, "SP_DialogApplyButton")
        button.clicked.connect(self.choose)
        layout.addWidget(button)
        self.users.currentIndexChanged.connect(self.populate)
        self.populate()

    def populate(self):
        u = self.users.currentData()
        self.name.setText(u["name"] if u else "")
        self.notes.setText(u["notes"] or "" if u else "")

    def choose(self):
        if not self.name.text().strip():
            self.name.setFocus()
            return
        u = self.users.currentData()
        uid = self.repo.save_user(
            self.name.text().strip(), self.notes.text(), u["id"] if u else None
        )
        self.repo.set_setting("last_user", uid)
        self.user = {"id": uid, "name": self.name.text().strip()}
        self.accept()
