"""Automatic edit: remove pauses, add dip transitions and punch-in zooms on highlights."""
import os
import shutil
import tempfile
from pathlib import Path

from zervx_ai_editor.ai_engine.highlights import find_highlights
from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.analysis import detect_silence, keep_ranges
from zervx_ai_editor.video_engine.editor import export_segments
from zervx_ai_editor.video_engine.encoders import video_args
from zervx_ai_editor.video_engine.ffmpeg import partial_path, run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe


def timeline_position(time: float, keep) -> float:
    """Where a source time lands after only the `keep` ranges remain."""
    offset = 0.0
    for start, end in keep:
        if time < end:
            return offset + max(0.0, time - start)
        offset += end - start
    return offset


def apply_zooms(source, output, zooms, *, amount=0.12, ramp=0.4, encoder="auto", quality=20,
                ffmpeg_dir="", control: JobControl | None = None) -> Path:
    """Gently zoom into the centre during each (start, end) range. Audio is copied."""
    info = probe(source, ffmpeg_dir)
    output = Path(output).resolve()
    if output.exists() and os.path.samefile(output, info.path):
        raise MediaError("The output must not overwrite the source video.")
    width, height = info.width // 2 * 2, info.height // 2 * 2
    fps = round(info.fps, 3) if 1 <= info.fps <= 240 else 30
    # "it" is the input time in seconds inside zoompan.
    steps = "+".join(f"clip(min(it-{s:.3f},{e:.3f}-it)/{ramp},0,1)" for s, e in zooms) or "0"
    graph = (f"fps={fps},zoompan=z='1+{amount}*min(1,{steps})':d=1:s={width}x{height}:"
             f"fps={fps}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',setsar=1")
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = partial_path(output)
    try:
        run_ffmpeg(["-y", "-i", info.path, "-map", "0:v:0", "-map", "0:a?", "-vf", graph,
                    *video_args(encoder, quality, ffmpeg_dir), "-c:a", "copy", temp],
                   ffmpeg_dir=ffmpeg_dir, duration=info.duration, control=control)
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    return output


def auto_edit(source, output, *, remove_silence=True, zoom=True, transition=0.15,
              noise_db=-35.0, min_silence=0.7, encoder="auto", quality=20, ffmpeg_dir="",
              control: JobControl | None = None) -> Path:
    control = control or JobControl()
    info = probe(source, ffmpeg_dir)
    keep = [(0.0, info.duration)]
    if remove_silence:
        silences = detect_silence(info.path, noise_db, min_silence, ffmpeg_dir=ffmpeg_dir,
                                  control=control.child(0.0, 0.1))
        keep = keep_ranges(info.duration, silences)
        if not keep:
            raise MediaError("The whole video is below the silence level.")
    zooms = []
    if zoom:
        count = max(1, min(8, int(info.duration // 60) + 1))
        for moment in find_highlights(info.path, 4, count, ffmpeg_dir=ffmpeg_dir,
                                      control=control.child(0.1, 0.2)):
            start = timeline_position(moment.start, keep)
            end = timeline_position(moment.end, keep)
            if end - start >= 1:
                zooms.append((start, end))
    output = Path(output).resolve()
    if output.exists() and os.path.samefile(output, info.path):
        raise MediaError("The output must not overwrite the source video.")
    output.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".zervx-", dir=output.parent))
    try:
        cut = export_segments(info.path, keep, work / "cut.mkv" if zooms else output,
                              transition=transition, encoder=encoder,
                              quality=max(0, quality - 4) if zooms else quality,
                              ffmpeg_dir=ffmpeg_dir,
                              control=control.child(0.3, 0.4 if zooms else 0.7))
        if not zooms:
            return cut
        return apply_zooms(cut, output, zooms, encoder=encoder, quality=quality,
                           ffmpeg_dir=ffmpeg_dir, control=control.child(0.7, 0.3))
    finally:
        shutil.rmtree(work, ignore_errors=True)
