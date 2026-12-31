"""Video preview and editing timeline."""
import queue
import tempfile
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import customtkinter as ctk
from PIL import Image

from zervx_ai_editor.core.errors import ZervxError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.interface import theme
from zervx_ai_editor.interface.timeline_model import TimelineModel
from zervx_ai_editor.thumbnail_engine.thumbnails import extract_frame
from zervx_ai_editor.video_engine.playback import PreviewClock, pcm_blocks
from zervx_ai_editor.video_engine.probe import probe


class Preview(ctk.CTkFrame):
    """Displays still frames and decoded video playback without blocking Tk."""

    def __init__(self, master, app, size=(560, 315)):
        super().__init__(master, fg_color=theme.CARD)
        self.app, self.size, self.image = app, size, None
        self.on_notice = None
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="zervx-preview")
        self._pending = None
        self._pending_control = None
        self._poll_after_id = None
        self._closed = False
        self._request_id = 0
        self._play_stop = None
        self._play_thread = None
        self._play_queue = None
        self._play_session = None
        self._play_error = None
        self.label = ctk.CTkLabel(self, text="No picture yet", width=size[0], height=size[1],
                                  text_color=theme.MUTED)
        self.label.pack(padx=8, pady=8)

    def show_file(self, path) -> None:
        if self._closed:
            return
        with Image.open(path) as source:
            picture = source.convert("RGB")
        scale = min(self.size[0] / picture.width, self.size[1] / picture.height)
        shown = (max(1, int(picture.width * scale)), max(1, int(picture.height * scale)))
        self.image = ctk.CTkImage(light_image=picture, dark_image=picture, size=shown)
        self.label.configure(image=self.image, text="")

    def show_frame(self, video, time: float) -> None:
        if self._closed:
            return
        self.stop_playback()
        folder = self.app.ffmpeg_dir
        self._request_id += 1
        request_id = self._request_id
        if self._poll_after_id is not None:
            try:
                self.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        if self._pending_control is not None:
            self._pending_control.cancel()
        if self._pending is not None:
            self._pending.cancel()
        control = JobControl()
        self._pending_control = control

        def load():
            with tempfile.TemporaryDirectory() as temp:
                frame = extract_frame(video, time, Path(temp) / "f.png", ffmpeg_dir=folder,
                                      control=control)
                with Image.open(frame) as source:
                    source.thumbnail(self.size)
                    return source.convert("RGB")

        try:
            future = self._pool.submit(load)
        except RuntimeError:  # executor may already be shutting down
            return
        self._pending = future

        def poll():
            self._poll_after_id = None
            if self._closed or request_id != self._request_id:
                return
            if not future.done():
                try:
                    self._poll_after_id = self.after(60, poll)
                except tk.TclError:
                    self.close()
                return
            if future.cancelled() or future.exception():
                if self._pending is future:
                    self._pending = None
                    self._pending_control = None
                if not self._closed:
                    try:
                        self.label.configure(image=None, text="Preview not available")
                    except tk.TclError:
                        self.close()
                return
            picture = future.result()
            if self._pending is future:
                self._pending = None
                self._pending_control = None
            if self._closed:
                return
            try:
                self.image = ctk.CTkImage(light_image=picture, dark_image=picture,
                                          size=picture.size)
                self.label.configure(image=self.image, text="")
            except tk.TclError:
                self.close()

        poll()

    def play_file(self, video, start_time: float = 0.0, segments=None) -> None:
        """Play decoded video frames in timeline order without blocking Tk."""
        if self._closed:
            return
        self.stop_playback()
        stop = threading.Event()
        frames = queue.Queue(maxsize=1)
        session = {"stop": stop, "queue": frames, "error": None, "clock": None,
                   "paused": False, "notice": ""}
        folder = self.app.ffmpeg_dir
        self._play_stop, self._play_queue = stop, frames
        self._play_session = session
        self._play_error = None

        def decode():
            capture = None
            try:
                capture = cv2.VideoCapture(str(video))
                if not capture.isOpened():
                    raise RuntimeError("OpenCV could not open this video.")
                fps = capture.get(cv2.CAP_PROP_FPS)
                fps = fps if 1.0 <= fps <= 240.0 else 25.0
                interval = 1.0 / fps
                ranges = segments if segments is not None else [
                    (max(0.0, float(start_time)), float("inf"))
                ]
                clock = self._start_clock(video, ranges, folder, session, stop)
                offset, shown_at = 0.0, 0.0
                for source_start, source_end in ranges:
                    if stop.is_set():
                        break
                    first_frame = max(0, int(round(float(source_start) * fps)))
                    last_frame = (None if source_end == float("inf")
                                  else max(first_frame, int(float(source_end) * fps + 0.999999)))
                    capture.set(cv2.CAP_PROP_POS_FRAMES, first_frame)
                    frame_index = first_frame
                    while last_frame is None or frame_index < last_frame:
                        if stop.is_set():
                            break
                        ok, frame = capture.read()
                        if not ok:
                            break
                        # When this frame is due on the edited timeline.
                        due = offset + max(0.0, frame_index / fps - float(source_start))
                        frame_index += 1
                        while clock.now() < due - 0.002 or clock.paused:
                            if stop.wait(0.005):
                                break
                        if stop.is_set():
                            break
                        session["notice"] = clock.notice
                        # Skip drawing late frames to catch up with the sound,
                        # but keep the picture moving on very slow computers.
                        late = clock.now() - due > interval * 1.5
                        if late and time.monotonic() - shown_at < 0.25:
                            continue
                        shown_at = time.monotonic()
                        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        picture = Image.fromarray(frame)
                        picture.thumbnail(self.size)
                        try:
                            frames.get_nowait()
                        except queue.Empty:
                            pass
                        try:
                            frames.put_nowait(picture)
                        except queue.Full:
                            pass
                    if source_end == float("inf"):
                        break
                    offset += float(source_end) - float(source_start)
                # The final decoded frame is not the end of playback: keep the
                # decoder session alive until the audio master reaches the end
                # of the edited timeline. This prevents the picture worker from
                # declaring completion while the final audio block is still queued.
                while not stop.is_set() and clock.now() < offset:
                    stop.wait(0.005)
            except Exception as exc:
                # Keep the error on this session; an old decoder must never
                # overwrite the state belonging to a newer playback request.
                session["error"] = exc
            finally:
                clock = session["clock"]
                if clock is not None:
                    # Let the last moments of sound finish unless Stop was pressed.
                    if not stop.is_set() and session["error"] is None and clock.has_audio:
                        stop.wait(0.15)
                    clock.close()
                if capture is not None:
                    try:
                        capture.release()
                    except Exception as exc:
                        if session["error"] is None:
                            session["error"] = exc
                # Always signal completion, including VideoCapture construction
                # or release failures, and replace any queued frame if needed.
                while True:
                    try:
                        frames.put_nowait(None)
                        break
                    except queue.Full:
                        try:
                            frames.get_nowait()
                        except queue.Empty:
                            pass

        self._play_thread = threading.Thread(
            target=decode, name="zervx-video-playback", daemon=True)
        self._play_thread.start()
        self._poll_playback(session)

    def _start_clock(self, video, ranges, folder, session, stop):
        """Start timeline sound if possible; otherwise a silent clock with a reason."""
        blocks, notice = None, ""
        try:
            info = probe(video, folder)
            if info.audio_tracks:
                bounded = [(float(a), min(float(b), info.duration)) for a, b in ranges]
                blocks = pcm_blocks(info.path, [(a, b) for a, b in bounded if b > a],
                                    ffmpeg_dir=folder, stop=stop)
        except ZervxError as exc:
            notice = f"No sound: {exc}"
        clock = session["clock"] = PreviewClock(blocks)
        clock.notice = clock.notice or notice
        if session["paused"]:
            clock.pause()
        return clock

    def toggle_pause(self) -> bool:
        """Pause or resume playback. Returns True when now paused."""
        session = self._play_session
        if session is None:
            return False
        session["paused"] = not session["paused"]
        clock = session["clock"]
        if clock is not None:
            clock.pause() if session["paused"] else clock.resume()
        return session["paused"]

    def _poll_playback(self, session=None) -> None:
        session = session or self._play_session
        if self._closed or session is None or session is not self._play_session:
            return
        self._play_poll_id = None
        frames = session["queue"]
        if session["notice"] and self.on_notice:
            notice, session["notice"] = session["notice"], ""
            if notice != session.get("told"):
                session["told"] = notice
                self.on_notice(notice)
        try:
            frame = frames.get_nowait()
        except queue.Empty:
            frame = ...
        if frame is None:
            error = session["error"]
            if error is not None and not self._closed:
                self.label.configure(image=None, text="Playback unavailable: " + str(error))
            if session is self._play_session:
                self._play_queue = None
                self._play_stop = None
                self._play_thread = None
                self._play_session = None
                self._play_error = None
            return
        if frame is not ...:
            self.image = ctk.CTkImage(light_image=frame, dark_image=frame, size=frame.size)
            self.label.configure(image=self.image, text="")
        try:
            self._play_poll_id = self.after(15, lambda: self._poll_playback(session))
        except tk.TclError:
            self.stop_playback()

    def stop_playback(self) -> None:
        """Stop the decoder and cancel its UI polling callback."""
        session = self._play_session
        stop = self._play_stop
        if stop is not None:
            stop.set()
        if session is not None:
            session["stop"].set()
        poll_id = getattr(self, "_play_poll_id", None)
        if poll_id is not None:
            try:
                self.after_cancel(poll_id)
            except tk.TclError:
                pass
            self._play_poll_id = None
        thread = self._play_thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        self._play_stop = self._play_queue = self._play_thread = None
        self._play_session = None
        self._play_error = None

    def close(self) -> None:
        """Stop accepting preview work and prevent callbacks touching destroyed widgets."""
        if self._closed:
            return
        self._closed = True
        self._request_id += 1
        self.stop_playback()
        if self._poll_after_id is not None:
            try:
                self.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        if self._pending_control is not None:
            self._pending_control.cancel()
        if self._pending is not None:
            self._pending.cancel()
        # Do not leave a decoder thread alive after Tk widgets are destroyed.
        self._pool.shutdown(wait=True, cancel_futures=True)


