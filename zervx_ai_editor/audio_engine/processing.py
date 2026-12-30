"""Clean, level and mix audio with FFmpeg. Video is copied when the output allows it."""
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.encoders import video_args
from zervx_ai_editor.video_engine.ffmpeg import partial_path, run_ffmpeg
from zervx_ai_editor.video_engine.probe import MediaInfo, probe


# Video that can be copied into MP4; anything else is re-encoded to H.264.
MP4_VIDEO = ("h264", "hevc", "mpeg4", "av1", "vp9")


@dataclass(frozen=True)
class AudioOptions:
    denoise: bool = True
    voice: bool = True
    normalise: bool = True
    target_lufs: float = -14.0
    fade_in: float = 0.0
    fade_out: float = 0.0


def _prepare(source, output, ffmpeg_dir) -> tuple[MediaInfo, Path]:
    info = probe(source, ffmpeg_dir)
    output = Path(output).resolve()
    if output.suffix.lower() not in (".mp4", ".mkv"):
        raise MediaError("Export to an .mp4 or .mkv file.")
    if output == info.path or (output.exists() and os.path.samefile(output, info.path)):
        raise MediaError("The output must not overwrite the source video.")
    output.parent.mkdir(parents=True, exist_ok=True)
    return info, output


def _write(args, output, info, ffmpeg_dir, control):
    temp = partial_path(output)
    try:
        picture = ["-c:v", "copy"]
        if output.suffix.lower() == ".mp4" and info.video_codec not in MP4_VIDEO:
            picture = [*video_args("auto", 20, ffmpeg_dir),
                       "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
        run_ffmpeg(["-y", *args, *picture, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-t", f"{info.duration:.3f}", temp],
                   ffmpeg_dir=ffmpeg_dir, duration=info.duration, control=control)
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    return output


def _cleanup_filters(options: AudioOptions) -> list[str]:
    filters = []
    if options.voice:
        filters += ["highpass=f=80", "lowpass=f=14000"]
    if options.denoise:
        filters.append("afftdn=nr=12:nf=-30")
    if options.voice:
        filters += ["equalizer=f=3000:t=q:w=1:g=3",
                    "acompressor=threshold=-20dB:ratio=3:attack=10:release=200"]
    return filters


def enhance(source, output, options: AudioOptions = AudioOptions(), *, ffmpeg_dir="",
            control: JobControl | None = None) -> Path:
    """Denoise, sharpen speech and normalise loudness (two passes) on the first track."""
    control = control or JobControl()
    info, output = _prepare(source, output, ffmpeg_dir)
    if not info.audio_tracks:
        raise MediaError("This video has no audio.")
    filters = _cleanup_filters(options)
    if options.normalise:
        base = f"loudnorm=I={options.target_lufs}:TP=-1.5:LRA=11"
        log = run_ffmpeg(["-i", info.path, "-map", "0:a:0", "-af",
                          ",".join([*filters, base + ":print_format=json"]), "-f", "null", "-"],
                         ffmpeg_dir=ffmpeg_dir, loglevel="info", duration=info.duration,
                         control=control.child(0.0, 0.4))
        found = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", log)
        stats = json.loads(found.group()) if found else {}
        if "inf" not in str(stats.get("input_i", "inf")):     # pure silence: skip
            filters.append(
                f"{base}:measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
                f":measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}"
                f":offset={stats['target_offset']}:linear=true")
    if options.fade_in > 0:
        filters.append(f"afade=t=in:d={options.fade_in}")
    if options.fade_out > 0:
        start = max(0.0, info.duration - options.fade_out)
        filters.append(f"afade=t=out:st={start:.3f}:d={options.fade_out}")
    return _write(["-i", info.path, "-map", "0:v:0", "-map", "0:a:0",
                   "-af", ",".join(filters or ["anull"])],
                  output, info, ffmpeg_dir, control.child(0.4, 0.6))


def add_music(source, music, output, *, rights_confirmed: bool, volume: float = 0.25,
              ducking: bool = True, fade: float = 2.0, ffmpeg_dir="",
              control: JobControl | None = None) -> Path:
    """Loop music under the video and lower it while the original audio is loud."""
    if not rights_confirmed:
        raise MediaError("Confirm that you have the right to use this music first.")
    info, output = _prepare(source, output, ffmpeg_dir)
    music = Path(music).resolve()
    if not music.is_file():
        raise MediaError(f"Music file not found: {music}")
    fade = min(fade, info.duration / 2)
    bed = (f"[1:a:0]aformat=sample_rates=48000:channel_layouts=stereo,volume={float(volume)},"
           f"atrim=0:{info.duration:.3f},afade=t=in:d={fade},"
           f"afade=t=out:st={info.duration - fade:.3f}:d={fade}[m]")
    if not info.audio_tracks:
        graph = bed + ";[m]anull[a]"
    else:
        voice = "[0:a:0]aformat=sample_rates=48000:channel_layouts=stereo"
        if ducking:
            graph = (f"{voice},asplit[v][key];{bed};[m][key]sidechaincompress="
                     "threshold=0.03:ratio=6:attack=20:release=400[d];"
                     "[v][d]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]")
        else:
            graph = (f"{voice}[v];{bed};[v][m]amix=inputs=2:duration=first:normalize=0,"
                     "alimiter=limit=0.95[a]")
    return _write(["-i", info.path, "-stream_loop", "-1", "-i", music, "-filter_complex",
                   graph, "-map", "0:v:0", "-map", "[a]"], output, info, ffmpeg_dir, control)


def add_effects(source, effects, output, *, rights_confirmed: bool, ffmpeg_dir="",
                control: JobControl | None = None) -> Path:
    """Mix in sound effects; `effects` is a list of (seconds, file)."""
    if not rights_confirmed:
        raise MediaError("Confirm that you have the right to use these sounds first.")
    info, output = _prepare(source, output, ffmpeg_dir)
    if not effects:
        raise MediaError("Add at least one sound effect.")
    inputs, chains, labels = [], [], []
    for number, (time, file) in enumerate(effects, 1):
        if not Path(file).is_file() or not 0 <= time < info.duration:
            raise MediaError(f"Sound effect {number} has a missing file or a time outside "
                             "the video.")
        inputs += ["-i", Path(file).resolve()]
        chains.append(f"[{number}:a:0]aformat=sample_rates=48000:channel_layouts=stereo,"
                      f"adelay={int(time * 1000)}:all=1[e{number}]")
        labels.append(f"[e{number}]")
    base = ("[0:a:0]aformat=sample_rates=48000:channel_layouts=stereo[b]" if info.audio_tracks
            else f"anullsrc=r=48000:cl=stereo,atrim=0:{info.duration:.3f}[b]")
    graph = ";".join([base, *chains]) + (
        f";[b]{''.join(labels)}amix=inputs={len(labels) + 1}:duration=first:normalize=0,"
        "alimiter=limit=0.95[a]")
    return _write(["-i", info.path, *inputs, "-filter_complex", graph, "-map", "0:v:0",
                   "-map", "[a]"], output, info, ffmpeg_dir, control)
