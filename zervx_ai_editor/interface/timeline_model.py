"""Editable, dependency-free timeline clip model.

Source in/out points are kept separately from timeline position. Reordering
clips closes gaps because the current exporter concatenates source segments.
"""
import math
from dataclasses import dataclass
from uuid import uuid4


@dataclass
class Clip:
    source_start: float
    source_end: float
    timeline_start: float
    id: str

    @property
    def duration(self):
        return self.source_end - self.source_start

    @property
    def timeline_end(self):
        return self.timeline_start + self.duration


class TimelineModel:
    """Ordered clips with validated trim, split, move, and delete operations."""

    def __init__(self, duration=0.0):
        try:
            duration = float(duration)
        except (TypeError, ValueError) as exc:
            raise ValueError("Source duration must be a number.") from exc
        if not math.isfinite(duration):
            raise ValueError("Source duration must be finite.")
        self.duration = max(0.0, duration)
        self.clips = []
        self._undo_stack = []
        self._redo_stack = []
        if self.duration:
            self.clips.append(Clip(0.0, self.duration, 0.0, uuid4().hex))

    def _snapshot(self):
        return [(clip.source_start, clip.source_end, clip.id) for clip in self.clips]

    def _record_edit(self):
        self._undo_stack.append(self._snapshot())
        self._redo_stack.clear()

    def _restore(self, snapshot):
        self.clips = [
            Clip(start, end, 0.0, clip_id)
            for start, end, clip_id in snapshot
        ]
        self._reflow()

    @property
    def can_undo(self):
        return bool(self._undo_stack)

    @property
    def can_redo(self):
        return bool(self._redo_stack)

    def undo(self):
        if not self._undo_stack:
            return False
        self._redo_stack.append(self._snapshot())
        self._restore(self._undo_stack.pop())
        return True

    def redo(self):
        if not self._redo_stack:
            return False
        self._undo_stack.append(self._snapshot())
        self._restore(self._redo_stack.pop())
        return True

    @property
    def timeline_duration(self):
        """Total edited duration, independent of the original source duration."""
        return sum(clip.duration for clip in self.clips)

    def source_time_at(self, timeline_time):
        """Map an edited-timeline position to source time, or None outside clips."""
        try:
            point = float(timeline_time)
        except (TypeError, ValueError) as exc:
            raise ValueError("Timeline position must be a number.") from exc
        if not math.isfinite(point):
            raise ValueError("Timeline position must be finite.")
        for clip in self.clips:
            if clip.timeline_start <= point < clip.timeline_end:
                return clip.source_start + point - clip.timeline_start
        return None

    def source_range_to_timeline_ranges(self, source_start, source_end):
        """Map a source-time range onto every matching edited timeline clip."""
        try:
            start, end = float(source_start), float(source_end)
        except (TypeError, ValueError) as exc:
            raise ValueError("Source range values must be numbers.") from exc
        if not math.isfinite(start) or not math.isfinite(end):
            raise ValueError("Source range values must be finite.")
        if end <= start:
            return []
        ranges = []
        for clip in self.clips:
            overlap_start = max(start, clip.source_start)
            overlap_end = min(end, clip.source_end)
            if overlap_end > overlap_start:
                timeline_start = clip.timeline_start + overlap_start - clip.source_start
                timeline_end = clip.timeline_start + overlap_end - clip.source_start
                ranges.append((timeline_start, timeline_end))
        return ranges

    def source_time_positions(self, source_time):
        """Return edited-timeline positions where a source timestamp is visible."""
        try:
            point = float(source_time)
        except (TypeError, ValueError) as exc:
            raise ValueError("Source time must be a number.") from exc
        if not math.isfinite(point):
            raise ValueError("Source time must be finite.")
        return [
            clip.timeline_start + point - clip.source_start
            for clip in self.clips
            if clip.source_start <= point < clip.source_end
        ]

    def _clip(self, clip_id):
        for clip in self.clips:
            if clip.id == clip_id:
                return clip
        raise KeyError(clip_id)

    def _sort(self):
        self.clips.sort(key=lambda clip: clip.timeline_start)

    def _reflow(self):
        position = 0.0
        for clip in self.clips:
            clip.timeline_start = position
            position += clip.duration

    def _validate_source_range(self, start, end):
        if isinstance(start, bool) or isinstance(end, bool):
            raise ValueError("Clip times must be numbers, not booleans.")
        try:
            start, end = float(start), float(end)
        except (TypeError, ValueError) as exc:
            raise ValueError("Clip times must be numbers.") from exc
        if (not math.isfinite(start) or not math.isfinite(end) or start < 0
                or end > self.duration or end - start < 0.05):
            raise ValueError("Clip range must be at least 0.05 seconds and inside the source.")
        return start, end

    def trim(self, clip_id, source_start=None, source_end=None):
        clip = self._clip(clip_id)
        old_start, old_end = clip.source_start, clip.source_end
        start = old_start if source_start is None else source_start
        end = old_end if source_end is None else source_end
        start, end = self._validate_source_range(start, end)
        if (start, end) == (old_start, old_end):
            return clip
        self._record_edit()
        old_timeline_end = clip.timeline_end
        clip.source_start, clip.source_end = start, end
        delta = clip.timeline_end - old_timeline_end
        for other in self.clips:
            if other.id != clip.id and other.timeline_start >= old_timeline_end:
                other.timeline_start += delta
        self._sort()
        return clip

    def split(self, clip_id, source_time):
        clip = self._clip(clip_id)
        try:
            point = float(source_time)
        except (TypeError, ValueError) as exc:
            raise ValueError("Split point must be a number.") from exc
        if not math.isfinite(point):
            raise ValueError("Split point must be finite.")
        if point - clip.source_start < 0.05 or clip.source_end - point < 0.05:
            raise ValueError("Split point must leave at least 0.05 seconds on each side.")
        self._record_edit()
        right = Clip(point, clip.source_end,
                     clip.timeline_start + point - clip.source_start, uuid4().hex)
        clip.source_end = point
        self.clips.append(right)
        self._sort()
        self._reflow()
        return right

    def move(self, clip_id, timeline_start):
        """Move a clip to the requested timeline position and close all gaps."""
        clip = self._clip(clip_id)
        try:
            position = float(timeline_start)
        except (TypeError, ValueError) as exc:
            raise ValueError("Timeline position must be a number.") from exc
        if not math.isfinite(position):
            raise ValueError("Timeline position must be finite.")
        if position < 0:
            raise ValueError("A clip cannot start before timeline zero.")
        ordered = sorted(self.clips, key=lambda item: item.timeline_start)
        ordered.remove(clip)
        index = sum(item.timeline_start < position for item in ordered)
        ordered.insert(index, clip)
        if ordered == self.clips:
            return clip
        self._record_edit()
        self.clips = ordered
        self._reflow()
        return clip

    def delete(self, clip_id):
        clip = self._clip(clip_id)
        self._record_edit()
        self.clips.remove(clip)
        self._reflow()
        return clip

    def set_segments(self, segments):
        """Replace the edit with validated source ranges in the supplied order."""
        clips = []
        for segment in segments:
            if not isinstance(segment, (list, tuple)) or len(segment) != 2:
                raise ValueError("Each timeline segment must contain a source start and end.")
            start, end = self._validate_source_range(*segment)
            clips.append(Clip(start, end, 0.0, uuid4().hex))
        self._record_edit()
        self.clips = clips
        self._reflow()

    def playback_segments_from(self, timeline_time=0.0):
        """Return source ranges in playback order, clipped to the playhead.

        Each pair is (source_start, source_end). Timeline gaps are not
        represented because this editor currently ripples clips together.
        """
        if isinstance(timeline_time, bool):
            raise ValueError("Timeline position must be a number.")
        try:
            point = float(timeline_time)
        except (TypeError, ValueError) as exc:
            raise ValueError("Timeline position must be a number.") from exc
        if not math.isfinite(point) or point < 0:
            raise ValueError("Timeline position must be finite and non-negative.")
        result = []
        for clip in self.clips:
            if clip.timeline_end <= point:
                continue
            offset = max(0.0, point - clip.timeline_start)
            source_start = clip.source_start + offset
            if source_start < clip.source_end:
                result.append((source_start, clip.source_end))
        return result

    def export_segments(self):
        """Return source ranges in timeline order for the current edit."""
        return [(clip.source_start, clip.source_end) for clip in self.clips]
