"""Main window: sidebar, pages, and one background job at a time."""
import logging
import os
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from zervx_ai_editor import APP_NAME
from zervx_ai_editor.config.settings import load_settings
from zervx_ai_editor.core.errors import CancelledError, ZervxError
from zervx_ai_editor.core.jobs import JobRunner
from zervx_ai_editor.core.logs import setup_logging
from zervx_ai_editor.core.paths import AppPaths
from zervx_ai_editor.core.pipeline import output_folder
from zervx_ai_editor.database.store import Store
from zervx_ai_editor.interface import pages_create, pages_edit, pages_manage, theme
from zervx_ai_editor.interface.splash import Splash
from zervx_ai_editor.video_engine.probe import SUPPORTED, probe

log = logging.getLogger(__name__)

PAGES = (pages_edit.Dashboard, pages_edit.VideoEditor, pages_edit.Shorts,
         pages_edit.Subtitles, pages_create.ContentPage, pages_create.ThumbnailPage,
         pages_create.AudioPage, pages_manage.YouTubePage, pages_manage.BatchPage,
         pages_manage.ProjectsPage, pages_manage.SettingsPage, pages_manage.AboutPage)


class App(ctk.CTk):
    def __init__(self, paths: AppPaths | None = None, splash_ms: int = 3000):
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=theme.BACKGROUND)
        self.withdraw()
        self.paths = (paths or AppPaths.default()).ensure()
        setup_logging(self.paths.log_dir)
        self.settings = load_settings(self.paths.settings_file)
        self.store = Store(self.paths.database_file)
        self.store.mark_interrupted()
        self.runner, self.control, self._future = JobRunner(), None, None
        self._progress, self.video, self.transcript = 0.0, None, []

        self.title(APP_NAME)
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        window_width = min(1360, max(960, screen_width - 80))
        window_height = min(860, max(620, screen_height - 120))
        self.geometry(f"{window_width}x{window_height}")
        self.minsize(min(1080, window_width), min(700, window_height))
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, width=238, fg_color=theme.SIDEBAR, corner_radius=0,
                              border_width=1, border_color=theme.BORDER)
        sidebar.grid(row=0, column=0, rowspan=2, sticky="ns")
        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=16, pady=(20, 22))
        ctk.CTkLabel(brand, text="Z", width=38, height=38, corner_radius=10,
                     fg_color=theme.GOLD, text_color=theme.BACKGROUND,
                     font=(theme.FONT, 25, "bold")).pack(side="left", padx=(0, 10))
        brand_text = ctk.CTkFrame(brand, fg_color="transparent")
        brand_text.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(brand_text, text="ZervxAiEditor", font=(theme.FONT, 17, "bold"),
                     text_color=theme.TEXT).pack(anchor="w")
        ctk.CTkLabel(brand_text, text="EDIT  •  CREATE  •  INSPIRE",
                     font=(theme.FONT, 8, "bold"), text_color=theme.GOLD).pack(anchor="w", pady=(2, 0))
        ctk.CTkFrame(sidebar, height=1, fg_color=theme.BORDER).pack(fill="x", padx=14, pady=(0, 12))
        area = ctk.CTkFrame(self, fg_color=theme.BACKGROUND)
        area.grid(row=0, column=1, sticky="nsew")
        area.grid_columnconfigure(0, weight=1)
        area.grid_rowconfigure(0, weight=1)

        bar = ctk.CTkFrame(self, fg_color=theme.SIDEBAR, corner_radius=0)
        bar.grid(row=1, column=1, sticky="ew")
        self.status_label = ctk.CTkLabel(bar, text="Ready", text_color=theme.MUTED, width=330,
                                         anchor="w")
        self.status_label.pack(side="left", padx=12, pady=6)
        self.progress = ctk.CTkProgressBar(bar, progress_color=theme.GOLD)
        self.progress.pack(side="left", fill="x", expand=True, padx=8)
        self.progress.set(0)
        self.cancel_button = ctk.CTkButton(bar, text="Cancel", width=80, state="disabled",
                                           fg_color=theme.DANGER, hover_color="#A93636", command=self.cancel)
        self.cancel_button.pack(side="right", padx=8)
        self.pause_button = ctk.CTkButton(bar, text="Pause", width=80, state="disabled",
                                          fg_color=theme.BORDER, hover_color=theme.GOLD, command=self.pause)
        self.pause_button.pack(side="right")

        self.pages, self.nav = {}, {}
        for cls in PAGES:
            page = cls(area, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[cls.title] = page
            button = ctk.CTkButton(sidebar, text=f"{cls.icon}   {cls.title}", anchor="w",
                                   width=200, fg_color="transparent",
                                   hover_color=theme.BORDER,
                                   command=lambda t=cls.title: self.show(t))
            button.pack(padx=10, pady=2)
            self.nav[cls.title] = button
        self.show("Dashboard")
        self.protocol("WM_DELETE_WINDOW", self.close)
        if splash_ms:
            Splash(self, splash_ms, self.deiconify)
        else:
            self.deiconify()

    # --- helpers used by pages -------------------------------------------
    @property
    def ffmpeg_dir(self) -> str:
        return self.settings.ffmpeg_dir

    @property
    def busy(self) -> bool:
        return self._future is not None

    def show(self, title: str) -> None:
        page = self.pages[title]
        # CTkScrollableFrame renders through its own outer frame/canvas. Raise
        # that container, not the embedded content frame, so the selected page
        # actually appears above the other scrollable pages.
        container = getattr(page, "_parent_frame", page)
        container.tkraise()
        for name, button in self.nav.items():
            button.configure(fg_color=theme.GOLD if name == title else "transparent",
                              text_color=theme.BACKGROUND if name == title else theme.TEXT)
        self.safely(page.on_show)

    def status(self, text: str) -> None:
        self.status_label.configure(text=text[:90])

    def error(self, message: str) -> None:
        self.status("Error")
        messagebox.showerror(APP_NAME, message)

    def safely(self, action) -> None:
        try:
            action()
        except ZervxError as exc:
            self.error(str(exc))
        except (OSError, ValueError, tk.TclError) as exc:
            log.exception("Action failed")
            self.error(f"Something went wrong: {exc}")

    def need_video(self):
        if not self.video:
            raise ZervxError("Open a video first.")
        return self.video

    def load_video(self, path) -> None:
        if self.busy:       # a running job's result belongs to the current video
            raise ZervxError("Wait for the current job or cancel it before changing video.")
        self.video = probe(path, self.ffmpeg_dir)
        self.transcript = []
        self.pages["AI Subtitles"].editor.delete("1.0", "end")
        self.pages["Project Manager"].name.set("")
        self.pages["AI Video Editor"].video_changed()
        self.pages["Dashboard"].on_show()
        self.status(f"Loaded {self.video.path.name}")

    def choose_video(self) -> None:
        types = " ".join("*" + s for s in SUPPORTED)
        if path := filedialog.askopenfilename(filetypes=[("Video", types)]):
            self.load_video(path)

    def open_path(self, path) -> None:
        if hasattr(os, "startfile"):
            os.startfile(path)          # the user's default Windows player or Explorer

    def open_output_folder(self) -> None:
        folder = output_folder(self.need_video().path, self.settings)
        folder.mkdir(parents=True, exist_ok=True)
        self.open_path(folder)

    def saved(self, paths) -> None:
        if paths:
            self.status(f"Saved {len(paths)} file(s) in {paths[0].parent}")

    # --- background jobs --------------------------------------------------
    def run_job(self, label: str, work, done=None) -> None:
        if self.busy:
            raise ZervxError("Another job is running. Wait for it or cancel it.")
        self._progress = 0.0
        # The worker only stores a number; widgets are updated on this thread.
        self._future, self.control = self.runner.submit(
            work, on_progress=lambda value: setattr(self, "_progress", value))
        self.status(label + "…")
        self.cancel_button.configure(state="normal")
        self.pause_button.configure(state="normal", text="Pause")
        self._poll(label, done)

    def _poll(self, label, done):
        self.progress.set(self._progress)
        if not self._future.done():
            self.after(100, self._poll, label, done)
            return
        future, self._future, self.control = self._future, None, None
        self.cancel_button.configure(state="disabled")
        self.pause_button.configure(state="disabled", text="Pause")
        try:
            result = future.result()
        except CancelledError:
            self.progress.set(0)
            self.status("Cancelled")
        except ZervxError as exc:
            self.error(str(exc))
        except Exception as exc:        # logged by the job runner
            self.error(f"{label} failed: {exc}")
        else:
            self.progress.set(1)
            self.status(f"{label}: finished")
            if done:
                self.safely(lambda: done(result))
        self.safely(self.pages["Dashboard"].on_show)

    def cancel(self):
        if self.control:
            self.control.cancel()
            self.status("Cancelling…")

    def pause(self):
        if not self.control:
            return
        paused = self.pause_button.cget("text") == "Resume"
        self.control.resume() if paused else self.control.pause()
        self.pause_button.configure(text="Pause" if paused else "Resume")

    def close(self):
        if self.busy and not messagebox.askyesno(APP_NAME, "A job is running. Stop it and quit?"):
            return
        self.cancel()
        # Preview decoding runs in its own worker pool; stop its callbacks before
        # destroying Tk widgets so a late frame cannot touch a dead window.
        editor = self.pages.get("AI Video Editor")
        preview = getattr(editor, "preview", None)
        if preview is not None:
            preview.close()
        self.runner.shutdown()
        self.destroy()


def run() -> None:
    App().mainloop()
