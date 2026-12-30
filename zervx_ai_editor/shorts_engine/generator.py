"""Make vertical 1080x1920 H.264 Shorts from the best moments of a long video."""
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from zervx_ai_editor.ai_engine.highlights import DURATIONS, find_highlights
from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.shorts_engine.tracking import focus_path
from zervx_ai_editor.subtitle_engine.model import remap
from zervx_ai_editor.video_engine.analysis import detect_silence, keep_ranges
from zervx_ai_editor.video_engine.editor import export_segments
from zervx_ai_editor.video_engine.encoders import video_args
from zervx_ai_editor.video_engine.ffmpeg import partial_path, run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe

WIDTH, HEIGHT = 1080, 1920
LAYOUTS = ("track", "fit")


@dataclass(frozen=True)
class ShortResult:
    path: Path
    source_start: float
    source_end: float
    reasons: tuple[str, ...]


def _unused(begin, end, used):
    """The parts of (begin, end) that no earlier Short has taken."""
    parts = [(begin, end)]
    for first, last in used:
        parts = [piece for a, b in parts for piece in ((a, min(b, first)), (max(a, last), b))
                 if piece[1] > piece[0]]
    return parts


def plan_ranges(duration, silences, start, length, used=()):
    """From `start`, collect non-silent ranges until they add up to `length`."""
    keep, total = [], 0.0
    spans = [piece for a, b in keep_ranges(duration, silences)
             for piece in _unused(a, b, used)]
    for begin, end in spans:
        begin = max(begin, start)
        if end - begin < 0.2:
            continue
        end = min(end, begin + length - total)
        keep.append((begin, end))
        total += end - begin
        if total >= length - 0.05:
            break
    return keep


def _crop_commands(path_points, source_width, crop_width, duration) -> str:
    times = [t for t, _ in path_points] or [0.0]
    centres = [x for _, x in path_points] or [0.5]
    lines = []
    for t in np.arange(0, duration + 0.1, 0.1):
        x = np.interp(t, times, centres) * source_width - crop_width / 2
        x = int(np.clip(x, 0, source_width - crop_width))
        lines.append(f"{t:.1f} crop x {x};")
    return "\n".join(lines) + "\n"


def render_vertical(clip, output, *, layout="track", subtitles_ass: str = "", encoder="auto",
                    quality=20, ffmpeg_dir="", control: JobControl | None = None) -> Path:
    """Reframe a clip to 9:16. "track" crops and follows; "fit" keeps the whole picture."""
    control = control or JobControl()
    if layout not in LAYOUTS:
        raise MediaError("Layout must be 'track' or 'fit'.")
    info = probe(clip, ffmpeg_dir)
    output = Path(output).resolve()
    if output.exists() and os.path.samefile(output, info.path):
        raise MediaError("The output must not overwrite the source video.")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Filter files use relative names inside a work folder: no Windows path escaping.
    with tempfile.TemporaryDirectory(prefix=".zervx-", dir=output.parent) as work:
        work = Path(work)
        even_w, even_h = info.width // 2 * 2, info.height // 2 * 2
        crop_width = int(even_h * 9 / 16) // 2 * 2
        if layout == "track" and crop_width < even_w:
            points = focus_path(info.path, ffmpeg_dir=ffmpeg_dir,
                                control=control.child(0.0, 0.3))
            (work / "crop.txt").write_text(
                _crop_commands(points, even_w, crop_width, info.duration), encoding="ascii")
            graph = (f"[0:v]crop={even_w}:{even_h}:0:0,sendcmd=f=crop.txt,"
                     f"crop={crop_width}:{even_h}:{(even_w - crop_width) // 2}:0,"
                     f"scale={WIDTH}:{HEIGHT}")
        else:
            graph = (f"[0:v]split[bg][fg];"
                     f"[bg]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
                     f"crop={WIDTH}:{HEIGHT},boxblur=30:2[back];"
                     f"[fg]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease[front];"
                     f"[back][front]overlay=(W-w)/2:(H-h)/2")
        graph += ",setsar=1"
        if subtitles_ass:
            (work / "subs.ass").write_text(subtitles_ass, encoding="utf-8")
            graph += ",ass=subs.ass"
        temp = partial_path(output)
        try:
            run_ffmpeg(["-y", "-i", info.path, "-filter_complex", graph + "[v]",
                        "-map", "[v]", "-map", "0:a:0?",
                        *video_args(encoder, quality, ffmpeg_dir),
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-movflags", "+faststart", temp],
                       ffmpeg_dir=ffmpeg_dir, duration=info.duration, cwd=work,
                       control=control.child(0.3, 0.7))
            os.replace(temp, output)
        finally:
            temp.unlink(missing_ok=True)
    return output


def make_shorts(source, output_dir, *, length=30, count=3, layout="track",
                remove_silence=True, silence_db=-35.0, min_silence=0.7, transcript=None, style=None, hook="",
                encoder="auto", quality=20, ffmpeg_dir="",
                control: JobControl | None = None) -> list[ShortResult]:
    """Create up to `count` Shorts. Existing files are never overwritten."""
    from zervx_ai_editor.subtitle_engine.formats import Style, to_ass

    control = control or JobControl()
    if length not in DURATIONS:
        raise MediaError(f"Length must be one of {DURATIONS} seconds.")
    info = probe(source, ffmpeg_dir)
    output_dir = Path(output_dir)
    moments = find_highlights(info.path, length, count, transcript=transcript,
                              ffmpeg_dir=ffmpeg_dir, control=control.child(0.0, 0.2))
    silences = []
    if remove_silence:
        silences = detect_silence(info.path, silence_db, min_silence, ffmpeg_dir=ffmpeg_dir,
                                  control=control.child(0.2, 0.1))
    results, used = [], []
    share = 0.7 / max(1, len(moments))
    for number, moment in enumerate(moments, 1):
        keep = plan_ranges(info.duration, silences, moment.start, length, used)
        # Skip leftovers: a clip squeezed between earlier ones is not worth keeping.
        if not keep or (used and sum(e - s for s, e in keep) < length / 2):
            continue
        used += keep
        name = f"{info.path.stem} short {length}s {number}"
        output, extra = output_dir / f"{name}.mp4", 2
        while output.exists():
            output, extra = output_dir / f"{name} ({extra}).mp4", extra + 1
        step = control.child(0.3 + (number - 1) * share, share)
        output_dir.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix=".zervx-", dir=output_dir))
        try:
            clip = export_segments(info.path, keep, work / "clip.mkv", encoder=encoder,
                                   quality=max(0, quality - 4), ffmpeg_dir=ffmpeg_dir,
                                   control=step.child(0.0, 0.4))
            lines = remap(transcript, keep) if transcript else []
            ass = ""
            if lines or hook:
                ass = to_ass(lines, style or Style(), WIDTH, HEIGHT, hook=hook)
            render_vertical(clip, output, layout=layout, subtitles_ass=ass, encoder=encoder,
                            quality=quality, ffmpeg_dir=ffmpeg_dir,
                            control=step.child(0.4, 0.6))
        finally:
            shutil.rmtree(work, ignore_errors=True)
        results.append(ShortResult(output, keep[0][0], keep[-1][1], moment.reasons))
    control.progress(1.0)
    return results
