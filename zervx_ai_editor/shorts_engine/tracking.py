"""Decide where the 9:16 window should look: faces first, then movement, else centre."""
from functools import lru_cache
from pathlib import Path

import numpy as np

from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.stream import gray_frames

SAMPLE_FPS = 2.0


@lru_cache(maxsize=1)
def _face_detector():
    """OpenCV's bundled detector. Returns None when OpenCV or its data is missing."""
    try:
        import cv2
        file = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        # Read through memory so non-English install paths also work on Windows.
        storage = cv2.FileStorage(file.read_text(encoding="utf-8"),
                                  cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY)
        detector = cv2.CascadeClassifier()
        if not detector.read(storage.getFirstTopLevelNode()):
            return None
        return detector
    except (ImportError, AttributeError, OSError):
        return None


def _focus(frame, previous) -> float | None:
    """Horizontal focus point from 0 (left) to 1 (right), or None if nothing stands out."""
    detector = _face_detector()
    if detector is not None:
        faces = detector.detectMultiScale(frame, 1.1, 5, minSize=(24, 24))
        if len(faces):
            x, _, w, _ = max(faces, key=lambda f: f[2] * f[3])
            return float((x + w / 2) / frame.shape[1])
    if previous is None:
        return None
    change = np.abs(frame.astype(np.int16) - previous.astype(np.int16))
    change[change < 18] = 0
    columns = change.sum(axis=0).astype(np.float64)
    if columns.sum() < frame.size * 0.3:
        return None
    return float((columns * np.arange(columns.size)).sum() / columns.sum() / (columns.size - 1))


def smooth(points, max_speed: float = 0.15, deadzone: float = 0.04):
    """Turn noisy (time, x) targets into calm camera movement."""
    path, current, last_time = [], None, 0.0
    for time, target in points:
        if current is None:
            current = 0.5 if target is None else target
        elif target is not None and abs(target - current) > deadzone:
            step = max_speed * (time - last_time)
            current += float(np.clip((target - current) * 0.6, -step, step))
        path.append((time, current))
        last_time = time
    return path


def focus_path(video, *, ffmpeg_dir="", control: JobControl | None = None):
    points, previous = [], None
    for time, frame in gray_frames(video, fps=SAMPLE_FPS, width=480, height=270,
                                   ffmpeg_dir=ffmpeg_dir, control=control):
        points.append((time, _focus(frame, previous)))
        previous = frame.copy()
    # The first frame has nothing to compare with: borrow the first real target.
    first = next((x for _, x in points if x is not None), 0.5)
    if points and points[0][1] is None:
        points[0] = (points[0][0], first)
    return smooth(points)
