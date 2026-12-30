import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.media import make_video
from zervx_ai_editor.core.errors import CancelledError, MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.editor import export_segments
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe


class VideoEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name) / "مجلد with space's"
        cls.root.mkdir()
        cls.video = make_video(cls.root / "source.mp4")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_ffmpeg_start_failure_is_explained(self):
        with patch("zervx_ai_editor.video_engine.ffmpeg.find_tool", return_value="ffmpeg.exe"):
            with patch("zervx_ai_editor.video_engine.ffmpeg.subprocess.Popen",
                       side_effect=OSError("permission denied")):
                with self.assertRaisesRegex(MediaError, "Could not start FFmpeg"):
                    run_ffmpeg(["-version"])

    def test_probe(self):
        info = probe(self.video)
        self.assertEqual((info.width, info.height, info.audio_tracks), (320, 180, 1))
        self.assertAlmostEqual(info.duration, 6, delta=0.2)

    def test_probe_rejects_malformed_metadata(self):
        bad = self.root / "metadata.mp4"
        bad.write_bytes(b"placeholder")
        result = type("Result", (), {"returncode": 0, "stdout": b"not-json"})()
        with patch("zervx_ai_editor.video_engine.probe.subprocess.run", return_value=result):
            with self.assertRaises(MediaError):
                probe(bad)

    def test_probe_rejects_non_finite_or_zero_duration(self):
        bad = self.root / "metadata-duration.mp4"
        bad.write_bytes(b"placeholder")
        for duration in ("nan", "inf", "0"):
            payload = ('{"format":{"duration":"' + duration
                       + '"},"streams":[{"codec_type":"video","width":320,"height":180}]}').encode()
            result = type("Result", (), {"returncode": 0, "stdout": payload})()
            with self.subTest(duration=duration):
                with patch("zervx_ai_editor.video_engine.probe.subprocess.run", return_value=result):
                    with self.assertRaises(MediaError):
                        probe(bad)

    def test_rejects_damaged_and_missing(self):
        bad = self.root / "bad.mp4"
        bad.write_bytes(b"not a video")
        for path in (bad, self.root / "missing.mp4"):
            with self.assertRaises(MediaError):
                probe(path)

    def test_cut_and_join(self):
        seen = []
        out = export_segments(self.video, [(0, 1.5), (4, 5.5)], self.root / "out.mp4",
                              encoder="cpu", control=JobControl(seen.append))
        self.assertAlmostEqual(probe(out).duration, 3, delta=0.15)
        self.assertEqual(seen[-1], 1.0)
        self.assertEqual(seen, sorted(seen))
        self.assertFalse(list(self.root.glob("*.partial-*")))

    def test_resolution(self):
        out = export_segments(self.video, [(0, 1)], self.root / "big.mp4",
                              resolution="720p", encoder="cpu")
        self.assertEqual(probe(out).height, 720)

    def test_rejects_malformed_export_segments(self):
        cases = [[(1,)], [("not-a-number", 2)], [(float("nan"), 2)],
                 [(0, float("inf"))], [(2, 1)]]
        for segments in cases:
            with self.subTest(segments=segments):
                with self.assertRaises(MediaError):
                    export_segments(self.video, segments, self.root / "invalid.mp4",
                                    encoder="cpu")

    def test_never_overwrites_source(self):
        with self.assertRaises(MediaError):
            export_segments(self.video, [(0, 1)], self.video, encoder="cpu")

    def test_cancel_leaves_no_output(self):
        control = JobControl()
        control.cancel()
        with self.assertRaises(CancelledError):
            export_segments(self.video, [(0, 1)], self.root / "no.mp4",
                            encoder="cpu", control=control)
        self.assertFalse((self.root / "no.mp4").exists())


if __name__ == "__main__":
    unittest.main()
