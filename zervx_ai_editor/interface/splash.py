"""Three-second animated start screen."""
import math
import tkinter as tk

from zervx_ai_editor import APP_NAME, __version__
from zervx_ai_editor.interface import theme

WIDTH, HEIGHT = 560, 320


class Splash(tk.Toplevel):
    def __init__(self, master, duration_ms: int, on_done):
        super().__init__(master)
        self.overrideredirect(True)
        x = (self.winfo_screenwidth() - WIDTH) // 2
        y = (self.winfo_screenheight() - HEIGHT) // 2
        self.geometry(f"{WIDTH}x{HEIGHT}+{x}+{y}")
        self.canvas = tk.Canvas(self, width=WIDTH, height=HEIGHT, bg=theme.BACKGROUND,
                                highlightthickness=0)
        self.canvas.pack()
        self.arc = self.canvas.create_arc(220, 40, 340, 160, style="arc", width=5,
                                          outline=theme.PURPLE, extent=100)
        self.ring = self.canvas.create_arc(232, 52, 328, 148, style="arc", width=3,
                                           outline=theme.BLUE, extent=70)
        # The logo: a Z drawn as one stroke.
        self.canvas.create_line(255, 75, 305, 75, 255, 125, 305, 125, width=10,
                                fill=theme.TEXT, capstyle="round", joinstyle="round")
        self.canvas.create_text(WIDTH / 2, 210, text=APP_NAME, fill=theme.TEXT,
                                font=(theme.FONT, 28, "bold"))
        self.canvas.create_text(WIDTH / 2, 246, text=f"version {__version__}",
                                fill=theme.MUTED, font=(theme.FONT, 11))
        self.bar = self.canvas.create_line(130, 285, 130, 285, width=4, fill=theme.BLUE)
        self.duration, self.elapsed, self.on_done = max(0, duration_ms), 0, on_done
        self._tick()

    def _tick(self):
        progress = 1.0 if not self.duration else min(1.0, self.elapsed / self.duration)
        self.canvas.itemconfigure(self.arc, start=(-self.elapsed * 0.3) % 360)
        self.canvas.itemconfigure(self.ring, start=(self.elapsed * 0.45) % 360)
        self.canvas.coords(self.bar, 130, 285, 130 + 300 * math.sin(progress * math.pi / 2), 285)
        self.attributes("-alpha", min(1.0, 0.2 + self.elapsed / 500))
        if progress >= 1.0:
            self.destroy()
            self.on_done()
            return
        self.elapsed += 30
        self.after(30, self._tick)
