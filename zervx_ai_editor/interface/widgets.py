"""Video preview and editing timeline."""
import tempfile
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import customtkinter as ctk
from PIL import Image

from zervx_ai_editor.interface import theme
from zervx_ai_editor.thumbnail_engine.thumbnails import extract_frame


class Preview(ctk.CTkFrame):
    """Shows a still frame; frames are decoded away from the interface thread."""

    def __init__(self, master, app, size=(560, 315)):
        super().__init__(master, fg_color=theme.CARD)
        self.app, self.size, self.image = app, size, None
        self._pool, self._pending = ThreadPoolExecutor(max_workers=1), None
        self.label = ctk.CTkLabel(self, text="No picture yet", width=size[0], height=size[1],
                                  text_color=theme.MUTED)
        self.label.pack(padx=8, pady=8)

    def show_file(self, path) -> None:
        with Image.open(path) as source:
            picture = source.convert("RGB")
        scale = min(self.size[0] / picture.width, self.size[1] / picture.height)
        shown = (max(1, int(picture.width * scale)), max(1, int(picture.height * scale)))
        self.image = ctk.CTkImage(light_image=picture, dark_image=picture, size=shown)
        self.label.configure(image=self.image, text="")

    def show_frame(self, video, time: float) -> None:
        folder = self.app.ffmpeg_dir

        def load():
            with tempfile.TemporaryDirectory() as temp:
                frame = extract_frame(video, time, Path(temp) / "f.png", ffmpeg_dir=folder)
                with Image.open(frame) as source:
                    source.thumbnail(self.size)
                    return source.convert("RGB")

        self._pending = future = self._pool.submit(load)

        def poll():
            if future is not self._pending:       # a newer request replaced this one
                return
            if not future.done():
                self.after(60, poll)
            elif future.exception():
                self.label.configure(image=None, text="Preview not available")
            else:
                picture = future.result()
                self.image = ctk.CTkImage(light_image=picture, dark_image=picture,
                                          size=picture.size)
                self.label.configure(image=self.image, text="")

        poll()


class Timeline(tk.Canvas):
    """Scenes (lines), silence (red) and highlights (purple). Click to seek."""

    def __init__(self, master, on_seek):
        super().__init__(master, height=70, bg=theme.CARD, highlightthickness=0)
        self.on_seek = on_seek
        self.duration, self.scenes, self.silences, self.highlights = 0.0, [], [], []
        self.marker = 0.0
        self.bind("<Button-1>", lambda e: self.seek(e.x / max(1, self.winfo_width())))
        self.bind("<Configure>", lambda e: self.draw())

    def set_data(self, duration, scenes=(), silences=(), highlights=()):
        self.duration, self.scenes = duration, list(scenes)
        self.silences, self.highlights = list(silences), list(highlights)
        self.draw()

    def seek(self, fraction: float) -> None:
        if self.duration:
            self.marker = min(1.0, max(0.0, fraction)) * self.duration
            self.draw()
            self.on_seek(self.marker)

    def draw(self):
        self.delete("all")
        if not self.duration:
            return
        width = max(2, self.winfo_width())
        x = lambda t: t / self.duration * width
        self.create_rectangle(0, 22, width, 48, fill=theme.BORDER, width=0)
        for start, end in self.silences:
            self.create_rectangle(x(start), 22, x(end), 48, fill=theme.DANGER, width=0)
        for item in self.highlights:
            self.create_rectangle(x(item.start), 52, x(item.end), 62, fill=theme.PURPLE, width=0)
        for start, _ in self.scenes[1:]:
            self.create_line(x(start), 16, x(start), 48, fill=theme.BLUE)
        self.create_line(x(self.marker), 4, x(self.marker), 66, fill=theme.TEXT, width=2)
