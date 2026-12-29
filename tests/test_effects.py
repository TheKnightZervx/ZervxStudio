import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests.media import make_video
from zervx_ai_editor.video_engine.effects import apply_zooms, auto_edit, timeline_position
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe
from zervx_ai_editor.video_engine.stream import gray_frames


class EffectTests(unittest.TestCase):
    def test_timeline_position(self):
        keep = [(0, 2), (5, 8)]
        self.assertEqual([timeline_position(t, keep) for t in (1, 3, 6, 9)], [1, 2, 3, 5])

    def test_zoom_changes_picture_only_in_range(self):
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "v.mp4"
            run_ffmpeg(["-f", "lavfi", "-i", "testsrc=size=320x180:rate=30:duration=4",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", video])
            out = apply_zooms(video, Path(temp) / "z.mp4", [(2, 4)], amount=0.3, encoder="cpu")
            before = [f.astype(int) for _, f in gray_frames(video, fps=2)]
            after = [f.astype(int) for _, f in gray_frames(out, fps=2)]
            difference = [np.abs(a - b).mean() for a, b in zip(before, after)]
            self.assertLess(difference[1], 4)
            self.assertGreater(difference[6], 10)

    def test_auto_edit(self):
        with tempfile.TemporaryDirectory() as temp:
            video = make_video(Path(temp) / "v.mp4")
            out = auto_edit(video, Path(temp) / "e.mp4", encoder="cpu")
            info = probe(out)
            self.assertAlmostEqual(info.duration, 4.3, delta=0.3)
            self.assertEqual(info.audio_tracks, 1)


if __name__ == "__main__":
    unittest.main()
