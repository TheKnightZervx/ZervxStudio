"""Scene changes, silence and pause removal, streamed by FFmpeg (no video in RAM)."""
import re

from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe

_NUMBER = r"(-?\d+(?:\.\d+)?)"


def detect_scenes(path, threshold: float = 0.3, *, ffmpeg_dir="",
                  control: JobControl | None = None) -> list[tuple[float, float]]:
    """Return (start, end) scenes. A lower threshold finds more cuts."""
    info = probe(path, ffmpeg_dir)
    log = run_ffmpeg(
        ["-i", info.path, "-map", "0:v:0", "-vf",
         f"scale=320:-2,select='gt(scene,{float(threshold)})',showinfo", "-f", "null", "-"],
        ffmpeg_dir=ffmpeg_dir, duration=info.duration, control=control, loglevel="info")
    cuts = sorted({float(t) for t in re.findall(r"showinfo.*?pts_time:" + _NUMBER, log)})
    edges = [0.0, *[t for t in cuts if 0 < t < info.duration], info.duration]
    return list(zip(edges, edges[1:]))


def detect_silence(path, noise_db: float = -35.0, min_silence: float = 0.7, *,
                   audio_stream: int = 0, ffmpeg_dir="",
                   control: JobControl | None = None) -> list[tuple[float, float]]:
    """Return silent (start, end) ranges of one audio track; empty without audio."""
    info = probe(path, ffmpeg_dir)
    if not 0 <= audio_stream < info.audio_tracks:
        return []
    log = run_ffmpeg(
        ["-i", info.path, "-map", f"0:a:{audio_stream}", "-af",
         f"silencedetect=noise={float(noise_db)}dB:d={float(min_silence)}",
         "-f", "null", "-"],
        ffmpeg_dir=ffmpeg_dir, duration=info.duration, control=control, loglevel="info")
    ranges, start = [], None
    for kind, value in re.findall(r"silence_(start|end): " + _NUMBER, log):
        if kind == "start":
            start = max(0.0, float(value))
        elif start is not None:
            ranges.append((start, min(info.duration, float(value))))
            start = None
    if start is not None:  # silent until the end
        ranges.append((start, info.duration))
    return ranges


def keep_ranges(duration: float, silences, padding: float = 0.15,
                min_keep: float = 0.2) -> list[tuple[float, float]]:
    """Invert silences into the parts to keep, leaving breathing room around speech."""
    keep, position = [], 0.0
    for start, end in sorted(silences):
        # No padding is needed at the very start or end of the video.
        cut_start = start + padding if start > 0.01 else 0.0
        cut_end = end - padding if end < duration - 0.01 else duration
        if cut_end <= cut_start:
            continue
        if cut_start - position >= min_keep:
            keep.append((position, cut_start))
        position = max(position, cut_end)
    if duration - position >= min_keep:
        keep.append((position, duration))
    return keep
