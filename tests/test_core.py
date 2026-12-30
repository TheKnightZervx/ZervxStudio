import logging
import tempfile
import threading
import unittest
from pathlib import Path

from zervx_ai_editor.config.settings import Settings, load_settings, save_settings
from zervx_ai_editor.core.errors import CancelledError, ConfigError
from zervx_ai_editor.core.jobs import JobRunner
from zervx_ai_editor.core.logs import setup_logging
from zervx_ai_editor.core.paths import AppPaths
from zervx_ai_editor.database.store import Store


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        logger = logging.getLogger("zervx_ai_editor")
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
        self.temp.cleanup()

    def test_paths_and_logging(self):
        paths = AppPaths(self.root / "app data").ensure()
        setup_logging(paths.log_dir).info("مرحبا")
        self.assertIn("مرحبا", (paths.log_dir / "zervx.log").read_text(encoding="utf-8"))

    def test_settings_round_trip(self):
        path = self.root / "settings.json"
        save_settings(Settings(quality=18, silence_db=-30), path)
        self.assertEqual(load_settings(path).quality, 18)

    def test_damaged_settings_are_kept(self):
        path = self.root / "settings.json"
        path.write_text('{"quality": "high"}', encoding="utf-8")
        self.assertEqual(load_settings(path), Settings())
        self.assertTrue((self.root / "settings.json.broken").exists())

    def test_settings_reject_non_finite_float_values(self):
        for name, value in (("silence_db", float("nan")),
                            ("min_silence_s", float("inf")),
                            ("scene_threshold", float("-inf"))):
            with self.subTest(setting=name), self.assertRaises(ConfigError):
                Settings(**{name: value}).validate()

    def test_invalid_settings_rejected(self):
        with self.assertRaises(ConfigError):
            save_settings(Settings(encoder="magic"), self.root / "s.json")

    def test_job_result_and_progress(self):
        seen = []
        runner = JobRunner()
        future, _ = runner.submit(lambda c: c.progress(2) or 7, on_progress=seen.append)
        self.assertEqual(future.result(5), 7)
        self.assertEqual(seen, [1.0])
        runner.shutdown()

    def test_job_cancel(self):
        started, release = threading.Event(), threading.Event()

        def job(control):
            started.set()
            release.wait(5)
            control.checkpoint()

        runner = JobRunner()
        future, control = runner.submit(job)
        started.wait(5)
        control.cancel()
        release.set()
        with self.assertRaises(CancelledError):
            future.result(5)
        runner.shutdown()

    def test_store_recovers_interrupted_jobs(self):
        store = Store(self.root / "z.db")
        job = store.add_job("trim", "C:/videos/فيديو.mp4", {"start": 1})
        store.set_status(job, "running")
        self.assertEqual(Store(self.root / "z.db").mark_interrupted(), 1)
        self.assertEqual(store.jobs("interrupted")[0]["options"], {"start": 1})


if __name__ == "__main__":
    unittest.main()
