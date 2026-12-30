"""Preview timing: timeline audio from FFmpeg and a clock that video frames follow.

The sound card is the master clock. When there is no sound (no audio track, no
device, or a device that stalls) the clock continues on the system timer.
"""
import logging
import subprocess
import threading
import time

from zervx_ai_editor.video_engine.audio_output import (BYTES_PER_SECOND, CHANNELS, FRAME_BYTES,
                                                       RATE, AudioDeviceError, WaveOutPlayer)
from zervx_ai_editor.video_engine.ffmpeg import NO_WINDOW, find_tool

log = logging.getLogger(__name__)
BLOCK = BYTES_PER_SECOND // 10


def pcm_blocks(source, segments, *, ffmpeg_dir="", stop: threading.Event | None = None):
    """Yield the first audio track of `segments`, in order, one block at a time.

    Every segment produces exactly its own duration (padded with silence if the
    audio is shorter), so later clips stay in step with the picture.
    """
    stop = stop or threading.Event()
    ffmpeg = find_tool("ffmpeg", ffmpeg_dir)
    elapsed, sent = 0.0, 0
    for start, end in segments:
        elapsed += end - start
        remaining = round(elapsed * RATE) * FRAME_BYTES - sent    # no cumulative rounding
        sent += remaining
        process = subprocess.Popen(
            [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "quiet", "-ss", f"{start:.6f}",
             "-i", str(source), "-t", f"{end - start:.6f}", "-map", "0:a:0", "-vn",
             "-ac", str(CHANNELS), "-ar", str(RATE), "-f", "s16le", "pipe:1"],
            stdout=subprocess.PIPE, creationflags=NO_WINDOW)
        try:
            while remaining > 0 and not stop.is_set():
                want = min(BLOCK, remaining)
                data = process.stdout.read(want)
                if len(data) < want:
                    data += bytes(want - len(data))
                remaining -= want
                yield data
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()
        if stop.is_set():
            return


class PreviewClock:
    """Seconds into the edited timeline. Plays `blocks` if given."""

    STALL_SECONDS = 3.0
    START_SECONDS = 15.0      # FFmpeg may need a while to seek before the first block

    def __init__(self, blocks=None, player_factory=None, timer=time.monotonic):
        self._timer = timer
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._player = self._thread = None
        self._paused = False
        self._base, self._since = 0.0, timer()    # used when the timer drives the clock
        self._written = 0.0
        self._fed = False
        self._last, self._moved = 0.0, timer()
        self.notice = ""
        if blocks is None:
            return
        try:
            self._player = (player_factory or WaveOutPlayer)()
        except (AudioDeviceError, OSError) as exc:
            self.notice = f"No sound: {exc}"
            return
        self._thread = threading.Thread(target=self._feed, args=(blocks, self._player),
                                        name="zervx-preview-audio", daemon=True)
        self._thread.start()

    @property
    def has_audio(self) -> bool:
        return self._player is not None

    @property
    def paused(self) -> bool:
        return self._paused

    def _feed(self, blocks, player):
        try:
            for block in blocks:
                if not player.write(block, self._stop):
                    break
                if not self._written:
                    self._moved = self._timer()
                self._written += len(block) / BYTES_PER_SECOND
            self._fed = True
        except Exception as exc:          # sound must never take the picture down
            log.warning("Preview audio failed: %s", exc)
            with self._lock:
                self._drop_audio(f"Sound stopped: {exc}")
        finally:
            close = getattr(blocks, "close", None)
            if close:
                close()

    def _drop_audio(self, notice):
        """Carry on from the last heard position using the system timer."""
        if self._player is None:
            return
        self._base, self._since = self._last, self._timer()
        player, self._player = self._player, None
        self.notice = notice
        self._stop.set()
        player.close()

    def now(self) -> float:
        with self._lock:
            if self._player is not None:
                try:
                    position = self._player.position()
                except AudioDeviceError as exc:
                    self._drop_audio(f"Sound stopped: {exc}")
                else:
                    current = self._timer()
                    if position > self._last:
                        self._last, self._moved = position, current
                    elif not self._paused:
                        if self._fed and position >= self._written - 0.05:
                            self._drop_audio("")          # sound finished before picture
                        elif current - self._moved > (self.STALL_SECONDS if self._written
                                                      else self.START_SECONDS):
                            self._drop_audio("Sound stopped: the audio device is not playing.")
                    if self._player is not None:
                        return self._last
            return self._base + (0.0 if self._paused else self._timer() - self._since)

    def pause(self):
        with self._lock:
            if self._paused:
                return
            self._base += self._timer() - self._since
            self._paused = True
            if self._player is not None:
                self._player.pause()

    def resume(self):
        with self._lock:
            if not self._paused:
                return
            self._paused = False
            self._since = self._moved = self._timer()
            if self._player is not None:
                self._player.resume()

    def close(self):
        self._stop.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=1.5)
        with self._lock:
            if self._player is not None:
                self._player.close()
                self._player = None
