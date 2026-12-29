import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from tests.media import make_video
from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.subtitle_engine.formats import (STYLES, parse_srt, to_ass, to_srt,
                                                     with_overrides)
from zervx_ai_editor.subtitle_engine.model import Segment
from zervx_ai_editor.subtitle_engine.transcribe import (SpeechModelError, burn_subtitles,
                                                        transcribe)
from zervx_ai_editor.video_engine.probe import probe


class SubtitleTests(unittest.TestCase):
    def test_srt_round_trip_arabic(self):
        items = [Segment(1.5, 3, "مرحبا بكم"), Segment(3600.25, 3602, "Hello")]
        self.assertEqual(parse_srt(to_srt(items)), items)

    def test_word_highlight_and_escaping(self):
        ass = to_ass([Segment(0, 2, "hi {\\b1} there")], STYLES["Bold Pop"], 1080, 1920)
        self.assertNotIn("{\\b1}", ass)
        self.assertIn("\\1c&H0000D4FF", ass)

    def test_arabic_is_not_split_by_colour_tags(self):
        ass = to_ass([Segment(0, 2, "مرحبا بكم")], STYLES["Bold Pop"], 1080, 1920)
        self.assertIn("مرحبا بكم", ass)
        self.assertNotIn("\\1c", ass)

    def test_bad_colour(self):
        with self.assertRaises(MediaError):
            to_ass([], with_overrides("Clean", color="red"), 100, 100)

    def test_burn(self):
        with tempfile.TemporaryDirectory() as temp:
            video = make_video(Path(temp) / "v.mp4")
            out = burn_subtitles(video, [Segment(0, 2, "Hello مرحبا")],
                                 Path(temp) / "out.mp4", encoder="cpu")
            self.assertAlmostEqual(probe(out).duration, 6, delta=0.2)

    def test_transcribe_falls_back_to_cpu(self):
        # A stand-in model: checks our handling, not recognition accuracy.
        def loader(model, folder, download, device):
            if device == "cuda":
                raise RuntimeError("no GPU")
            item = NS(start=0, end=1, text=" hi ", words=[NS(start=0, end=1, word=" hi")])
            return NS(transcribe=lambda *a, **k: (iter([item]), NS(duration=1)))

        result = transcribe("x.mp4", loader=loader)
        self.assertEqual((result[0].text, result[0].words[0].text), ("hi", "hi"))

    def test_transcribe_failure_is_explained(self):
        def loader(*args):
            raise OSError("model missing")

        with self.assertRaises(SpeechModelError):
            transcribe("x.mp4", loader=loader)


if __name__ == "__main__":
    unittest.main()
