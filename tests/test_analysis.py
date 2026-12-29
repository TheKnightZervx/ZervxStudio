import tempfile
import unittest
from pathlib import Path

from tests.media import make_video
from zervx_ai_editor.video_engine.analysis import detect_scenes, detect_silence, keep_ranges
from zervx_ai_editor.video_engine.autocut import remove_pauses
from zervx_ai_editor.video_engine.probe import probe


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.video = make_video(cls.root / "source.mp4")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_scene_change_found(self):
        scenes = detect_scenes(self.video)
        self.assertEqual(len(scenes), 2)
        self.assertAlmostEqual(scenes[0][1], 2, delta=0.1)

    def test_silence_found(self):
        (start, end), = detect_silence(self.video)
        self.assertAlmostEqual(start, 2, delta=0.1)
        self.assertAlmostEqual(end, 4, delta=0.1)

    def test_keep_ranges(self):
        self.assertEqual(keep_ranges(10, [(0, 2), (5, 6), (9, 10)], padding=0),
                         [(2, 5), (6, 9)])
        self.assertEqual(keep_ranges(10, [(0, 10)]), [])
        self.assertEqual(keep_ranges(10, []), [(0.0, 10)])

    def test_remove_pauses(self):
        out = remove_pauses(self.video, self.root / "tight.mp4", encoder="cpu")
        self.assertAlmostEqual(probe(out).duration, 4.3, delta=0.2)


if __name__ == "__main__":
    unittest.main()
