"""Whole workflows, and the awkward files real recordings produce."""
import tempfile
import unittest
from pathlib import Path

from zervx_ai_editor.config.settings import Settings
from zervx_ai_editor.content_assistant.assistant import generate
from zervx_ai_editor.core.errors import MediaError, ZervxError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.core.pipeline import run_task
from zervx_ai_editor.shorts_engine.generator import make_shorts
from zervx_ai_editor.subtitle_engine.model import Segment
from zervx_ai_editor.thumbnail_engine.thumbnails import (ThumbnailSpec, best_frames,
                                                         extract_frame, render)
from zervx_ai_editor.video_engine.editor import export_segments
from zervx_ai_editor.video_engine.effects import auto_edit
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def video(self, name, size="320x180", seconds=20, audio=1, rate=30, codec=()):
        path = self.root / name
        args = ["-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}:duration={seconds}"]
        for number in range(audio):
            args += ["-f", "lavfi", "-i", f"sine=frequency={300 + number * 200}:"
                     f"duration={seconds}"]
        args += ["-map", "0:v"]
        for number in range(audio):
            args += ["-map", f"{number + 1}:a"]
        run_ffmpeg([*args, *codec, path])
        return path

    def test_long_to_published_assets(self):
        source = self.video("game.mp4", "640x360", 40)
        transcript = [Segment(1, 4, "the castle boss"), Segment(20, 23, "castle victory")]
        shorts = make_shorts(source, self.root / "out", length=15, count=2,
                             transcript=transcript, encoder="cpu")
        self.assertEqual(len(shorts), 2)
        for short in shorts:
            info = probe(short.path)
            self.assertEqual((info.width, info.height), (1080, 1920))
            self.assertAlmostEqual(info.duration, 15, delta=0.3)
        content = generate(" ".join(s.text for s in transcript))
        frame = extract_frame(source, best_frames(source, 1)[0], self.root / "f.png")
        thumb = render(frame, self.root / "thumb.jpg",
                       ThumbnailSpec(text=content.thumbnail_texts[0]))
        self.assertTrue(thumb.stat().st_size)

    def test_every_input_format(self):
        webm = ("-c:v", "libvpx", "-c:a", "libvorbis")
        for suffix in ("mp4", "mkv", "mov", "avi", "webm"):
            with self.subTest(suffix):
                source = self.video(f"in.{suffix}", seconds=3,
                                    codec=webm if suffix == "webm" else ())
                out = export_segments(source, [(0, 1), (2, 3)], self.root / f"{suffix}-out.mp4",
                                      encoder="cpu")
                self.assertAlmostEqual(probe(out).duration, 2, delta=0.2)

    def test_no_audio(self):
        source = self.video("mute.mp4", audio=0, seconds=16)
        for out in (auto_edit(source, self.root / "a.mp4", encoder="cpu"),
                    make_shorts(source, self.root / "s", length=15, count=1,
                                encoder="cpu")[0].path):
            self.assertEqual(probe(out).audio_tracks, 0)
        with self.assertRaises(ZervxError):
            run_task("enhance_audio", source, {}, Settings(), JobControl())

    def test_two_audio_tracks_are_kept(self):
        source = self.video("two.mkv", audio=2, seconds=4)
        out = export_segments(source, [(0, 2)], self.root / "o.mp4", encoder="cpu")
        self.assertEqual(probe(out).audio_tracks, 2)

    def test_odd_size_and_fractional_frame_rate(self):
        source = self.video("odd.mkv", "321x181", 6, rate="30000/1001",
                            codec=("-c:v", "ffv1", "-c:a", "pcm_s16le"))
        out = auto_edit(source, self.root / "o.mp4", encoder="cpu")
        info = probe(out)
        self.assertEqual((info.width % 2, info.height % 2), (0, 0))
        self.assertAlmostEqual(info.duration, 6, delta=0.3)

    def test_rotated_phone_video(self):
        source = self.video("flat.mp4", seconds=3)
        rotated = self.root / "phone.mp4"
        run_ffmpeg(["-display_rotation", "90", "-i", source, "-c", "copy", rotated])
        self.assertEqual((probe(rotated).width, probe(rotated).height), (180, 320))
        out = export_segments(rotated, [(0, 1)], self.root / "o.mp4", encoder="cpu")
        self.assertEqual((probe(out).width, probe(out).height), (180, 320))

    def test_truncated_file_is_reported(self):
        source = self.video("good.mp4", seconds=4)
        broken = self.root / "broken.mp4"
        broken.write_bytes(source.read_bytes()[:2000])
        with self.assertRaises(MediaError):
            auto_edit(broken, self.root / "o.mp4", encoder="cpu")
        self.assertFalse((self.root / "o.mp4").exists())


if __name__ == "__main__":
    unittest.main()
