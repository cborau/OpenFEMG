"""Profile-scoped SQLite operations. Run on the Qt main thread."""

import json
import uuid
from datetime import UTC, datetime


def utc_now():
    return datetime.now(UTC).isoformat()


class Repository:
    def __init__(self, db):
        self.db = db
        self.c = db.connection

    def users(self):
        return self.c.execute("SELECT * FROM users ORDER BY name").fetchall()

    def save_user(self, name, notes="", user_id=None):
        user_id = user_id or str(uuid.uuid4())
        with self.c:
            self.c.execute(
                """INSERT INTO users VALUES (?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET name=excluded.name,notes=excluded.notes""",
                (user_id, name, notes, utc_now()),
            )
        return user_id

    def setting(self, key, default=""):
        row = self.c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key, value):
        with self.c:
            self.c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, value))

    def exercises(self, uid=None):
        if uid is not None:
            from .database import EXERCISES

            custom = self.c.execute(
                "SELECT DISTINCT exercise FROM sessions WHERE user_id=?", (uid,)
            )
            return sorted(set(EXERCISES).union(row[0] for row in custom if row[0]))
        return [r[0] for r in self.c.execute("SELECT name FROM exercises ORDER BY name")]

    def begin_session(self, user_id, exercise, notes, metadata):
        sid = str(uuid.uuid4())
        file = f"recordings/{sid}.csv"
        path = self._path(sid, file)
        with self.c:
            self.c.execute("INSERT OR IGNORE INTO exercises VALUES (?)", (exercise,))
            self.c.execute(
                """INSERT INTO sessions(id,user_id,started,exercise,notes,metadata,file,state)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (sid, user_id, utc_now(), exercise, notes, json.dumps(metadata), file, "recording"),
            )
        return sid, path

    def finish(self, sid, count, state="saved", summary=None):
        # Extend the JSON metadata so existing EMG databases need no schema migration.
        with self.c:
            if summary is not None:
                row = self.c.execute("SELECT metadata FROM sessions WHERE id=?", (sid,)).fetchone()
                metadata = json.loads(row[0])
                metadata["summary"] = summary
                self.c.execute(
                    "UPDATE sessions SET metadata=? WHERE id=?", (json.dumps(metadata), sid)
                )
            self.c.execute(
                "UPDATE sessions SET ended=?,samples=?,state=? WHERE id=?",
                (utc_now(), count, state, sid),
            )

    def sessions(self, uid):
        return self.c.execute(
            "SELECT * FROM sessions WHERE user_id=? ORDER BY started DESC,rowid DESC", (uid,)
        ).fetchall()

    def _path(self, sid, file):
        """Confine review, export and deletion to the expected local UUID file."""
        directory = self.db.root.resolve() / "recordings"
        path = directory / f"{sid}.csv"
        if (
            str(uuid.UUID(sid)) != sid
            or file != f"recordings/{sid}.csv"
            or directory.resolve() != directory
            or path.resolve() != path
            or path.is_symlink()
        ):
            raise ValueError("Unexpected session recording path.")
        return path

    def recording_path(self, sid, uid):
        row = self.c.execute(
            "SELECT file,state FROM sessions WHERE id=? AND user_id=?", (sid, uid)
        ).fetchone()
        if row is None:
            raise ValueError("Session not found for this profile.")
        if row["state"] == "recording":
            raise ValueError("Stop recording before opening or deleting this session.")
        return self._path(sid, row["file"])

    def delete_session(self, sid, uid):
        """A missing file is harmless. A filesystem error rolls back the database deletion."""
        with self.c:
            path = self.recording_path(sid, uid)
            self.c.execute("DELETE FROM sessions WHERE id=? AND user_id=?", (sid, uid))
            path.unlink(missing_ok=True)
