"""Automatic pause removal: detect silence, then export everything else."""
from pathlib import Path

from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.analysis import detect_silence, keep_ranges
from zervx_ai_editor.video_engine.editor import export_segments
from zervx_ai_editor.video_engine.probe import probe


def remove_pauses(source, output, *, noise_db=-35.0, min_silence=0.7, encoder="auto",
                  quality=20, ffmpeg_dir="", control: JobControl | None = None) -> Path:
    control = control or JobControl()
    info = probe(source, ffmpeg_dir)
    silences = detect_silence(source, noise_db, min_silence, ffmpeg_dir=ffmpeg_dir,
                              control=control.child(0.0, 0.2))
    keep = keep_ranges(info.duration, silences)
    if not keep:
        raise MediaError("The whole video is below the silence level. Lower it and retry.")
    return export_segments(source, keep, output, encoder=encoder, quality=quality,
                           ffmpeg_dir=ffmpeg_dir, control=control.child(0.2, 0.8))
