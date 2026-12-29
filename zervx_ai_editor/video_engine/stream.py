"""Stream small frames and audio from FFmpeg so memory use stays flat for any file size."""
import subprocess

import numpy as np

from zervx_ai_editor.core.errors import FFmpegError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.ffmpeg import NO_WINDOW, find_tool


def _chunks(args, chunk_size, ffmpeg_dir, control):
    command = [find_tool("ffmpeg", ffmpeg_dir), "-hide_banner", "-nostdin",
               "-loglevel", "quiet", *map(str, args), "pipe:1"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, creationflags=NO_WINDOW)
    try:
        while True:
            control.checkpoint()
            data = process.stdout.read(chunk_size)
            if data:
                yield data
            if len(data) < chunk_size:
                break
        if process.wait() != 0:
            raise FFmpegError("FFmpeg could not decode the file. It may be damaged.")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()


def gray_frames(path, *, fps=2.0, width=160, height=90, start=0.0, length=None,
                ffmpeg_dir="", control: JobControl | None = None):
    """Yield (time, frame) with frames squeezed to width x height."""
    args = ["-ss", f"{start:.3f}", *(["-t", f"{length:.3f}"] if length else []), "-i", path,
            "-map", "0:v:0", "-vf", f"fps={fps},scale={width}:{height}",
            "-f", "rawvideo", "-pix_fmt", "gray"]
    size = width * height
    for index, data in enumerate(_chunks(args, size, ffmpeg_dir, control or JobControl())):
        if len(data) == size:
            yield start + index / fps, np.frombuffer(data, np.uint8).reshape(height, width)


def audio_levels(path, *, window=0.5, audio_stream=0, ffmpeg_dir="",
                 control: JobControl | None = None) -> np.ndarray:
    """RMS loudness in dB for each window of one audio track."""
    rate = 8000
    args = ["-i", path, "-map", f"0:a:{audio_stream}", "-ac", "1", "-ar", str(rate),
            "-f", "s16le"]
    size = int(rate * window) * 2
    levels = []
    for data in _chunks(args, size, ffmpeg_dir, control or JobControl()):
        samples = np.frombuffer(data[:len(data) // 2 * 2], np.int16).astype(np.float64)
        if samples.size:
            rms = np.sqrt(np.mean(samples ** 2)) / 32768
            levels.append(20 * np.log10(max(rms, 1e-5)))
    return np.array(levels)
