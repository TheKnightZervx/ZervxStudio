"""Content assistant, thumbnails and audio."""
import datetime
import tempfile
from pathlib import Path
from tkinter import filedialog

from zervx_ai_editor.audio_engine.processing import (AudioOptions, add_effects, add_music,
                                                     enhance)
from zervx_ai_editor.content_assistant.assistant import (generate, generate_with_ollama,
                                                         schedule)
from zervx_ai_editor.core.errors import ZervxError
from zervx_ai_editor.core.pipeline import output_folder, unused
from zervx_ai_editor.interface.base import Page
from zervx_ai_editor.interface.widgets import Preview
from zervx_ai_editor.subtitle_engine.formats import POSITIONS
from zervx_ai_editor.thumbnail_engine.thumbnails import (ThumbnailSpec, best_frames,
                                                         extract_frame, render)


class ContentPage(Page):
    title, icon = "AI Content Assistant", "✎"

    def build(self):
        card = self.card("What is the video about?")
        row = self.row(card)
        self.topic = self.entry(row, "Topic", "", 320)
        self.ollama = self.check(row, "Use local Ollama", False)
        row = self.row(card)
        self.button(row, "Generate", self.generate)
        self.button(row, "Copy all", self.copy)
        self.note(card, "Uses your subtitles if you made them. Review everything before use.")
        self.output = self.textbox(self.card("Suggestions"), 380)
        self.content = None

    def generate(self):
        text = " ".join(s.text for s in self.app.pages["AI Subtitles"].current())
        topic = self.topic.get().strip()
        if not topic and not text and self.app.video:
            topic = self.app.video.path.stem
        maker = generate_with_ollama if self.ollama.get() else generate
        self.app.run_job("Writing suggestions", lambda c: maker(text, topic), self.show_content)

    def show_content(self, content):
        self.content = content
        slots = schedule(3, datetime.date.today() + datetime.timedelta(days=1))
        sections = [("Titles", content.titles), ("Shorts titles", content.shorts_titles),
                    ("Description", [content.description]),
                    ("Hashtags", [" ".join(content.hashtags)]),
                    ("Tags", [", ".join(content.tags)]), ("Captions", content.captions),
                    ("Thumbnail ideas", content.thumbnail_texts),
                    ("Possible publishing times (not from audience data)",
                     [s.strftime("%A %d %B, %H:%M") for s in slots])]
        self.set_text(self.output, "\n\n".join(
            name.upper() + "\n" + "\n".join(items) for name, items in sections))

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.output.get("1.0", "end").strip())


class ThumbnailPage(Page):
    title, icon = "Thumbnail Generator", "▣"

    def build(self):
        self.folder = tempfile.TemporaryDirectory()
        self.frame = None
        self.preview = Preview(self, self.app, (640, 360))
        self.preview.pack(padx=8)
        card = self.card("Picture")
        row = self.row(card)
        self.button(row, "Find best frames", self.find)
        self.choice = self.option(row, "Frame", [1, 2, 3, 4])
        self.button(row, "Use frame", self.use)
        self.button(row, "Open picture", self.open_picture)
        card = self.card("Design")
        row = self.row(card)
        self.text = self.entry(row, "Text", "", 320)
        self.position = self.option(row, "Position", POSITIONS, "bottom")
        row = self.row(card)
        self.size = self.entry(row, "Size", 110, 60)
        self.color = self.entry(row, "Colour", "#FFFFFF", 90)
        self.saturation = self.entry(row, "Saturation", 1.25, 60)
        self.vignette = self.entry(row, "Vignette", 0.35, 60)
        row = self.row(card)
        self.button(row, "Update preview", self.update_preview)
        self.button(row, "Export JPG or PNG", self.export)
        self.times = []

    def spec(self):
        try:
            return ThumbnailSpec(text=self.text.get(), position=self.position.get(),
                                 text_size=int(self.size.get()), text_color=self.color.get(),
                                 saturation=float(self.saturation.get()),
                                 vignette=float(self.vignette.get()))
        except ValueError as exc:
            raise ZervxError("Size, saturation and vignette must be numbers.") from exc

    def find(self):
        info, folder = self.app.need_video(), self.app.ffmpeg_dir
        target = Path(self.folder.name)

        def work(control):
            times = best_frames(info.path, 4, ffmpeg_dir=folder, control=control)
            return [extract_frame(info.path, t, target / f"frame{i}.png", ffmpeg_dir=folder)
                    for i, t in enumerate(times)]

        def done(frames):
            self.times = frames
            self.choice.set("1")
            self.use()

        self.app.run_job("Finding frames", work, done)

    def use(self):
        index = int(self.choice.get()) - 1
        if index >= len(self.times):
            raise ZervxError("Find the best frames first.")
        self.frame = self.times[index]
        self.update_preview()

    def open_picture(self):
        path = filedialog.askopenfilename(filetypes=[("Pictures", "*.png *.jpg *.jpeg")])
        if path:
            self.frame = Path(path)
            self.update_preview()

    def update_preview(self):
        if not self.frame:
            raise ZervxError("Choose a picture first.")
        target = Path(self.folder.name) / "preview.png"
        render(self.frame, target, self.spec(), ffmpeg_dir=self.app.ffmpeg_dir)
        self.preview.show_file(target)

    def export(self):
        if not self.frame:
            raise ZervxError("Choose a picture first.")
        path = filedialog.asksaveasfilename(defaultextension=".jpg",
                                            filetypes=[("JPG", "*.jpg"), ("PNG", "*.png")])
        if path:
            render(self.frame, path, self.spec(), ffmpeg_dir=self.app.ffmpeg_dir)
            self.app.status(f"Saved {Path(path).name}")