class Timeline(tk.Canvas):
    """Multi-lane video, audio and subtitle timeline with click-to-seek."""

    def __init__(self, master, on_seek):
        super().__init__(master, height=142, bg=theme.BACKGROUND, highlightthickness=0)
        self.on_seek = on_seek
        self.duration, self.scenes, self.silences, self.highlights = 0.0, [], [], []
        self.marker = 0.0
        self.subtitle_segments = []
        self.media_name = "No media loaded"
        self.model = TimelineModel()
        self.selected_clip_id = None
        self.zoom = 1.0
        self.view_start = 0.0
        self.bind("<Button-1>", self._click)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Shift-MouseWheel>", self._wheel_scroll)

    def _track_width(self):
        return max(2, self.winfo_width() - 104)

    def _view_duration(self):
        duration = self.model.timeline_duration
        return duration / self.zoom if duration > 0 else 0.0

    def _clamp_view(self):
        duration = self.model.timeline_duration
        self.zoom = min(16.0, max(1.0, self.zoom))
        visible = self._view_duration()
        self.view_start = min(max(0.0, self.view_start), max(0.0, duration - visible))

    def zoom_by(self, factor):
        if factor <= 0:
            raise ValueError("Zoom factor must be positive.")
        duration = self.model.timeline_duration
        if duration <= 0:
            return
        centre = self.view_start + self._view_duration() / 2
        self.zoom = min(16.0, max(1.0, self.zoom * factor))
        self.view_start = centre - self._view_duration() / 2
        self._clamp_view()
        self.draw()

    def fit_view(self):
        self.zoom, self.view_start = 1.0, 0.0
        self.draw()

    def scroll_view(self, direction):
        visible = self._view_duration()
        if visible <= 0:
            return
        self.view_start += direction * visible * 0.2
        self._clamp_view()
        self.draw()

    def _wheel_scroll(self, event):
        self.scroll_view(-1 if event.delta > 0 else 1)
        return "break"

    def set_media(self, name):
        self.media_name = Path(name).name if name else "No media loaded"
        self.draw()

    def set_subtitles(self, segments):
        self.subtitle_segments = list(segments or [])
        self.draw()

    def set_data(self, duration, scenes=(), silences=(), highlights=()):
        self.duration, self.scenes = duration, list(scenes)
        self.model = TimelineModel(duration)
        self.zoom, self.view_start = 1.0, 0.0
        self.selected_clip_id = self.model.clips[0].id if self.model.clips else None
        self.silences, self.highlights = list(silences), list(highlights)
        self.marker = min(self.marker, duration) if duration else 0.0
        self.draw()

    def set_analysis_data(self, scenes=(), silences=(), highlights=()):
        """Update source-time analysis overlays without discarding the user's edit."""
        self.scenes = list(scenes)
        self.silences = list(silences)
        self.highlights = list(highlights)
        self.draw()

    def _click(self, event):
        edited_duration = self.model.timeline_duration
        if edited_duration <= 0:
            return
        fraction = min(1.0, max(0.0, (event.x - 92) / max(1, self._track_width())))
        self._clamp_view()
        time_value = min(edited_duration, self.view_start + fraction * self._view_duration())
        clip = next((item for item in self.model.clips
                     if item.timeline_start <= time_value < item.timeline_end), None)
        if clip is None:
            return
        self.selected_clip_id = clip.id
        source_time = clip.source_start + time_value - clip.timeline_start
        # The playhead is in edited-timeline time; preview decoding must use
        # the corresponding original-source time (important after reordering).
        self.marker = time_value
        self.draw()
        self.on_seek(source_time)

    def split_at_marker(self):
        if not self.model.clips:
            raise ValueError("There is no clip to split.")
        clip = next((item for item in self.model.clips
                     if item.timeline_start <= self.marker < item.timeline_end), None)
        if clip is None:
            raise ValueError("Move the playhead inside a clip before splitting.")
        source_time = clip.source_start + self.marker - clip.timeline_start
        right = self.model.split(clip.id, source_time)
        self.selected_clip_id = right.id
        self.draw()
        return right

    def delete_selected(self):
        if not self.selected_clip_id:
            raise ValueError("Select a clip before deleting.")
        removed = self.model.delete(self.selected_clip_id)
        self.selected_clip_id = None
        self.draw()
        return removed

    def undo(self):
        if not self.model.undo():
            raise ValueError("There is no timeline edit to undo.")
        self._restore_selection()
        self.draw()

    def redo(self):
        if not self.model.redo():
            raise ValueError("There is no timeline edit to redo.")
        self._restore_selection()
        self.draw()

    def _restore_selection(self):
        if self.selected_clip_id not in {clip.id for clip in self.model.clips}:
            self.selected_clip_id = self.model.clips[0].id if self.model.clips else None
        if self.model.clips:
            self.marker = min(self.marker, self.model.timeline_duration - 0.001)
        else:
            self.marker = 0.0

    def _selected_source_time(self):
        if not self.selected_clip_id:
            raise ValueError("Select a clip on the video track first.")
        clip = self.model._clip(self.selected_clip_id)
        if not clip.timeline_start < self.marker < clip.timeline_end:
            raise ValueError("Move the playhead inside the selected clip first.")
        return clip, clip.source_start + self.marker - clip.timeline_start

    def trim_selected_left(self):
        clip, source_time = self._selected_source_time()
        self.model.trim(clip.id, source_start=source_time)
        # Keep the playhead just inside the shortened clip. Leaving it exactly
        # on the new boundary would make the next trim action appear invalid.
        self.marker = clip.timeline_start + min(0.001, clip.duration / 2)
        self.draw()
        return clip

    def trim_selected_right(self):
        clip, source_time = self._selected_source_time()
        self.model.trim(clip.id, source_end=source_time)
        # Keep the playhead just inside the shortened clip for a follow-up trim.
        self.marker = clip.timeline_end - min(0.001, clip.duration / 2)
        self.draw()
        return clip

    def move_selected(self, direction):
        if not self.selected_clip_id:
            raise ValueError("Select a clip before moving.")
        ordered = self.model.clips
        index = next(i for i, clip in enumerate(ordered)
                     if clip.id == self.selected_clip_id)
        target = index + direction
        if target < 0 or target >= len(ordered):
            raise ValueError("The selected clip cannot move farther in that direction.")
        position = ordered[target].timeline_start
        if direction > 0:
            position += 0.001
        clip = self.model.move(self.selected_clip_id, position)
        self.draw()
        return clip

    def seek(self, fraction: float) -> None:
        edited_duration = self.model.timeline_duration
        if edited_duration:
            self._clamp_view()
            self.marker = self.view_start + min(1.0, max(0.0, fraction)) * self._view_duration()
            source_time = self.model.source_time_at(self.marker)
            self.draw()
            if source_time is not None:
                self.on_seek(source_time)

    def draw(self):
        self.delete("all")
        width = self._track_width()
        left, right = 92, 92 + width
        self.create_text(12, 12, text="TRACK", anchor="w", fill=theme.MUTED,
                         font=("Segoe UI", 9, "bold"))
        if not self.duration:
            self.create_text(left, 70, text="Open a video to start editing",
                             anchor="w", fill=theme.MUTED, font=("Segoe UI", 11))
            return

        edited_duration = self.model.timeline_duration
        if edited_duration <= 0:
            return
        self._clamp_view()
        visible = self._view_duration()
        x = lambda value: left + (value - self.view_start) / visible * width
        for tick in range(6):
            fraction = tick / 5
            tx = left + fraction * width
            self.create_line(tx, 25, tx, 133, fill=theme.BORDER)
            self.create_text(tx, 15, text=f"{self.view_start + visible * fraction:.1f}s",
                             fill=theme.MUTED, font=("Segoe UI", 8))

        lanes = [(34, 62, "VIDEO", theme.GOLD), (68, 96, "AUDIO", theme.GOLD_BRIGHT),
                 (102, 130, "SUBTITLES", theme.SUCCESS)]
        for top, bottom, label, accent in lanes:
            self.create_text(12, (top + bottom) / 2, text=label, anchor="w",
                             fill=theme.TEXT, font=("Segoe UI", 8, "bold"))
            self.create_rectangle(left, top, right, bottom, fill=theme.CARD,
                                  outline=theme.BORDER)

        for clip in self.model.clips:
            clip_left, clip_right = x(clip.timeline_start), x(clip.timeline_end)
            selected = clip.id == self.selected_clip_id
            self.create_rectangle(clip_left + 1, 36, max(clip_left + 3, clip_right - 1), 60,
                                  fill=theme.BORDER, outline=theme.GOLD_BRIGHT if selected
                                  else theme.GOLD, width=2 if selected else 1,
                                  tags=("timeline_clip", clip.id))
            self.create_text(clip_left + 8, 48,
                             text=self.media_name if clip.source_start == 0 else
                             f"Clip {clip.source_start:.1f}-{clip.source_end:.1f}s",
                             anchor="w", fill=theme.TEXT, font=("Segoe UI", 9))
        self.create_rectangle(left + 2, 70, right - 2, 94, fill=theme.BORDER,
                              outline=theme.GOLD_BRIGHT, width=1)
        # Analysis and subtitle timestamps are in source-media time. Project
        # each visible overlap onto the edited timeline so reorder/trim stays accurate.
        for start, end in self.silences:
            for timeline_start, timeline_end in self.model.source_range_to_timeline_ranges(start, end):
                self.create_rectangle(x(timeline_start), 70,
                                      max(x(timeline_start) + 2, x(timeline_end)), 94,
                                      fill=theme.DANGER, outline="")
        for item in self.highlights:
            for timeline_start, timeline_end in self.model.source_range_to_timeline_ranges(
                    item.start, item.end):
                self.create_rectangle(x(timeline_start), 36,
                                      max(x(timeline_start) + 3, x(timeline_end)),
                                      60, outline=theme.GOLD_BRIGHT, width=2)
        for start, _ in self.scenes[1:]:
            for timeline_position in self.model.source_time_positions(start):
                self.create_line(x(timeline_position), 34, x(timeline_position), 60,
                                 fill=theme.TEXT, width=1)
        for segment in self.subtitle_segments:
            for timeline_start, timeline_end in self.model.source_range_to_timeline_ranges(
                    segment.start, segment.end):
                self.create_rectangle(x(timeline_start), 104,
                                      max(x(timeline_start) + 3, x(timeline_end)), 128,
                                      fill=theme.SUCCESS, outline="")
        if not self.subtitle_segments:
            self.create_text(left + 8, 116, text="Subtitle clips appear here after transcription",
                             anchor="w", fill=theme.MUTED, font=("Segoe UI", 8))
        if self.view_start <= self.marker <= self.view_start + visible:
            marker_x = x(self.marker)
            self.create_line(marker_x, 24, marker_x, 134, fill=theme.GOLD_BRIGHT, width=2)
            self.create_polygon(marker_x - 5, 24, marker_x + 5, 24, marker_x, 31,
                                fill=theme.GOLD_BRIGHT, outline="")
