"""Video import: validate a file and read its properties with ffprobe."""
import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.video_engine.ffmpeg import NO_WINDOW, find_tool

SUPPORTED = (".mp4", ".mkv", ".mov", ".avi", ".webm")


@dataclass(frozen=True)
class MediaInfo:
    path: Path
    duration: float
    width: int          # as displayed, after rotation
    height: int
    fps: float
    video_codec: str
    audio_tracks: int
    size_bytes: int


def _rate(text: str) -> float:
    top, _, bottom = str(text).partition("/")
    try:
        return float(top) / float(bottom or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe(path, ffmpeg_dir: str = "") -> MediaInfo:
    path = Path(path).resolve()
    if not path.is_file():
        raise MediaError(f"File not found: {path}")
    if path.suffix.lower() not in SUPPORTED:
        raise MediaError(f"Unsupported format. Use one of: {', '.join(SUPPORTED)}")
    command = [find_tool("ffprobe", ffmpeg_dir), "-v", "error", "-of", "json",
               "-show_format", "-show_streams", str(path)]
    try:
        result = subprocess.run(command, capture_output=True, timeout=120,
                                creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired as exc:
        raise MediaError("Reading the video took too long.") from exc
    except OSError as exc:
        raise MediaError(f"Could not inspect {path.name}: {exc}") from exc
    if result.returncode != 0:
        raise MediaError(f"The file is damaged or not a video: {path.name}")
    try:
        data = json.loads(result.stdout.decode("utf-8", "replace"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise MediaError(f"Could not read video metadata for {path.name}.") from exc
    if not isinstance(data, dict):
        raise MediaError(f"Invalid video metadata for {path.name}.")
    streams = data.get("streams")
    if not isinstance(streams, list) or not all(isinstance(item, dict) for item in streams):
        raise MediaError(f"Invalid stream metadata for {path.name}.")
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not (s.get("disposition") or {}).get("attached_pic")), None)
    if video is None:
        raise MediaError(f"No video stream in {path.name}")
    try:
        format_data = data["format"]
        if not isinstance(format_data, dict):
            raise ValueError("Missing format metadata")
        duration = float(format_data["duration"])
        width, height = int(video.get("width", 0)), int(video.get("height", 0))
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise MediaError(f"Could not read valid video properties for {path.name}.") from exc
    if not math.isfinite(duration) or duration <= 0 or width <= 0 or height <= 0:
        raise MediaError(f"Video metadata contains invalid duration or dimensions: {path.name}")
    rotation = next((d["rotation"] for d in video.get("side_data_list", [])
                     if "rotation" in d), video.get("tags", {}).get("rotate", 0))
    if abs(int(float(rotation))) % 180 == 90:
        width, height = height, width
    return MediaInfo(
        path=path, duration=duration, width=width, height=height,
        fps=_rate(video.get("avg_frame_rate", "0")),
        video_codec=video.get("codec_name", ""),
        audio_tracks=sum(s.get("codec_type") == "audio" for s in streams),
        size_bytes=path.stat().st_size)
