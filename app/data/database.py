import os
import sqlite3
from pathlib import Path

EXERCISES = [
    "Eyebrow elevation / frontalis",
    "Frowning / glabellar",
    "Nose movement",
    "Smile / zygomatic",
    "Mouth movement",
    "Eye closure",
]


def default_root():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "OpenFEMG"


class Database:
    def __init__(self, root=None):
        self.root = Path(root or default_root())
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "recordings").mkdir(exist_ok=True)
        self.connection = sqlite3.connect(self.root / "openfemg.sqlite3")
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, name TEXT NOT NULL, notes TEXT, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS exercises(name TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
          started TEXT NOT NULL, ended TEXT, exercise TEXT, notes TEXT, metadata TEXT,
          file TEXT NOT NULL, state TEXT NOT NULL, samples INTEGER DEFAULT 0);
        """)
        self.connection.executemany(
            "INSERT OR IGNORE INTO exercises VALUES (?)", [(x,) for x in EXERCISES]
        )
        # A crash leaves a recoverable CSV and an explicit incomplete session.
        self.connection.execute("UPDATE sessions SET state='interrupted' WHERE state='recording'")
        self.connection.commit()
