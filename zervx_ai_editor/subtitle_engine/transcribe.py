"""Local speech-to-text with Faster-Whisper (English and Arabic), and burn-in."""
import importlib.util
import os
import tempfile
from pathlib import Path

from zervx_ai_editor.core.errors import MediaError, ZervxError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.subtitle_engine.formats import STYLES, Style, to_ass, to_srt
from zervx_ai_editor.subtitle_engine.model import Segment, Word
from zervx_ai_editor.video_engine.encoders import video_args
from zervx_ai_editor.video_engine.ffmpeg import partial_path, run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe

MODELS = ("tiny", "base", "small", "medium", "large-v3")
LANGUAGES = {"Auto": None, "English": "en", "Arabic": "ar"}


class SpeechModelError(ZervxError):
    pass


def available() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def _load(model, model_dir, allow_download, device):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise SpeechModelError(
            "Speech recognition is not installed. Run: pip install -r requirements-subtitles.txt"
        ) from exc
    compute = "float16" if device == "cuda" else "int8"
    return WhisperModel(model, device=device, compute_type=compute,
                        download_root=str(model_dir) if model_dir else None,
                        local_files_only=not allow_download)


def transcribe(path, *, language=None, model="small", model_dir=None, allow_download=False,
               device="auto", control: JobControl | None = None,
               loader=_load) -> list[Segment]:
    """Transcribe on this computer. Internet is only used to fetch a model once."""
    control = control or JobControl()
    if model not in MODELS:
        raise SpeechModelError(f"Model must be one of: {', '.join(MODELS)}")
    devices = ("cuda", "cpu") if device == "auto" else (device,)
    failure = None
    for choice in devices:
        control.checkpoint()
        try:
            engine = loader(model, model_dir, allow_download, choice)
            raw, meta = engine.transcribe(str(path), language=language,
                                          word_timestamps=True, vad_filter=True)
            result = []
            for item in raw:        # lazy: the GPU can still fail while iterating
                control.checkpoint()
                words = tuple(Word(w.start, w.end, w.word.strip())
                              for w in (item.words or []) if w.word.strip())
                if item.text.strip():
                    result.append(Segment(item.start, item.end, item.text.strip(), words))
                if getattr(meta, "duration", 0):
                    control.progress(item.end / meta.duration)
            control.progress(1.0)
            return result
        except ZervxError:
            raise
        except Exception as exc:    # CUDA/model errors have no common base class
            failure = exc
    hint = "" if allow_download else " If the model is not downloaded yet, allow the download."
    raise SpeechModelError(f"Speech recognition failed: {failure}.{hint}")


def save_srt(segments, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_srt(segments), encoding="utf-8-sig")
    return path


def save_ass(segments, path, width, height, style: Style | None = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_ass(segments, style or STYLES["Bold Pop"], width, height),
                    encoding="utf-8-sig")
    return path


def burn_subtitles(video, segments, output, *, style: Style | None = None, encoder="auto",
                   quality=20, ffmpeg_dir="", control: JobControl | None = None) -> Path:
    info = probe(video, ffmpeg_dir)
    output = Path(output).resolve()
    if output.exists() and os.path.samefile(output, info.path):
        raise MediaError("The output must not overwrite the source video.")
    if not segments:
        raise MediaError("There are no subtitles to add.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".zervx-", dir=output.parent) as work:
        width, height = info.width // 2 * 2, info.height // 2 * 2
        save_ass(segments, Path(work) / "subs.ass", width, height, style)
        temp = partial_path(output)
        try:
            run_ffmpeg(["-y", "-i", info.path, "-map", "0:v:0", "-map", "0:a?",
                        "-vf", f"crop={width}:{height},ass=subs.ass",
                        *video_args(encoder, quality, ffmpeg_dir), "-c:a", "aac", temp],
                       ffmpeg_dir=ffmpeg_dir, duration=info.duration, control=control,
                       cwd=work)
            os.replace(temp, output)
        finally:
            temp.unlink(missing_ok=True)
    return output
