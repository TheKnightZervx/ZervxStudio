"""Cut and join segments and export. The source file is only ever read.

Each segment is re-encoded for frame-accurate cuts, with uncompressed audio in the
intermediate files so that joins do not drift out of sync.
"""
import math
import os
import tempfile
from pathlib import Path

from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.encoders import video_args
from zervx_ai_editor.video_engine.ffmpeg import partial_path, run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe

RESOLUTIONS = {"source": None, "2160p": 2160, "1440p": 1440, "1080p": 1080, "720p": 720}


def export_segments(source, segments, output, *, resolution="source", encoder="auto",
                    quality=20, transition=0.0, ffmpeg_dir="", control: JobControl | None = None) -> Path:
    """Write the (start, end) segments of `source`, in order, to an MP4 or MKV."""
    control = control or JobControl()
    info = probe(source, ffmpeg_dir)
    output = Path(output).resolve()
    if output.suffix.lower() not in (".mp4", ".mkv"):
        raise MediaError("Export to an .mp4 or .mkv file.")
    if output == info.path or (output.exists() and os.path.samefile(output, info.path)):
        raise MediaError("The output must not overwrite the source video.")
    if resolution not in RESOLUTIONS:
        raise MediaError(f"Resolution must be one of: {', '.join(RESOLUTIONS)}")
    cuts = []
    for segment in segments:
        if not isinstance(segment, (list, tuple)) or len(segment) != 2:
            raise MediaError("Each export segment must contain a start and end time.")
        try:
            start, end = float(segment[0]), float(segment[1])
        except (TypeError, ValueError) as exc:
            raise MediaError("Export segment times must be numbers.") from exc
        if not math.isfinite(start) or not math.isfinite(end) or end <= start:
            raise MediaError("Export segment times must be finite and end after start.")
        start, end = max(0.0, start), min(info.duration, end)
        if end - start >= 0.05:
            cuts.append((start, end))
    if not cuts:
        raise MediaError("There is nothing to export: no valid segments.")

    height = RESOLUTIONS[resolution]
    # H.264 with yuv420p needs even dimensions. A preset names the short side.
    if height is None:
        scale = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    elif info.width >= info.height:
        scale = f"scale=-2:{height}"
    else:
        scale = f"scale={height}:-2"
    codec = video_args(encoder, quality, ffmpeg_dir)
    total = sum(end - start for start, end in cuts)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".zervx-", dir=output.parent) as work:
        work = Path(work)
        done = 0.0
        for index, (start, end) in enumerate(cuts):
            part = control.child(done / total * 0.9, (end - start) / total * 0.9)
            picture, sound = scale, []
            length = end - start
            fade = min(transition, length / 3)
            if fade > 0 and len(cuts) > 1:      # dip through black between segments
                fades, audio = [], []
                if index > 0:
                    fades.append(f"fade=t=in:d={fade:.3f}")
                    audio.append(f"afade=t=in:d={fade:.3f}")
                if index < len(cuts) - 1:
                    fades.append(f"fade=t=out:st={length - fade:.3f}:d={fade:.3f}")
                    audio.append(f"afade=t=out:st={length - fade:.3f}:d={fade:.3f}")
                picture = ",".join([scale, *fades])
                sound = ["-af", ",".join(audio)]
            run_ffmpeg(["-y", "-ss", f"{start:.3f}", "-i", info.path,
                        "-t", f"{end - start:.3f}", "-map", "0:v:0", "-map", "0:a?",
                        "-vf", picture, *sound, *codec, "-c:a", "pcm_s16le",
                        work / f"part{index:05d}.mkv"],
                       ffmpeg_dir=ffmpeg_dir, duration=end - start, control=part)
            done += end - start
        listing = work / "parts.txt"
        listing.write_text("".join(f"file 'part{i:05d}.mkv'\n" for i in range(len(cuts))),
                           encoding="ascii")
        temp = partial_path(output)
        try:
            run_ffmpeg(["-y", "-f", "concat", "-safe", "0", "-i", listing, "-map", "0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", temp],
                       ffmpeg_dir=ffmpeg_dir, control=control)
            os.replace(temp, output)
        finally:
            temp.unlink(missing_ok=True)
    control.progress(1.0)
    return output
