"""Pick good frames and compose 1280x720 thumbnails. Edit the spec and render again."""
import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.shorts_engine.tracking import _face_detector
from zervx_ai_editor.subtitle_engine.formats import Style, to_ass
from zervx_ai_editor.subtitle_engine.model import Segment
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg
from zervx_ai_editor.video_engine.probe import probe
from zervx_ai_editor.video_engine.stream import gray_frames

SIZE = (1280, 720)


@dataclass
class ThumbnailSpec:
    text: str = ""
    position: str = "bottom"       # bottom | middle | top
    font: str = "Arial"
    text_size: int = 110
    text_color: str = "#FFFFFF"
    outline_color: str = "#3B0764"
    contrast: float = 1.15
    saturation: float = 1.25
    brightness: float = 1.0
    vignette: float = 0.35


def frame_score(frame: np.ndarray) -> float:
    """Sharp, contrasted, well-exposed frames with faces score higher."""
    image = frame.astype(np.float32)
    sharp = np.abs(np.diff(image, axis=0)).mean() + np.abs(np.diff(image, axis=1)).mean()
    exposure = 1 - abs(image.mean() - 125) / 125
    score = sharp * 2 + image.std() * 0.5 + exposure * 30
    detector = _face_detector()
    if detector is not None and len(detector.detectMultiScale(frame, 1.1, 5)):
        score += 40
    return float(score)


def best_frames(video, count: int = 3, *, ffmpeg_dir="", control: JobControl | None = None):
    """Return times of good frames that are spread across the video."""
    info = probe(video, ffmpeg_dir)
    fps = min(2.0, max(0.05, 600 / info.duration))        # at most ~600 samples
    scored = [(frame_score(f), t) for t, f in gray_frames(
        info.path, fps=fps, width=480, height=270, ffmpeg_dir=ffmpeg_dir, control=control)]
    if not scored:
        raise MediaError("No frames could be read from this video.")
    gap, chosen = info.duration / (count * 2), []
    for _, time in sorted(scored, key=lambda s: -s[0]):
        if all(abs(time - other) >= gap for other in chosen):
            chosen.append(min(time, max(0.0, info.duration - 0.1)))
        if len(chosen) == count:
            break
    return chosen


def extract_frame(video, time: float, output, *, ffmpeg_dir="",
                  control: JobControl | None = None) -> Path:
    run_ffmpeg(["-y", "-ss", f"{time:.3f}", "-i", Path(video).resolve(), "-frames:v", "1",
                "-update", "1", Path(output).resolve()], ffmpeg_dir=ffmpeg_dir,
               control=control)
    if not Path(output).is_file() or not Path(output).stat().st_size:
        raise MediaError(f"No picture at {time:.1f}s.")
    return Path(output)


def _vignette(image: Image.Image, strength: float) -> Image.Image:
    y, x = np.ogrid[-1:1:image.height * 1j, -1:1:image.width * 1j]
    shade = 1 - np.clip((x ** 2 + y ** 2 - 0.4) / 1.6, 0, 1) * strength
    pixels = np.asarray(image, np.float32) * shade[..., None]
    return Image.fromarray(pixels.clip(0, 255).astype(np.uint8))


def render(frame, output, spec: ThumbnailSpec | None = None, *, ffmpeg_dir="") -> Path:
    """Compose a thumbnail from a picture file. Writes .jpg or .png under 2 MB if JPG."""
    spec = spec or ThumbnailSpec()
    output = Path(output).resolve()
    if output.suffix.lower() not in (".jpg", ".jpeg", ".png"):
        raise MediaError("Export a .jpg or .png thumbnail.")
    if output == Path(frame).resolve():
        raise MediaError("The output must not overwrite the source picture.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(frame) as source:
        image = ImageOps.fit(source.convert("RGB"), SIZE, Image.LANCZOS)
    for enhancer, amount in ((ImageEnhance.Contrast, spec.contrast),
                             (ImageEnhance.Color, spec.saturation),
                             (ImageEnhance.Brightness, spec.brightness)):
        image = enhancer(image).enhance(amount)
    image = _vignette(image, spec.vignette)
    ImageDraw.Draw(image).rectangle([0, 0, SIZE[0] - 1, SIZE[1] - 1], outline="#7C3AED", width=8)
    with tempfile.TemporaryDirectory(prefix=".zervx-", dir=output.parent) as work:
        work = Path(work)
        if spec.text.strip():
            # libass shapes Arabic correctly on every system, unlike plain drawing.
            image.save(work / "base.png")
            style = Style(font=spec.font, size=spec.text_size, color=spec.text_color,
                          outline=spec.outline_color, position=spec.position,
                          animation="none", highlight_words=False)
            ass = to_ass([Segment(0, 10, spec.text.strip())], style, *SIZE)
            (work / "text.ass").write_text(ass, encoding="utf-8")
            run_ffmpeg(["-y", "-i", "base.png", "-vf", "ass=text.ass", "-frames:v", "1",
                        "-update", "1", "out.png"], ffmpeg_dir=ffmpeg_dir, cwd=work)
            with Image.open(work / "out.png") as drawn:
                image = drawn.convert("RGB")
        temp = work / ("final" + output.suffix.lower())
        if output.suffix.lower() == ".png":
            image.save(temp)
        else:
            for quality in (95, 88, 80, 70, 55):
                image.save(temp, quality=quality)
                if temp.stat().st_size <= 2_000_000:
                    break
        os.replace(temp, output)
    return output


def save_spec(spec: ThumbnailSpec, path) -> None:
    Path(path).write_text(json.dumps(asdict(spec), ensure_ascii=False, indent=2),
                          encoding="utf-8")


def load_spec(path) -> ThumbnailSpec:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return ThumbnailSpec(**{f.name: data[f.name] for f in fields(ThumbnailSpec) if f.name in data})
