"""Persistence tests for the SQLite project and job store."""
import tempfile
import unittest
from pathlib import Path

from zervx_ai_editor.database.store import Store


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "data" / "editor.sqlite3"
        self.store = Store(self.path)

    def test_project_round_trip_survives_reopen(self):
        data = {
            "schema_version": 2,
            "video": "C:/Videos/demo.mp4",
            "timeline_segments": [[0.0, 3.5], [8.0, 12.0]],
            "subtitles": [[0.2, 1.1, "Hello"]],
        }
        self.store.save_project(" Demo ", data)
        reopened = Store(self.path)
        self.assertEqual(reopened.projects(), {"Demo": data})

    def test_saving_same_name_updates_project(self):
        self.store.save_project("Demo", {"schema_version": 1})
        self.store.save_project("Demo", {"schema_version": 2})
        self.assertEqual(self.store.projects()["Demo"], {"schema_version": 2})
        self.assertEqual(len(self.store.projects()), 1)

    def test_project_requires_name_and_object_data(self):
        for name, data in (("", {}), ("   ", {}), (None, {}), ("Demo", [])):
            with self.subTest(name=name, data=data), self.assertRaises(ValueError):
                self.store.save_project(name, data)

    def test_project_rejects_non_json_and_non_finite_values(self):
        for data in ({"bad": object()}, {"duration": float("nan")},
                     {"duration": float("inf")}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.store.save_project("Demo", data)
        self.assertEqual(self.store.projects(), {})

    def test_invalid_update_preserves_existing_project(self):
        original = {"schema_version": 2, "video": "safe.mp4"}
        self.store.save_project("Demo", original)
        with self.assertRaises(ValueError):
            self.store.save_project("Demo", {"duration": float("nan")})
        self.assertEqual(self.store.projects()["Demo"], original)

    def test_delete_project_does_not_affect_other_projects(self):
        self.store.save_project("One", {"video": "one.mp4"})
        self.store.save_project("Two", {"video": "two.mp4"})
        self.store.delete_project("One")
        self.assertEqual(self.store.projects(), {"Two": {"video": "two.mp4"}})

    def test_job_status_validation_and_interruption_recovery(self):
        job_id = self.store.add_job("transcribe", "clip.mp4")
        self.store.set_status(job_id, "running")
        upload_id = self.store.add_upload({"path": "clip.mp4", "title": "Test"})
        self.store.set_upload(upload_id, "uploading")
        self.assertEqual(self.store.mark_interrupted(), 1)
        self.assertEqual(self.store.job(job_id)["status"], "interrupted")
        self.assertEqual(self.store.uploads()[0]["status"], "interrupted")
        with self.assertRaises(ValueError):
            self.store.set_status(job_id, "unknown")
        with self.assertRaises(ValueError):
            self.store.set_upload(upload_id, "unknown")


if __name__ == "__main__":
    unittest.main()
