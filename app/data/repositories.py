import uuid
import json
from datetime import datetime, timezone

def utc_now():
    return datetime.now(timezone.utc).isoformat()

class Repository:
    def __init__(self, db):
        self.db = db
        self.c = db.connection
    def users(self):
        return self.c.execute("SELECT * FROM users ORDER BY name").fetchall()
    def save_user(self, name, notes="", user_id=None):
        user_id = user_id or str(uuid.uuid4())
        self.c.execute("INSERT INTO users VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,notes=excluded.notes", (user_id,name,notes,utc_now()))
        self.c.commit()
        return user_id
    def setting(self, key, default=""):
        row = self.c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default
    def set_setting(self, key, value):
        self.c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key,value))
        self.c.commit()
    def exercises(self):
        return [r[0] for r in self.c.execute("SELECT name FROM exercises ORDER BY name")]
    def begin_session(self, user_id, exercise, notes, metadata):
        sid = str(uuid.uuid4())
        file = "recordings/" + sid + ".csv"
        self.c.execute("INSERT OR IGNORE INTO exercises VALUES (?)", (exercise,))
        self.c.execute("INSERT INTO sessions(id,user_id,started,exercise,notes,metadata,file,state) VALUES (?,?,?,?,?,?,?,?)", (sid,user_id,utc_now(),exercise,notes,json.dumps(metadata),file,"recording"))
        self.c.commit()
        return sid, self.db.root / file
    def finish(self, sid, count, state="saved"):
        self.c.execute("UPDATE sessions SET ended=?,samples=?,state=? WHERE id=?", (utc_now(),count,state,sid))
        self.c.commit()
    def sessions(self, uid):
        return self.c.execute("SELECT * FROM sessions WHERE user_id=? ORDER BY started DESC", (uid,)).fetchall()

    def delete_session(self, sid, uid):
        """Remove one completed session and its local recording, scoped to its owner."""
        with self.c:
            row = self.c.execute(
                "SELECT * FROM sessions WHERE id=? AND user_id=?", (sid, uid)
            ).fetchone()
            if row is None:
                raise ValueError("Session not found for this profile.")
            if row["state"] == "recording":
                raise ValueError("Stop the recording before deleting this session.")
            directory = (self.db.root / "recordings").resolve()
            path = (self.db.root / row["file"]).resolve()
            if path.parent != directory or path.name != f"{sid}.csv":
                raise ValueError("The recording path is outside this session's storage location.")
            self.c.execute("DELETE FROM sessions WHERE id=? AND user_id=?", (sid, uid))
            # Missing files should not prevent cleaning up old or interrupted sessions.
            # A filesystem error rolls back the database deletion.
            path.unlink(missing_ok=True)
