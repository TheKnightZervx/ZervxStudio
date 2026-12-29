"""Find likely highlights from measurable signals: loudness, motion, cuts and words.

This is signal analysis, not understanding. It cannot judge humour or importance
and makes no promise about views.
"""
from dataclasses import dataclass

import numpy as np

from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.probe import probe
from zervx_ai_editor.video_engine.stream import audio_levels, gray_frames

WINDOW = 0.5
DURATIONS = (15, 30, 45, 60)
KEYWORDS = ("wow", "no way", "oh my", "let's go", "amazing", "insane", "haha", "important",
            "win", "secret", "واو", "مستحيل", "يا الله", "رهيب", "ههه", "مهم", "فوز", "سر")


@dataclass(frozen=True)
class Highlight:
    start: float
    end: float
    score: float
    reasons: tuple[str, ...]


def _normalise(values: np.ndarray) -> np.ndarray:
    """Scale to 0..1 between the 10th and 98th percentile; flat signals give zero."""
    if values.size == 0:
        return values
    low, high = np.percentile(values, [10, 98])
    if high - low < 1e-6:
        return np.zeros_like(values)
    return np.clip((values - low) / (high - low), 0, 1)


def _fit(values: np.ndarray, size: int) -> np.ndarray:
    out = np.zeros(size)
    out[:min(size, values.size)] = values[:size]
    return out


def analyse(path, *, transcript=None, ffmpeg_dir="", control: JobControl | None = None):
    """Return (duration, signals) with one value per half second."""
    control = control or JobControl()
    info = probe(path, ffmpeg_dir)
    size = max(1, int(np.ceil(info.duration / WINDOW)))

    audio = np.zeros(size)
    if info.audio_tracks:
        levels = audio_levels(info.path, window=WINDOW, ffmpeg_dir=ffmpeg_dir, control=control)
        audio = _fit(_normalise(levels), size)
    control.progress(0.4)

    motion, cuts, previous = np.zeros(size), np.zeros(size), None
    for time, frame in gray_frames(info.path, fps=1 / WINDOW, ffmpeg_dir=ffmpeg_dir,
                                   control=control):
        current = frame.astype(np.int16)
        index = min(size - 1, int(time / WINDOW))
        if previous is not None:
            change = float(np.mean(np.abs(current - previous)))
            if change > 40:       # a whole new picture: a cut rather than movement
                cuts[index] = 1
            else:
                motion[index] = change
        previous = current
        control.progress(0.4 + 0.6 * time / info.duration)

    words = np.zeros(size)
    for segment in transcript or []:
        if any(k in segment.text.lower() for k in KEYWORDS):
            words[int(segment.start / WINDOW):int(segment.end / WINDOW) + 1] = 1
    control.progress(1.0)
    return info.duration, {"loud audio": audio, "movement": _normalise(motion),
                           "scene changes": cuts, "key phrases": words}


WEIGHTS = {"loud audio": 0.45, "movement": 0.3, "scene changes": 0.1, "key phrases": 0.15}


def rank(duration: float, signals: dict, length: float, count: int = 3) -> list[Highlight]:
    """Choose up to `count` non-overlapping windows of `length` seconds."""
    if duration <= 0 or length <= 0 or count < 1:
        raise MediaError("Duration, length and count must be positive.")
    combined = sum(WEIGHTS[name] * values for name, values in signals.items())
    bins = min(len(combined), max(1, int(round(length / WINDOW))))
    sums = np.concatenate([[0], np.cumsum(combined)])
    means = (sums[bins:] - sums[:-bins]) / bins
    chosen, taken = [], np.zeros(len(combined), bool)
    for index in np.argsort(-means, kind="stable"):
        if len(chosen) == count:
            break
        if taken[index:index + bins].any():
            continue
        taken[index:index + bins] = True
        start = min(index * WINDOW, max(0.0, duration - length))
        reasons = tuple(name for name, values in signals.items()
                        if values[index:index + bins].mean() > values.mean() * 1.2 + 0.01)
        chosen.append(Highlight(float(start), float(min(duration, start + length)),
                                round(float(means[index]), 4), reasons))
    return chosen


def find_highlights(path, length=30, count=3, **kwargs) -> list[Highlight]:
    duration, signals = analyse(path, **kwargs)
    return rank(duration, signals, length, count)
