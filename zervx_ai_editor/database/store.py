"""SQLite record of jobs, so interrupted work can be found after a restart."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

STATUSES = ("queued", "running", "done", "failed", "cancelled", "interrupted")
UPLOAD_STATUSES = ("waiting", "uploading", "uploaded", "failed", "interrupted")


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._execute(
            "CREATE TABLE IF NOT EXISTS jobs("
            "id INTEGER PRIMARY KEY, kind TEXT NOT NULL, source TEXT NOT NULL,"
            "options TEXT NOT NULL, status TEXT NOT NULL, error TEXT NOT NULL DEFAULT '',"
            "created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        self._execute(
            "CREATE TABLE IF NOT EXISTS projects("
            "name TEXT PRIMARY KEY, data TEXT NOT NULL,"
            "updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        self._execute(
            "CREATE TABLE IF NOT EXISTS uploads("
            "id INTEGER PRIMARY KEY, data TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'waiting',"
            "video_id TEXT NOT NULL DEFAULT '')")

    def _execute(self, sql, params=()):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            with db:
                cursor = db.execute(sql, params)
                return cursor.lastrowid, [dict(row) for row in cursor.fetchall()]

    def add_job(self, kind: str, source, options: dict | None = None) -> int:
        row_id, _ = self._execute(
            "INSERT INTO jobs(kind, source, options, status) VALUES(?,?,?,'queued')",
            (kind, str(source), json.dumps(options or {})))
        return row_id

    def set_status(self, job_id: int, status: str, error: str = "") -> None:
        if status not in STATUSES:
            raise ValueError(f"Unknown job status: {status}")
        self._execute("UPDATE jobs SET status=?, error=? WHERE id=?", (status, error, job_id))

    def jobs(self, status: str | None = None) -> list[dict]:
        sql, params = "SELECT * FROM jobs", ()
        if status:
            sql, params = sql + " WHERE status=?", (status,)
        rows = self._execute(sql + " ORDER BY id", params)[1]
        return [{**row, "options": json.loads(row["options"])} for row in rows]

    def mark_interrupted(self) -> int:
        """Call once at startup: jobs left 'running' were cut off."""
        count = len(self.jobs("running"))
        self._execute("UPDATE jobs SET status='interrupted' WHERE status='running'")
        # A process may close after YouTube accepted the upload but before its
        # video ID was saved. Never silently retry that item on next launch.
        self._execute("UPDATE uploads SET status='interrupted' WHERE status='uploading'")
        return count

    def job(self, job_id: int) -> dict | None:
        rows = self._execute("SELECT * FROM jobs WHERE id=?", (job_id,))[1]
        return {**rows[0], "options": json.loads(rows[0]["options"])} if rows else None

    def save_project(self, name: str, data: dict) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("A project needs a non-empty name.")
        if not isinstance(data, dict):
            raise ValueError("Project data must be an object.")
        try:
            payload = json.dumps(data, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("Project data must contain valid JSON values.") from exc
        self._execute(
            "INSERT INTO projects(name, data) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET "
            "data=excluded.data, updated=CURRENT_TIMESTAMP",
            (name.strip(), payload))

    def projects(self) -> dict[str, dict]:
        rows = self._execute("SELECT name, data FROM projects ORDER BY updated DESC, name")[1]
        return {row["name"]: json.loads(row["data"]) for row in rows}

    def delete_project(self, name: str) -> None:
        """Forget a project. Video files are not touched."""
        self._execute("DELETE FROM projects WHERE name=?", (name,))

    def add_upload(self, data: dict) -> int:
        return self._execute("INSERT INTO uploads(data) VALUES(?)",
                             (json.dumps(data, ensure_ascii=False),))[0]

    def uploads(self) -> list[dict]:
        rows = self._execute("SELECT * FROM uploads ORDER BY id")[1]
        return [{**row, "data": json.loads(row["data"])} for row in rows]

    def set_upload(self, upload_id: int, status: str, video_id: str = "") -> None:
        if status not in UPLOAD_STATUSES:
            raise ValueError(f"Unknown upload status: {status}")
        if not isinstance(video_id, str):
            raise ValueError("An upload video ID must be text.")
        self._execute("UPDATE uploads SET status=?, video_id=? WHERE id=?",
                      (status, video_id, upload_id))

    def remove_upload(self, upload_id: int) -> None:
        self._execute("DELETE FROM uploads WHERE id=?", (upload_id,))
