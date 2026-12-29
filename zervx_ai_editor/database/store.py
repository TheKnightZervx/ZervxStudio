"""SQLite record of jobs, so interrupted work can be found after a restart."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

STATUSES = ("queued", "running", "done", "failed", "cancelled", "interrupted")


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._execute(
            "CREATE TABLE IF NOT EXISTS jobs("
            "id INTEGER PRIMARY KEY, kind TEXT NOT NULL, source TEXT NOT NULL,"
            "options TEXT NOT NULL, status TEXT NOT NULL, error TEXT NOT NULL DEFAULT '',"
            "created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")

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
        return count
