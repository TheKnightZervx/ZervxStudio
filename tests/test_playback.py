"""Preview sound and timing, using real FFmpeg and a stand-in audio device."""
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path

import numpy as np

from tests.media import make_video
from zervx_ai_editor.video_engine.audio_output import (BYTES_PER_SECOND, AudioDeviceError,
                                                       WaveOutPlayer)
from zervx_ai_editor.video_engine.playback import PreviewClock, pcm_blocks


class FakePlayer:
    def __init__(self):
        self.written, self.heard = 0, 0.0
        self.paused = self.closed = False

    def write(self, data, stop):
        self.written += len(data)
        return not stop.is_set()

    def position(self):
        return self.heard

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def close(self):
        self.closed = True


class Timer:
    now = 100.0

    def __call__(self):
        return self.now


def wait_for(condition):
    deadline = time.monotonic() + 10
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


class TimelineAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.video = make_video(Path(cls.temp.name) / "v.mp4")   # silent from 2s to 4s

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def loudness(self, data):
        return float(np.abs(np.frombuffer(data, np.int16).astype(float)).mean())

    def test_follows_clip_order_with_exact_length(self):
        data = b"".join(pcm_blocks(self.video, [(2.2, 3.2), (0.0, 1.0)]))
        self.assertEqual(len(data), 2 * BYTES_PER_SECOND)
        self.assertLess(self.loudness(data[:BYTES_PER_SECOND // 2]), 50)
        self.assertGreater(self.loudness(data[BYTES_PER_SECOND * 3 // 2:]), 500)

    def test_pads_past_the_end_and_many_cuts_do_not_drift(self):
        self.assertEqual(len(b"".join(pcm_blocks(self.video, [(5.5, 7.0)]))),
                         BYTES_PER_SECOND * 3 // 2)
        cuts = [(i * 0.1001, i * 0.1001 + 0.0333) for i in range(30)]
        total = sum(len(block) for block in pcm_blocks(self.video, cuts))
        self.assertAlmostEqual(total / BYTES_PER_SECOND, 30 * 0.0333, delta=1 / 48000)

    def test_stop_ends_the_stream(self):
        stop = threading.Event()
        stream = pcm_blocks(self.video, [(0, 6)], stop=stop)
        next(stream)
        stop.set()
        self.assertEqual(list(stream), [])


class PreviewClockTests(unittest.TestCase):
    def test_sound_card_is_the_master(self):
        player, timer = FakePlayer(), Timer()
        clock = PreviewClock(iter([bytes(BYTES_PER_SECOND)]), lambda: player, timer)
        self.assertTrue(wait_for(lambda: player.written))
        timer.now += 0.5
        self.assertEqual(clock.now(), 0.0)      # nothing heard yet: picture waits
        player.heard = 0.3
        self.assertEqual(clock.now(), 0.3)
        clock.pause()
        timer.now += 60
        self.assertTrue(player.paused)
        self.assertEqual(clock.now(), 0.3)      # no stall fallback while paused
        clock.resume()
        self.assertFalse(player.paused)
        clock.close()
        self.assertTrue(player.closed)

    def test_continues_on_timer_after_sound_ends(self):
        player, timer = FakePlayer(), Timer()
        clock = PreviewClock(iter([bytes(BYTES_PER_SECOND)]), lambda: player, timer)
        self.assertTrue(wait_for(lambda: clock._fed))
        player.heard = 1.0
        clock.now()
        clock.now()
        timer.now += 0.25
        self.assertAlmostEqual(clock.now(), 1.25)
        self.assertTrue(player.closed)
        self.assertEqual(clock.notice, "")

    def test_stalled_device_falls_back(self):
        player, timer = FakePlayer(), Timer()

        def endless():
            while True:
                yield bytes(100)
                time.sleep(0.01)

        clock = PreviewClock(endless(), lambda: player, timer)
        self.assertTrue(wait_for(lambda: clock._written))
        clock.now()
        timer.now += 4
        clock.now()
        timer.now += 1
        self.assertAlmostEqual(clock.now(), 1.0)
        self.assertIn("not playing", clock.notice)
        clock.close()

    def test_slow_first_block_is_not_a_stall(self):
        release, player, timer = threading.Event(), FakePlayer(), Timer()

        def slow():
            release.wait(10)
            yield bytes(100)

        clock = PreviewClock(slow(), lambda: player, timer)
        timer.now += 8
        self.assertEqual(clock.now(), 0.0)
        self.assertTrue(clock.has_audio)
        release.set()
        clock.close()

    def test_missing_device_keeps_the_picture_moving(self):
        def no_device():
            raise AudioDeviceError("No audio output device is available.")

        timer = Timer()
        clock = PreviewClock(iter([]), no_device, timer)
        timer.now += 2
        self.assertEqual(clock.now(), 2)
        self.assertFalse(clock.has_audio)
        self.assertIn("No sound", clock.notice)

    def test_silent_video_pause_and_resume(self):
        timer = Timer()
        clock = PreviewClock(None, timer=timer)
        timer.now += 1
        clock.pause()
        timer.now += 5
        clock.resume()
        timer.now += 1
        self.assertEqual(clock.now(), 2)


class WindowsOutputTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows waveOut")
    def test_real_waveout_opens_or_explains(self):
        try:
            player = WaveOutPlayer()
        except AudioDeviceError as exc:
            print(f"\n  no audio device on this machine: {exc}")
            return
        stop = threading.Event()
        for _ in range(3):
            self.assertTrue(player.write(bytes(BYTES_PER_SECOND // 10), stop))
        self.assertTrue(wait_for(lambda: player.position() > 0.2))
        player.pause()
        player.resume()
        player.close()
        print("\n  played 0.3 s of silence on a real waveOut device")


if __name__ == "__main__":
    unittest.main()
