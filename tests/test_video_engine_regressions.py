"""P0 regression tests for video export and pause removal.

These tests exercise real FFmpeg where practical and isolate filesystem failures
with mocks. They must not require network access, model downloads, or paid APIs.
"""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from tests.media import make_video
from zervx_ai_editor.core.errors import CancelledError, FFmpegError, MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine import ffmpeg as ffmpeg_mod
from zervx_ai_editor.video_engine.autocut import remove_pauses
from zervx_ai_editor.video_engine.editor import export_segments
from zervx_ai_editor.video_engine.probe import probe


class _VideoTestCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.temp.name)
        self.video = make_video(self.root / "source.mp4")

    def tearDown(self):
        self.temp.cleanup()


class ActiveCancellationTests(_VideoTestCase):
    def test_cancel_kills_an_active_ffmpeg_export_process(self):
        """Cancellation is requested while a throttled FFmpeg child is live."""
        output = self.root / "cancelled.mp4"
        control = JobControl()
        ffmpeg_started = threading.Event()
        allow_popen_to_return = threading.Event()
        state = {}
        original_popen = ffmpeg_mod.subprocess.Popen

        def tracking_popen(*args, **kwargs):
            command = list(args[0])
            executable = Path(str(command[0])).name.lower()
            if executable.startswith("ffmpeg"):
                # Throttle input to real time so the child cannot finish between
                # the live-process check and the cancellation request.
                if "-i" in command:
                    command.insert(command.index("-i"), "-re")
                process = original_popen(command, *args[1:], **kwargs)
                state["process"] = process
                ffmpeg_started.set()
                # Hold the wrapper after the OS process has started, ensuring
                # cancellation targets a live FFmpeg child, not ffprobe.
                allow_popen_to_return.wait(timeout=15)
                return process
            return original_popen(*args, **kwargs)

        def export():
            try:
                export_segments(self.video, [(0, 6)], output,
                                encoder="cpu", control=control)
            except BaseException as exc:  # capture worker outcome for assertion
                state["error"] = exc
            else:
                state["error"] = None

        worker = threading.Thread(target=export, daemon=True)
        try:
            with mock.patch.object(ffmpeg_mod.subprocess, "Popen", tracking_popen):
                worker.start()
                self.assertTrue(ffmpeg_started.wait(30),
                                "No FFmpeg encoding process was started")
                process = state["process"]
                self.assertIsNone(process.poll(),
                                  "FFmpeg exited before cancellation was requested")
                control.cancel()
                allow_popen_to_return.set()
                worker.join(60)
        finally:
            allow_popen_to_return.set()

        self.assertFalse(worker.is_alive(), "Export did not stop after cancellation")
        self.assertIsInstance(state.get("error"), CancelledError)
        self.assertIsNotNone(process.poll(), "FFmpeg child is still running")
        self.assertFalse(output.exists())
        self.assertEqual(list(self.root.glob("*.partial-*")), [])
        self.assertEqual(list(self.root.glob(".zervx-*")), [])


class FFmpegFailureTests(_VideoTestCase):
    def test_real_ffmpeg_failure_exposes_stderr(self):
        missing = self.root / "does-not-exist.mp4"
        with self.assertRaises(FFmpegError) as caught:
            ffmpeg_mod.run_ffmpeg([
                "-y", "-i", str(missing), "-c", "copy",
                str(self.root / "never-created.mp4"),
            ])
        message = str(caught.exception)
        self.assertIn("FFmpeg failed:", message)
        self.assertTrue(
            any(term in message.lower() for term in
                ("no such file", "error opening", "does not exist")),
            f"Expected useful missing-input stderr, received: {message!r}",
        )

    def test_export_removes_partial_and_work_directory_after_concat_failure(self):
        output = self.root / "failed-export.mp4"
        real_run_ffmpeg = ffmpeg_mod.run_ffmpeg

        def fail_concat(args, **kwargs):
            values = [str(value) for value in args]
            if "-f" in values and "concat" in values:
                raise FFmpegError(
                    "FFmpeg failed: Invalid concat input | Error opening output | "
                    "Conversion failed!"
                )
            return real_run_ffmpeg(args, **kwargs)

        with mock.patch(
            "zervx_ai_editor.video_engine.editor.run_ffmpeg",
            side_effect=fail_concat,
        ):
            with self.assertRaises(FFmpegError) as caught:
                export_segments(self.video, [(0, 2)], output, encoder="cpu")

        self.assertIn("Conversion failed", str(caught.exception))
        self.assertFalse(output.exists())
        self.assertEqual(list(self.root.glob("*.partial-*")), [])
        self.assertEqual(list(self.root.glob(".zervx-*")), [])


