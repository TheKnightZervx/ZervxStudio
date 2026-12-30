"""One test for each bug found by review."""
import tempfile
import unittest
from pathlib import Path

from tests.media import make_video
from zervx_ai_editor.__main__ import main
from zervx_ai_editor.audio_engine.processing import enhance
from zervx_ai_editor.config.settings import Settings
from zervx_ai_editor.core import pipeline
from zervx_ai_editor.core.errors import CancelledError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.shorts_engine.generator import plan_ranges
from zervx_ai_editor.shorts_engine.tracking import _face_detector
from zervx_ai_editor.subtitle_engine.model import Segment
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe
from zervx_ai_editor.youtube.client import YouTubeClient


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_shorts_never_repeat_footage(self):
        silences = [(10, 60)]
        first = plan_ranges(100, silences, 60, 15)
        second = plan_ranges(100, silences, 0, 40, used=first)
        for a, b in second:
            for c, d in first:
                self.assertFalse(a < d and c < b, (first, second))

    def test_cli_keeps_existing_output(self):
        video = make_video(self.root / "v.mp4")
        other = self.root / "keep.mp4"
        other.write_bytes(b"mine")
        with self.assertRaises(SystemExit):
            main(["remove-pauses", str(video), str(other)])
        self.assertEqual(other.read_bytes(), b"mine")

    def test_enhance_audio_on_webm_and_prores(self):
        for name, codec in (("a.webm", ("libvpx", "libvorbis")),
                            ("b.mov", ("prores_ks", "pcm_s16le"))):
            source = self.root / name
            run_ffmpeg(["-f", "lavfi", "-i", "testsrc2=size=320x180:duration=2", "-f", "lavfi",
                        "-i", "sine=duration=2", "-c:v", codec[0], "-c:a", codec[1], source])
            out = enhance(source, self.root / f"{name}.mp4")
            self.assertAlmostEqual(probe(out).duration, 2, delta=0.2)

    def test_given_captions_are_used_without_transcribing(self):
        video = make_video(self.root / "v.mp4")
        options = {"captions": True, "length": 15, "count": 1,
                   "transcript": [Segment(0, 2, "corrected words")]}
        out = pipeline.run_task("shorts", video, options, Settings(encoder="cpu"), JobControl())
        self.assertTrue(out[0].exists())

    def test_sign_in_can_be_cancelled(self):
        control = JobControl()
        client = YouTubeClient("id", "s", store=None)
        with self.assertRaises(CancelledError):
            client.connect(open_browser=lambda url: control.cancel(), timeout=60,
                           control=control)

    def test_face_detector_loads_with_supported_opencv(self):
        import cv2

        if int(cv2.__version__.split(".")[0]) >= 5:
            self.skipTest("OpenCV 5 is excluded by requirements.txt")
        self.assertIsNotNone(_face_detector())


if __name__ == "__main__":
    unittest.main()
