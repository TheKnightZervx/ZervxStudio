import tempfile
import unittest
from pathlib import Path

from tests.media import make_video
from zervx_ai_editor.config.settings import Settings
from zervx_ai_editor.core.errors import CancelledError, ZervxError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.core.pipeline import BatchProcessor, run_task
from zervx_ai_editor.database.store import Store


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = Store(self.root / "z.db")

    def tearDown(self):
        self.temp.cleanup()

    def test_failure_does_not_stop_queue_and_can_retry(self):
        def task(kind, source, *rest):
            if source == "bad":
                raise ZervxError("broken")
            return [Path(source)]

        batch = BatchProcessor(self.store, Settings(), task)
        batch.add("remove_pauses", ["bad", "good"])
        summary = batch.run(JobControl())
        self.assertEqual((summary["done"], summary["failed"]), (1, 1))
        self.assertEqual(self.store.jobs("failed")[0]["error"], "broken")
        self.assertEqual(batch.retry(), 1)

    def test_cancel_keeps_rest_queued(self):
        control = JobControl()

        def task(*args):
            control.cancel()
            args[4].checkpoint()

        batch = BatchProcessor(self.store, Settings(), task)
        batch.add("shorts", ["a", "b"])
        with self.assertRaises(CancelledError):
            batch.run(control)
        self.assertEqual([j["status"] for j in self.store.jobs()], ["cancelled", "queued"])

    def test_real_task_never_replaces_results(self):
        video = make_video(self.root / "v.mp4")
        settings = Settings(encoder="cpu")
        first = run_task("remove_pauses", video, {}, settings, JobControl())
        second = run_task("remove_pauses", video, {}, settings, JobControl())
        self.assertNotEqual(first, second)
        self.assertTrue(first[0].exists() and second[0].exists())

    def test_projects(self):
        self.store.save_project("مشروع", {"video": "a.mp4"})
        self.store.save_project("مشروع", {"video": "b.mp4"})
        self.assertEqual(self.store.projects(), {"مشروع": {"video": "b.mp4"}})
        self.store.delete_project("مشروع")
        self.assertEqual(self.store.projects(), {})


if __name__ == "__main__":
    unittest.main()