class DestinationFailureTests(_VideoTestCase):
    def test_failed_atomic_replace_preserves_existing_destination(self):
        output = self.root / "existing.mp4"
        original = b"KEEP THIS ORIGINAL FILE"
        output.write_bytes(original)

        with mock.patch(
            "zervx_ai_editor.video_engine.editor.os.replace",
            side_effect=PermissionError("destination is locked"),
        ):
            with self.assertRaises(PermissionError):
                export_segments(self.video, [(0, 1)], output, encoder="cpu")

        self.assertEqual(output.read_bytes(), original)
        self.assertEqual(list(self.root.glob("*.partial-*")), [])
        self.assertEqual(list(self.root.glob(".zervx-*")), [])

    @unittest.skipUnless(os.name == "nt", "A real Windows sharing-mode lock is required")
    def test_real_windows_destination_lock_preserves_existing_file(self):
        import ctypes
        from ctypes import wintypes

        output = self.root / "locked-destination.mp4"
        original = b"KEEP THIS ORIGINAL FILE"
        output.write_bytes(original)

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        create_file = kernel32.CreateFileW
        create_file.argtypes = (
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
            wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
        )
        create_file.restype = wintypes.HANDLE
        close_handle = kernel32.CloseHandle
        close_handle.argtypes = (wintypes.HANDLE,)
        close_handle.restype = wintypes.BOOL

        # Permit read/write sharing, but deliberately deny FILE_SHARE_DELETE.
        handle = create_file(
            str(output), 0x80000000, 0x00000001 | 0x00000002,
            None, 3, 0x00000080, None,
        )
        invalid_handle = wintypes.HANDLE(-1).value
        if handle == invalid_handle:
            raise ctypes.WinError(ctypes.get_last_error())

        try:
            with self.assertRaises(PermissionError):
                export_segments(self.video, [(0, 1)], output, encoder="cpu")
        finally:
            close_handle(handle)

        self.assertEqual(output.read_bytes(), original)
        self.assertEqual(list(self.root.glob("*.partial-*")), [])
        self.assertEqual(list(self.root.glob(".zervx-*")), [])

    def test_read_only_destination_directory_fails_cleanly(self):
        if os.name == "nt":
            self.skipTest("POSIX directory mode bits are not enforced consistently on Windows")
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("Root can bypass directory write permissions")
        destination = self.root / "read-only"
        destination.mkdir()
        os.chmod(destination, 0o500)
        try:
            with self.assertRaises((PermissionError, OSError, MediaError)):
                export_segments(self.video, [(0, 1)],
                                destination / "output.mp4", encoder="cpu")
            self.assertFalse((destination / "output.mp4").exists())
            self.assertEqual(list(destination.iterdir()), [])
        finally:
            os.chmod(destination, 0o700)


class MissingAudioPauseRemovalTests(_VideoTestCase):
    def test_video_without_audio_is_kept_and_exported(self):
        silent = self.root / "silent.mp4"
        ffmpeg_mod.run_ffmpeg([
            "-y", "-f", "lavfi", "-i",
            "color=c=green:size=320x180:rate=30:duration=6",
            "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", silent,
        ])
        self.assertEqual(probe(silent).audio_tracks, 0)

        output = remove_pauses(silent, self.root / "silent-trimmed.mp4",
                               encoder="cpu", min_silence=0.7)
        info = probe(output)
        self.assertEqual(info.audio_tracks, 0)
        self.assertAlmostEqual(info.duration, 6.0, delta=0.25)


if __name__ == "__main__":
    unittest.main()
