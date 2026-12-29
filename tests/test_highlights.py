import tempfile
import unittest
from pathlib import Path

import numpy as np

from zervx_ai_editor.ai_engine.highlights import find_highlights, rank
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg


class HighlightTests(unittest.TestCase):
    def test_rank_picks_peaks_without_overlap(self):
        signal = np.zeros(100)
        signal[20:24] = 1
        signal[70:74] = 0.8
        found = rank(50, {"loud audio": signal}, length=2, count=2)
        self.assertEqual([h.start for h in found], [10, 35])

    def test_short_video(self):
        found = rank(5, {"loud audio": np.ones(10)}, length=30, count=3)
        self.assertEqual((len(found), found[0].start, found[0].end), (1, 0, 5))

    def test_real_loud_moving_part_wins(self):
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "v.mp4"
            run_ffmpeg([
                "-f", "lavfi", "-i", "color=gray:size=320x180:rate=30:duration=8",
                "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30:duration=4",
                "-f", "lavfi", "-i", "sine=frequency=300:duration=12",
                "-filter_complex", "[0:v]split[a][b];[a]trim=0:4[x];[b]trim=4:8,"
                "setpts=PTS-STARTPTS[y];[x][1:v][y]concat=n=3[v];"
                "[2:a]volume='if(between(t,4,8),1,0.02)':eval=frame[s]",
                "-map", "[v]", "-map", "[s]", "-c:v", "libx264", "-c:a", "aac", video])
            best = find_highlights(video, length=4, count=1)[0]
            self.assertAlmostEqual(best.start, 4, delta=0.6)
            self.assertIn("loud audio", best.reasons)


if __name__ == "__main__":
    unittest.main()
