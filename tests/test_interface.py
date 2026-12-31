"""Drives the real window. Runs where Tk and CustomTkinter are available (Windows CI)."""
import importlib.util
import os
import tempfile
import time
import unittest

import numpy as np
from pathlib import Path
from unittest import mock

from tests.media import make_video
from zervx_ai_editor.core.paths import AppPaths
from zervx_ai_editor.subtitle_engine.model import Segment

HAVE_GUI = (os.name == "nt" and importlib.util.find_spec("customtkinter") is not None
            and importlib.util.find_spec("tkinter") is not None)


@unittest.skipUnless(HAVE_GUI, "needs Windows, Tk and CustomTkinter")
class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from zervx_ai_editor.interface import app as module

        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = Path(cls.temp.name)
        cls.video = make_video(cls.root / "v.mp4")
        cls.errors = []
        cls.patch = mock.patch.object(module.messagebox, "showerror",
                                      lambda title, message: cls.errors.append(message))
        cls.patch.start()
        cls.app = module.App(AppPaths(cls.root / "home"), splash_ms=0)
        cls.app.settings.encoder = "cpu"

    @classmethod
    def tearDownClass(cls):
        cls.app.close()
        cls.patch.stop()
        import logging
        for handler in list(logging.getLogger("zervx_ai_editor").handlers):
            handler.close()
        cls.temp.cleanup()

    def setUp(self):
        self.errors.clear()

    def wait(self):
        deadline = time.time() + 120
        while self.app.busy and time.time() < deadline:
            self.app.update()
            time.sleep(0.05)
        for _ in range(10):
            self.app.update()
            time.sleep(0.05)
        self.assertFalse(self.app.busy)

    def page(self, name):
        self.app.show(name)
        self.app.update()
        return self.app.pages[name]

    def test_1_all_sections_open(self):
        self.assertEqual(len(self.app.pages), 12)
        for name in self.app.pages:
            page = self.page(name)
            container = getattr(page, "_parent_frame", page)
            stacked = container.master.winfo_children()
            self.assertIs(stacked[-1], container, f"Expected {name} above the other pages")
        self.assertEqual(self.errors, [])

    def test_2_actions_need_a_video(self):
        self.app.safely(self.app.pages["Shorts Generator"].generate)
        self.assertEqual(self.errors, ["Open a video first."])

    def test_3_editor(self):
        self.app.load_video(self.video)
        editor = self.page("AI Video Editor")
        timeline = editor.timeline
        timeline.zoom_by(2)
        self.assertEqual(timeline.zoom, 2)
        self.assertAlmostEqual(timeline.view_start, 1.5)
        timeline.scroll_view(1)
        self.assertAlmostEqual(timeline.view_start, 2.1)
        timeline.scroll_view(100)
        self.assertAlmostEqual(timeline.view_start, 3.0)
        timeline.zoom_by(100)
        self.assertEqual(timeline.zoom, 16)
        timeline.fit_view()
        self.assertEqual((timeline.zoom, timeline.view_start), (1.0, 0.0))
        self.app.safely(editor.analyse)
        self.wait()
        self.assertEqual(len(editor.timeline.scenes), 2)
        editor.timeline.seek(0.5)
        editor.end.set("2")
        self.app.safely(editor.export)
        self.wait()
        self.app.safely(editor.auto_edit)
        self.wait()
        self.assertEqual(self.errors, [])
        outputs = sorted(p.name for p in (self.root / "ZervxAiEditor").glob("*.mp4"))
        self.assertEqual(outputs, ["v edited.mp4", "v trim.mp4"])

    def test_4_shorts_subtitles_content_thumbnail_audio(self):
        self.app.load_video(self.video)
        shorts = self.page("Shorts Generator")
        shorts.count.set("1")
        shorts.length.set("15")
        self.app.safely(shorts.generate)
        self.wait()
        subtitles = self.page("AI Subtitles")
        subtitles.set_text(subtitles.editor, "1\n00:00:00,000 --> 00:00:02,000\ncastle fight\n")
        self.app.safely(subtitles.burn)
        self.wait()
        self.app.transcript = subtitles.segments()
        content = self.page("AI Content Assistant")
        self.app.safely(content.generate)
        self.wait()
        self.assertIn("castle", content.output.get("1.0", "end").lower())
        thumbnail = self.page("Thumbnail Generator")
        self.app.safely(thumbnail.find)
        self.wait()
        thumbnail.text.set("WOW")
        self.app.safely(thumbnail.update_preview)
        audio = self.page("Audio Studio")
        self.app.safely(audio.run_enhance)
        self.wait()
        self.assertEqual(self.errors, [])

    def test_5_projects_batch_settings_youtube(self):
        self.app.load_video(self.video)
        projects = self.page("Project Manager")
        self.app.safely(projects.save)
        self.app.safely(projects.open)
        self.app.store.save_project("unsupported", {
            "schema_version": 99, "video": str(self.video),
        })
        projects.name.set("unsupported")
        self.app.safely(projects.open)
        self.assertIn("unsupported version", self.errors.pop().lower())
        youtube = self.page("YouTube Studio")
        youtube.show_videos([
            {"video_id": "first_123", "title": "First upload", "published_at": "2026-12-30"},
            {"video_id": "second_456", "title": "Second upload", "published_at": "2026-12-29"},
        ])
        self.assertEqual(youtube.video_id.get(), "first_123")
        self.assertEqual(youtube.title_text.get(), "First upload")
        youtube.video_choice.set("Second upload — second_456")
        youtube.select_video()
        self.assertEqual(youtube.video_id.get(), "second_456")
        self.assertEqual(youtube.title_text.get(), "Second upload")
        with mock.patch(
                "zervx_ai_editor.interface.pages_manage.filedialog.askopenfilename",
                return_value=str(self.video)):
            youtube.import_selected_source()
        self.assertTrue(self.app.video.path.samefile(self.video))
        self.assertIn("\n", youtube.videos_info.cget("text"))
        youtube.disconnect()
        self.assertEqual(youtube.video_choice.get(), "Load channel videos first")
        self.assertEqual(youtube.video_id.get(), "")
        settings = self.page("Settings")
        # Switching accounts must require confirmation and clear stale channel UI
        # only after the user approves the disconnect.
        token_path = self.app.paths.root / "youtube_token.bin"
        token_path.write_bytes(b"test encrypted token")
        youtube.show_videos([
            {"video_id": "old_account_video", "title": "Old account", "published_at": "2026-12-30"},
        ])
        with mock.patch("zervx_ai_editor.interface.pages_manage.messagebox.askyesno", return_value=False):
            settings.change_youtube_account()
        self.assertTrue(token_path.exists(), "Cancel must preserve the connected account")
        self.assertEqual(youtube.video_id.get(), "old_account_video")
        with mock.patch("zervx_ai_editor.interface.pages_manage.messagebox.askyesno", return_value=True):
            settings.change_youtube_account()
        self.assertFalse(token_path.exists(), "Confirmed account switch must delete saved credentials")
        self.assertEqual(youtube.video_id.get(), "")
        self.assertEqual(youtube.title_text.get(), "")
        self.assertEqual(youtube.video_items, {})
        self.assertIn("Disconnected", youtube.info.cget("text"))
        settings.values["quality"].set("23")
        self.app.safely(settings.save)
        self.assertEqual(self.app.settings.quality, 23)
        with mock.patch(
                "zervx_ai_editor.interface.pages_manage.filedialog.askdirectory",
                return_value=str(self.root)) as choose_folder:
            settings.browse_folder("ffmpeg_dir")
        self.assertEqual(settings.values["ffmpeg_dir"].get(), str(self.root))
        choose_folder.assert_called_once()
        batch = self.page("Batch Processing")
        batch.batch().add("remove_pauses", [self.video])
        self.app.safely(batch.start)
        self.wait()
        self.assertEqual(self.app.store.jobs()[-1]["status"], "done")
        youtube = self.page("YouTube Studio")
        youtube.file.set(str(self.video))
        youtube.title_text.set("Test")
        youtube.kids.set("no")
        self.app.safely(youtube.queue)
        self.assertEqual(len(self.app.store.uploads()), 1)
        self.assertEqual(self.errors, [])


    def test_7_preview_playback_runs_off_ui_thread_and_stops(self):
        preview = self.app.pages["AI Video Editor"].preview
        read_started = __import__("threading").Event()
        release_read = __import__("threading").Event()

        class SlowCapture:
            def isOpened(self):
                return True

            def get(self, _property):
                return 30.0

            def set(self, _property, _value):
                return True

            def read(self):
                read_started.set()
                release_read.wait(3)
                return False, None

            def release(self):
                pass

        with mock.patch("zervx_ai_editor.interface.widgets.cv2.VideoCapture",
                        return_value=SlowCapture()):
            preview.play_file(self.video, 0.0)
            worker = preview._play_thread
            self.assertIsNotNone(worker)
            self.assertTrue(read_started.wait(3), "decoder did not begin reading")
            self.assertTrue(worker.is_alive(), "decoder should still be waiting on the fake frame")
            preview.stop_playback()
            release_read.set()
            worker.join(3)
        self.assertFalse(worker.is_alive(), "playback decoder survived Stop")

    def test_8_preview_finishes_when_frame_queue_is_full(self):
        preview = self.app.pages["AI Video Editor"].preview

        class FastCapture:
            def __init__(self):
                self.reads = 0

            def isOpened(self):
                return True

            def get(self, _property):
                return 240.0

            def set(self, _property, _value):
                return True

            def read(self):
                self.reads += 1
                if self.reads == 1:
                    return True, np.zeros((16, 16, 3), dtype=np.uint8)
                return False, None

            def release(self):
                pass

        with mock.patch("zervx_ai_editor.interface.widgets.cv2.VideoCapture",
                        return_value=FastCapture()):
            preview.play_file(self.video, 0.0)
            deadline = time.time() + 3
            while preview._play_queue is not None and time.time() < deadline:
                self.app.update()
                time.sleep(0.01)

        self.assertIsNone(preview._play_queue, "finished playback kept polling the UI")
        self.assertIsNone(preview._play_thread)

    def test_8a_preview_plays_timeline_segments_in_order(self):
        preview = self.app.pages["AI Video Editor"].preview
        seeks, reads = [], []
        current = {"remaining": 0}

        class SegmentedCapture:
            def isOpened(self):
                return True

            def get(self, _property):
                return 25.0

            def set(self, _property, value):
                seeks.append(int(value))
                current["remaining"] = 2 if int(value) == 2 else 1
                reads.append(0)
                return True

            def read(self):
                if current["remaining"] <= 0:
                    return False, None
                current["remaining"] -= 1
                reads[-1] += 1
                return True, np.zeros((16, 16, 3), dtype=np.uint8)

            def release(self):
                pass

        with mock.patch("zervx_ai_editor.interface.widgets.cv2.VideoCapture",
                        return_value=SegmentedCapture()):
            preview.play_file(self.video, segments=[(0.08, 0.16), (0.0, 0.04)])
            deadline = time.time() + 5
            while preview._play_session is not None and time.time() < deadline:
                self.app.update()
                time.sleep(0.01)
            self.app.update()

        self.assertEqual(seeks, [2, 0], "preview did not seek through clips in timeline order")
        self.assertEqual(reads, [2, 1], "preview decoded frames outside the selected clip ranges")
        self.assertIsNone(preview._play_session)

    def test_9_preview_reports_decoder_open_errors(self):
        preview = self.app.pages["AI Video Editor"].preview
        released = __import__("threading").Event()

        class FailedCapture:
            def isOpened(self):
                return False

            def release(self):
                released.set()

        with mock.patch("zervx_ai_editor.interface.widgets.cv2.VideoCapture",
                        return_value=FailedCapture()):
            preview.play_file(self.video, 0.0)
            # Keep Tk responsive while the decoder worker reports its failure.
            # A blocking Event.wait can starve UI teardown/polling on slower runners.
            deadline = time.time() + 5
            while not released.is_set() and time.time() < deadline:
                self.app.update()
                time.sleep(0.02)
            self.assertTrue(released.is_set(), "failed decoder did not close its capture")
            deadline = time.time() + 3
            while preview._play_session is not None and time.time() < deadline:
                self.app.update()
                time.sleep(0.02)
            self.app.update()

        self.assertIsNone(preview._play_queue)
        self.assertIn("could not open", preview.label.cget("text").lower())

    def test_11_preview_reports_capture_constructor_errors(self):
        preview = self.app.pages["AI Video Editor"].preview
        with mock.patch(
                "zervx_ai_editor.interface.widgets.cv2.VideoCapture",
                side_effect=RuntimeError("decoder initialization failed")):
            preview.play_file(self.video, 0.0)
            deadline = time.time() + 3
            while preview._play_session is not None and time.time() < deadline:
                self.app.update()
                time.sleep(0.02)
            self.app.update()

        self.assertIsNone(preview._play_queue)
        self.assertIn("decoder initialization failed",
                      preview.label.cget("text").lower())

    def test_z_preview_shutdown_waits_for_decoder_worker(self):
        # Earlier UI tests may have closed the page-owned preview as part of
        # exercising application shutdown. Use a fresh widget here so this
        # test always verifies a live executor's shutdown behaviour.
        from zervx_ai_editor.interface.widgets import Preview

        preview = Preview(self.app, self.app)
        started = __import__("threading").Event()

        def decode():
            started.set()
            time.sleep(0.15)

        future = preview._pool.submit(decode)
        self.assertTrue(started.wait(5), "preview worker did not start")
        preview.close()
        self.assertTrue(future.done(), "preview worker survived UI shutdown")
        self.assertTrue(preview._closed)

    def test_6_edits_are_kept_and_video_is_locked_during_jobs(self):
        self.app.load_video(self.video)
        subtitles = self.page("AI Subtitles")
        subtitles.load([Segment(0, 2, "hello world")])
        subtitles.set_text(subtitles.editor, "1\n00:00:00,000 --> 00:00:02,900\nhello world\n")
        self.assertAlmostEqual(subtitles.segments()[0].end, 2.9)
        projects = self.page("Project Manager")
        projects.name.set("edited")
        self.app.safely(projects.save)
        self.assertEqual(self.app.store.projects()["edited"]["subtitles"][0][1], 2.9)
        self.app.run_job("Waiting", lambda c: time.sleep(1))
        self.app.safely(lambda: self.app.load_video(self.video))
        self.assertEqual(len(self.errors), 1)
        self.wait()


    def test_9a_preview_picture_waits_for_sound(self):
        from tests.test_playback import FakePlayer

        player = FakePlayer()
        self.app.load_video(self.video)
        preview = self.app.pages["AI Video Editor"].preview
        with mock.patch("zervx_ai_editor.video_engine.playback.WaveOutPlayer",
                        return_value=player), \
                mock.patch("zervx_ai_editor.video_engine.playback.PreviewClock.STALL_SECONDS",
                           60):
            preview.play_file(self.video, segments=[(0.0, 1.0)])
            worker = preview._play_thread
            self.pump(1.0)
            self.assertGreater(player.written, 0)
            self.assertTrue(worker.is_alive(), "picture ran ahead of the sound")
            self.assertTrue(preview.toggle_pause())
            self.assertTrue(player.paused)
            self.assertFalse(preview.toggle_pause())
            player.heard = 1.0
            deadline = time.time() + 10
            while worker.is_alive() and time.time() < deadline:
                self.pump(0.05)
        self.assertFalse(worker.is_alive())
        self.assertTrue(player.closed)
        self.assertEqual(self.errors, [])

    def pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            self.app.update()
            time.sleep(0.01)


class SplashTimingTests(unittest.TestCase):
    @unittest.skipUnless(HAVE_GUI, "needs Windows, Tk and CustomTkinter")
    def test_splash_then_window(self):
        import tkinter as tk

        from zervx_ai_editor.interface.splash import Splash

        root = tk.Tk()
        root.withdraw()
        done = []
        start = time.time()
        Splash(root, 3000, lambda: done.append(time.time() - start))
        while not done and time.time() - start < 20:
            root.update()
            time.sleep(0.005)
        root.destroy()
        self.assertTrue(done and 2.5 < done[0] < 8, done)


if __name__ == "__main__":
    unittest.main()
