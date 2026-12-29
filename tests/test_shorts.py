import tempfile
import unittest
from pathlib import Path

from tests.media import make_video
from zervx_ai_editor.shorts_engine.generator import make_shorts, plan_ranges, render_vertical
from zervx_ai_editor.shorts_engine.tracking import focus_path, smooth
from zervx_ai_editor.subtitle_engine.model import Segment, Word, remap
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe


class ShortsTests(unittest.TestCase):
    def test_plan_fills_length_and_skips_silence(self):
        keep = plan_ranges(100, [(12, 20)], start=10, length=15)
        self.assertAlmostEqual(sum(e - s for s, e in keep), 15, delta=0.1)
        self.assertEqual(len(keep), 2)

    def test_remap(self):
        words = (Word(1, 2, "a"), Word(11, 12, "b"))
        out = remap([Segment(1, 12, "a b", words)], [(0, 3), (10, 13)])
        self.assertEqual([(s.text, s.start) for s in out], [("a", 1), ("b", 4)])

    def test_smooth_limits_speed(self):
        path = smooth([(0, 0.2), (1, 0.9)], max_speed=0.1)
        self.assertAlmostEqual(path[1][1], 0.3)

    def test_tracking_follows_movement_and_renders(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "it's عربي"
            root.mkdir()
            video = root / "v.mp4"
            run_ffmpeg([
                "-f", "lavfi", "-i", "color=black:size=640x360:rate=30:duration=4",
                "-f", "lavfi", "-i", "color=white:size=60x60:rate=30:duration=4",
                "-filter_complex", "[0][1]overlay=x='500+40*sin(t*8)':y=150",
                "-c:v", "libx264", video])
            self.assertGreater(focus_path(video)[-1][1], 0.7)
            for layout in ("track", "fit"):
                out = render_vertical(video, root / f"{layout}.mp4", layout=layout, encoder="cpu")
                info = probe(out)
                self.assertEqual((info.width, info.height, info.video_codec), (1080, 1920, "h264"))

    def test_make_shorts_end_to_end(self):
        with tempfile.TemporaryDirectory() as temp:
            video = make_video(Path(temp) / "v.mp4")
            transcript = [Segment(0.2, 1.8, "wow this is great")]
            results = make_shorts(video, Path(temp) / "out", length=15, count=2,
                                  transcript=transcript, hook="Watch this", encoder="cpu")
            self.assertEqual(len(results), 1)
            self.assertAlmostEqual(probe(results[0].path).duration, 4.3, delta=0.3)
            self.assertEqual(list((Path(temp) / "out").iterdir()), [results[0].path])


if __name__ == "__main__":
    unittest.main()
