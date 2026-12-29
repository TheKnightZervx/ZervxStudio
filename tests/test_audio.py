import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests.media import make_video
from zervx_ai_editor.audio_engine.processing import (AudioOptions, add_effects, add_music,
                                                     enhance)
from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe
from zervx_ai_editor.video_engine.stream import audio_levels


class AudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.video = make_video(cls.root / "v.mp4")
        cls.beep = cls.root / "beep.wav"
        run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=900:duration=1", cls.beep])

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_enhance(self):
        out = enhance(self.video, self.root / "a.mp4",
                      AudioOptions(fade_in=0.5, fade_out=0.5))
        self.assertAlmostEqual(probe(out).duration, 6, delta=0.2)

    def test_music_fills_the_silent_part(self):
        out = add_music(self.video, self.beep, self.root / "m.mp4", rights_confirmed=True,
                        volume=0.5, fade=0.2)
        self.assertGreater(np.mean(audio_levels(out)[5:7]), -40)
        self.assertAlmostEqual(probe(out).duration, 6, delta=0.2)

    def test_effect(self):
        out = add_effects(self.video, [(2.5, self.beep)], self.root / "e.mp4",
                          rights_confirmed=True)
        self.assertGreater(audio_levels(out)[5], -40)

    def test_rights_required(self):
        with self.assertRaises(MediaError):
            add_music(self.video, self.beep, self.root / "x.mp4", rights_confirmed=False)


if __name__ == "__main__":
    unittest.main()
