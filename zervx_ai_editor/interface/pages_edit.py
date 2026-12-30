"""Dashboard, video editor, Shorts and subtitles."""
import os
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from zervx_ai_editor.ai_engine.highlights import DURATIONS, find_highlights
from zervx_ai_editor.core.errors import ZervxError
from zervx_ai_editor.core.pipeline import output_folder, run_task, unused
from zervx_ai_editor.interface import theme
from zervx_ai_editor.interface.base import Page
from zervx_ai_editor.interface.widgets import Preview, Timeline
from zervx_ai_editor.subtitle_engine import transcribe as speech
from zervx_ai_editor.subtitle_engine.formats import (POSITIONS, STYLES, parse_srt, read_srt,
                                                     to_srt, with_overrides)
from zervx_ai_editor.video_engine.analysis import detect_scenes, detect_silence
from zervx_ai_editor.video_engine.editor import RESOLUTIONS, export_segments


class Dashboard(Page):
    title, icon = "Dashboard", "⌂"

    def build(self):
        card = self.card("Current video")
        self.video = self.note(card, "No video selected.")
        row = self.row(card)
        self.button(row, "Open video", self.app.choose_video)
        self.button(row, "Automatic edit", self.auto_edit)
        self.button(row, "Make Shorts", lambda: self.app.show("Shorts Generator"))
        self.button(row, "Open output folder", self.app.open_output_folder)
        self.note(card, "Automatic edit removes pauses, adds transitions and zooms on "
                        "highlights. Your original file is never changed.")
        self.history = self.note(self.card("Recent jobs"), "")

    def on_show(self):
        info = self.app.video
        self.video.configure(text="No video selected." if not info else
                             f"{info.path.name}  •  {info.width}x{info.height}  •  "
                             f"{info.duration:.0f} s  •  {info.size_bytes / 1e6:.1f} MB")
        jobs = self.app.store.jobs()[-6:]
        self.history.configure(text="\n".join(
            f"{j['status']:<12} {j['kind']}  {Path(j['source']).name}" for j in reversed(jobs))
            or "Nothing yet.")

    def auto_edit(self):
        source = self.app.need_video().path
        self.app.run_job("Automatic edit", lambda c: run_task(
            "auto_edit", source, {}, self.app.settings, c), self.app.saved)


