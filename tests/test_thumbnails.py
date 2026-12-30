import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from tests.media import make_video
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.thumbnail_engine.thumbnails import (ThumbnailSpec, best_frames,
                                                         extract_frame, load_spec, render,
                                                         save_spec)


class ThumbnailTests(unittest.TestCase):
    def test_frames_render_and_text(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video = make_video(root / "v.mp4")
            times = best_frames(video, 3)
            self.assertEqual(len(times), 3)
            frame = extract_frame(video, times[0], root / "f.png")
            plain = render(frame, root / "plain.png")
            text = render(frame, root / "text.png", ThumbnailSpec(text="WOW مرحبا"))
            jpg = render(frame, root / "t.jpg", ThumbnailSpec(text="Hi"))
            with Image.open(plain) as a, Image.open(text) as b, Image.open(jpg) as c:
                self.assertEqual((b.size, c.size), ((1280, 720), (1280, 720)))
                self.assertTrue(np.any(np.asarray(a) != np.asarray(b)))

    def test_extract_frame_passes_cancellation_control(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "frame.png"
            control = JobControl()

            def fake_ffmpeg(args, *, ffmpeg_dir="", control=None):
                Path(args[-1]).write_bytes(b"frame")

            with patch("zervx_ai_editor.thumbnail_engine.thumbnails.run_ffmpeg",
                       side_effect=fake_ffmpeg) as run:
                self.assertEqual(extract_frame("source.mp4", 1, output,
                                               control=control), output)
            self.assertIs(run.call_args.kwargs["control"], control)

    def test_spec_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            save_spec(ThumbnailSpec(text="مرحبا"), Path(temp) / "s.json")
            self.assertEqual(load_spec(Path(temp) / "s.json").text, "مرحبا")


if __name__ == "__main__":
    unittest.main()