class AudioPage(Page):
    title, icon = "Audio Studio", "♫"

    def build(self):
        card = self.card("Enhance")
        row = self.row(card)
        self.denoise = self.check(row, "Reduce noise", True)
        self.voice = self.check(row, "Enhance voice", True)
        self.level = self.check(row, "Normalize volume", True)
        row = self.row(card)
        self.fade_in = self.entry(row, "Fade in (s)", 0, 60)
        self.fade_out = self.entry(row, "Fade out (s)", 0, 60)
        self.button(row, "Enhance audio", self.run_enhance)
        card = self.card("Music and sound effects")
        row = self.row(card)
        self.rights = self.check(row, "I have the right to use the files I choose", False)
        row = self.row(card)
        self.volume = self.entry(row, "Music volume (0-1)", 0.25, 60)
        self.ducking = self.check(row, "Lower music under speech", True)
        self.button(row, "Add music", self.music)
        row = self.row(card)
        self.effect_time = self.entry(row, "Effect at (s)", 0, 60)
        self.button(row, "Add sound effect", self.effect)
        self.note(card, "Separating voice from music is not available yet.")

    def target(self, label):
        info = self.app.need_video()
        return info.path, unused(output_folder(info.path, self.app.settings) /
                                 f"{info.path.stem} {label}.mp4")

    @staticmethod
    def number(variable):
        try:
            return float(variable.get())
        except ValueError as exc:
            raise ZervxError("Enter a number.") from exc

    def run_enhance(self):
        source, output = self.target("audio")
        options = AudioOptions(denoise=self.denoise.get(), voice=self.voice.get(),
                               normalise=self.level.get(), fade_in=self.number(self.fade_in),
                               fade_out=self.number(self.fade_out))
        folder = self.app.ffmpeg_dir
        self.app.run_job("Enhancing audio", lambda c: [enhance(
            source, output, options, ffmpeg_dir=folder, control=c)], self.app.saved)

    def pick(self):
        return filedialog.askopenfilename(
            filetypes=[("Audio", "*.mp3 *.wav *.m4a *.flac *.ogg")])

    def music(self):
        source, output = self.target("music")
        volume, rights, ducking = self.number(self.volume), self.rights.get(), self.ducking.get()
        folder = self.app.ffmpeg_dir
        if file := self.pick():
            self.app.run_job("Adding music", lambda c: [add_music(
                source, file, output, rights_confirmed=rights, volume=volume, ducking=ducking,
                ffmpeg_dir=folder, control=c)], self.app.saved)

    def effect(self):
        source, output = self.target("effect")
        time, rights = self.number(self.effect_time), self.rights.get()
        folder = self.app.ffmpeg_dir
        if file := self.pick():
            self.app.run_job("Adding effect", lambda c: [add_effects(
                source, [(time, file)], output, rights_confirmed=rights, ffmpeg_dir=folder,
                control=c)], self.app.saved)