class VideoEditor(Page):
    title, icon = "AI Video Editor", "✂"

    def build(self):
        self.preview = Preview(self, self.app)
        self.preview.pack(padx=8)
        card = self.card("Timeline")
        self.timeline = Timeline(card, self.seek)
        self.timeline.pack(fill="x", padx=12, pady=6)
        view = self.row(card)
        self.button(view, "Zoom +", lambda: self.timeline.zoom_by(1.5))
        self.button(view, "Zoom -", lambda: self.timeline.zoom_by(1 / 1.5))
        self.button(view, "Fit timeline", self.timeline.fit_view)
        self.button(view, "Scroll left", lambda: self.timeline.scroll_view(-1))
        self.button(view, "Scroll right", lambda: self.timeline.scroll_view(1))
        self.position = self.note(
            card, "Play preview follows your timeline edits, with sound from the first audio track. "
                  "Shift + mouse wheel scrolls the timeline horizontally.")
        self.preview.on_notice = lambda text: self.position.configure(text=text)
        row = self.row(card)
        self.button(row, "Open video", self.app.choose_video)
        self.button(row, "Analyze", self.analyse)
        self.button(row, "Play preview", self.play)
        self.button(row, "Pause / resume", self.preview.toggle_pause)
        self.button(row, "Stop preview", self.preview.stop_playback)
        self.button(row, "Split clip", self.split_clip)
        self.button(row, "Trim left", self.trim_left)
        self.button(row, "Trim right", self.trim_right)
        self.button(row, "Move left", lambda: self.move_clip(-1))
        self.button(row, "Move right", lambda: self.move_clip(1))
        self.button(row, "Delete clip", self.delete_clip)
        self.button(row, "Undo", self.undo_edit)
        self.button(row, "Redo", self.redo_edit)
        card = self.card("Trim and export")
        row = self.row(card)
        self.start = self.entry(row, "Start (s)", 0, 80)
        self.end = self.entry(row, "End (s)", "", 80)
        self.resolution = self.option(row, "Resolution", RESOLUTIONS, "source")
        self.button(row, "Export", self.export)
        card = self.card("Automatic edit")
        row = self.row(card)
        self.pauses = self.check(row, "Remove pauses", True)
        self.zoom = self.check(row, "Zoom on highlights", True)
        self.transitions = self.check(row, "Transitions", True)
        self.button(row, "Edit automatically", self.auto_edit)

    def video_changed(self):
        info = self.app.video
        self.start.set("0")
        self.end.set(f"{info.duration:.2f}")
        self.timeline.set_data(info.duration)
        self.timeline.set_media(info.path)
        self.timeline.set_subtitles(self.app.transcript)
        self.preview.show_frame(info.path, 0)

    def seek(self, time):
        self.position.configure(text=f"Position: {time:.2f} s")
        self.preview.show_frame(self.app.video.path,
                                min(time, max(0, self.app.video.duration - 0.1)))

    def split_clip(self):
        self.app.safely(self.timeline.split_at_marker)

    def trim_left(self):
        self.app.safely(self.timeline.trim_selected_left)

    def trim_right(self):
        self.app.safely(self.timeline.trim_selected_right)

    def move_clip(self, direction):
        self.app.safely(lambda: self.timeline.move_selected(direction))

    def delete_clip(self):
        self.app.safely(self.timeline.delete_selected)

    def undo_edit(self):
        self.app.safely(self.timeline.undo)

    def redo_edit(self):
        self.app.safely(self.timeline.redo)

    def play(self):
        info = self.app.need_video()
        segments = self.timeline.model.playback_segments_from(self.timeline.marker)
        if not segments:
            raise ZervxError("Move the playhead onto a clip before starting preview.")
        self.preview.play_file(info.path, segments=segments)

    def analyse(self):
        info, settings = self.app.need_video(), self.app.settings
        folder = settings.ffmpeg_dir

        def work(control):
            scenes = detect_scenes(info.path, settings.scene_threshold, ffmpeg_dir=folder,
                                   control=control.child(0, 0.35))
            silences = detect_silence(info.path, settings.silence_db, settings.min_silence_s,
                                      ffmpeg_dir=folder, control=control.child(0.35, 0.15))
            moments = find_highlights(info.path, min(15, info.duration), 5, ffmpeg_dir=folder,
                                      control=control.child(0.5, 0.5))
            return scenes, silences, moments

        def done(result):
            self.timeline.set_analysis_data(*result)
            self.position.configure(
                text=f"{len(result[0])} scenes, {len(result[1])} silent parts, "
                     f"{len(result[2])} highlights.")

        self.app.run_job("Analyzing", work, done)

    def export(self):
        info, settings = self.app.need_video(), self.app.settings
        try:
            start, end = float(self.start.get()), float(self.end.get())
        except ValueError as exc:
            raise ZervxError("Start and end must be numbers of seconds.") from exc
        clips = self.timeline.model.export_segments()
        if len(clips) == 1 and clips[0] == (0.0, info.duration):
            clips = [(start, end)]
        output = unused(output_folder(info.path, settings) / f"{info.path.stem} trim.mp4")
        resolution = self.resolution.get()
        self.app.run_job("Exporting", lambda c: [export_segments(
            info.path, clips, output, resolution=resolution,
            encoder=settings.encoder, quality=settings.quality,
            ffmpeg_dir=settings.ffmpeg_dir, control=c)], self.app.saved)

    def auto_edit(self):
        source = self.app.need_video().path
        options = {"remove_silence": self.pauses.get(), "zoom": self.zoom.get(),
                   "transition": 0.15 if self.transitions.get() else 0.0}
        self.app.run_job("Automatic edit", lambda c: run_task(
            "auto_edit", source, options, self.app.settings, c), self.app.saved)


class Shorts(Page):
    title, icon = "Shorts Generator", "▯"

    def build(self):
        card = self.card("Settings")
        row = self.row(card)
        self.length = self.option(row, "Seconds", DURATIONS, 30)
        self.count = self.option(row, "How many", range(1, 11), 3)
        self.layout_name = self.option(row, "Layout", ["track", "fit"])
        row = self.row(card)
        self.pauses = self.check(row, "Remove pauses", True)
        self.captions = self.check(row, "Captions (needs speech model)", False)
        self.download = self.check(row, "Allow model download", False)
        row = self.row(card)
        self.hook = self.entry(row, "Opening hook text", "", 320)
        row = self.row(card)
        self.button(row, "Generate Shorts", self.generate)
        self.button(row, "Open output folder", self.app.open_output_folder)
        self.note(card, "'track' follows faces or movement. 'fit' keeps the whole picture, "
                        "which suits games with on-screen information. Highlights are chosen "
                        "from sound and movement, so review them before publishing.")
        self.results = self.note(self.card("Results"), "Nothing generated yet.")

    def generate(self):
        source = self.app.need_video().path
        options = {"length": int(self.length.get()), "count": int(self.count.get()),
                   "layout": self.layout_name.get(), "remove_silence": self.pauses.get(),
                   "captions": self.captions.get(), "hook": self.hook.get(),
                   "allow_download": self.download.get()}
        subtitles = self.app.pages["AI Subtitles"]
        options["language"] = speech.LANGUAGES[subtitles.language.get()]
        options["model"] = subtitles.model.get()
        if options["captions"]:
            options["transcript"] = subtitles.current()
            options["style_object"] = subtitles.chosen_style()

        def done(paths):
            self.results.configure(text="\n".join(p.name for p in paths) or
                                   "No usable moment was found.")
            self.app.saved(paths)

        self.app.run_job("Making Shorts", lambda c: run_task(
            "shorts", source, options, self.app.settings, c, self.app.paths.models_dir), done)


class Subtitles(Page):
    title, icon = "AI Subtitles", "≡"

    def build(self):
        card = self.card("Speech recognition (on this computer)")
        row = self.row(card)
        self.language = self.option(row, "Language", speech.LANGUAGES)
        self.model = self.option(row, "Model", speech.MODELS, "small")
        self.download = self.check(row, "Allow model download", False)
        row = self.row(card)
        self.button(row, "Transcribe", self.transcribe)
        self.button(row, "Import SRT", self.import_srt)
        if not speech.available():
            self.note(card, "Speech recognition is not installed. Run: pip install -r "
                            "requirements-subtitles.txt  (you can still import an SRT file).")
        card = self.card("Subtitles (edit before exporting)")
        self.editor = self.textbox(card, 220)
        row = self.row(card)
        self.button(row, "Export SRT", lambda: self.export("srt"))
        self.button(row, "Export ASS", lambda: self.export("ass"))
        card = self.card("Appearance")
        row = self.row(card)
        self.style = self.option(row, "Style", STYLES)
        self.position = self.option(row, "Position", POSITIONS, "bottom")
        row = self.row(card)
        self.font = self.entry(row, "Font", "Arial", 140)
        self.color = self.entry(row, "Text", "#FFFFFF", 90)
        self.highlight = self.entry(row, "Highlight", "#FFD400", 90)
        row = self.row(card)
        self.button(row, "Burn into video", self.burn)

    def segments(self):
        """Use the edited text; keep word timing for lines that were not changed."""
        edited = parse_srt(self.editor.get("1.0", "end"))
        if not edited:
            raise ZervxError("There are no subtitles yet.")
        def key(s):
            return round(s.start, 2), round(s.end, 2), s.text

        known = {key(s): s for s in self.app.transcript}
        return [known.get(key(s), s) for s in edited]

    def current(self):
        """What the editor shows now, including edits; empty if there is nothing."""
        return self.segments() if self.editor.get("1.0", "end").strip() else []

    def load(self, segments):
        self.app.transcript = segments
        self.set_text(self.editor, to_srt(segments))
        self.app.pages["AI Video Editor"].timeline.set_subtitles(segments)

    def transcribe(self):
        source = self.app.need_video().path
        language = speech.LANGUAGES[self.language.get()]
        model, download = self.model.get(), self.download.get()
        self.app.run_job("Transcribing", lambda c: speech.transcribe(
            source, language=language, model=model, allow_download=download,
            model_dir=self.app.paths.models_dir, control=c), self.load)

    def import_srt(self):
        path = filedialog.askopenfilename(filetypes=[("Subtitles", "*.srt")])
        if path:
            self.load(read_srt(path))

    def chosen_style(self):
        return with_overrides(self.style.get(), position=self.position.get(),
                              font=self.font.get(), color=self.color.get(),
                              highlight=self.highlight.get())

    def export(self, kind):
        segments = self.segments()
        path = filedialog.asksaveasfilename(defaultextension="." + kind,
                                            filetypes=[(kind.upper(), "*." + kind)])
        if not path:
            return
        if kind == "srt":
            speech.save_srt(segments, path)
        else:
            info = self.app.need_video()
            speech.save_ass(segments, path, info.width, info.height, self.chosen_style())
        self.app.status(f"Saved {Path(path).name}")

    def burn(self):
        info, settings = self.app.need_video(), self.app.settings
        segments, style = self.segments(), self.chosen_style()
        output = unused(output_folder(info.path, settings) / f"{info.path.stem} subtitled.mp4")
        self.app.run_job("Adding subtitles", lambda c: [speech.burn_subtitles(
            info.path, segments, output, style=style, encoder=settings.encoder,
            quality=settings.quality, ffmpeg_dir=settings.ffmpeg_dir, control=c)],
            self.app.saved)
