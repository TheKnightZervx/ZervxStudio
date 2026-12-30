"""YouTube, batch queue, projects, settings and about."""
import datetime
import math
import tkinter as tk
import webbrowser
from dataclasses import fields
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from zervx_ai_editor import APP_NAME, __version__
from zervx_ai_editor.config.settings import ENCODERS, Settings, save_settings
from zervx_ai_editor.core.errors import ZervxError
from zervx_ai_editor.core.pipeline import KINDS, BatchProcessor
from zervx_ai_editor.interface import theme
from zervx_ai_editor.interface.base import Page
from zervx_ai_editor.interface.timeline_model import TimelineModel
from zervx_ai_editor.video_engine.probe import probe
from zervx_ai_editor.youtube.client import Upload, YouTubeClient, read_client_file
from zervx_ai_editor.youtube.tokens import TokenStore


class YouTubePage(Page):
    title, icon = "YouTube Studio", "▶"

    def build(self):
        card = self.card("Channel")
        row = self.row(card)
        self.client_file = self.entry(row, "OAuth client file",
                                      self.app.paths.root / "client_secret.json", 360)
        self.button(row, "Browse", self.browse)
        row = self.row(card)
        self.button(row, "Connect", self.connect)
        self.button(row, "Show channel", self.channel)
        self.button(row, "List my videos", self.list_videos)
        self.button(row, "Disconnect", self.disconnect, danger=True)
        self.info = self.note(card, "Setup steps are in docs/YOUTUBE_SETUP.md. Sign-in happens "
                                    "on Google's page; no password is asked for here.")
        self.videos_info = self.note(card, "Your recent channel videos will appear here.")
        self.video_items = {}
        row = self.row(card)
        self.video_choice = tk.StringVar(value="Load channel videos first")
        self.video_menu = ctk.CTkOptionMenu(
            row, variable=self.video_choice, values=["Load channel videos first"], width=360,
            fg_color=theme.BORDER, button_color=theme.GOLD,
            button_hover_color=theme.GOLD_HOVER, text_color=theme.TEXT,
            dropdown_fg_color=theme.CARD)
        self.video_menu.pack(side="left", padx=4)
        self.button(row, "Select video", self.select_video)
        self.button(row, "Import local original", self.import_selected_source)
        row = self.row(card)
        self.video_id = self.entry(row, "YouTube video ID", "", 260)
        self.button(row, "Open selected video", self.open_video)
        self.note(card, "YouTube's Data API cannot download the source video. Select a channel "
                        "video above, then import your own local original here to edit it. "
                        "Export the finished edit and add that file to the publishing queue.")
        self.note(card, "Failed or interrupted uploads need manual review. Check your channel before "
                        "adding the video again so an uncertain upload is not accidentally duplicated.")
        card = self.card("Add to publishing queue")
        row = self.row(card)
        self.file = self.entry(row, "Video file", "", 360)
        self.button(row, "Browse", self.browse_video)
        row = self.row(card)
        self.title_text = self.entry(row, "Title", "", 420)
        self.description = self.textbox(card, 80)
        row = self.row(card)
        self.tags = self.entry(row, "Tags (comma separated)", "", 360)
        row = self.row(card)
        self.privacy = self.option(row, "Visibility", ["private", "unlisted", "public"])
        self.kids = self.option(row, "Made for kids?", ["choose", "no", "yes"])
        self.when = self.entry(row, "Schedule (YYYY-MM-DD HH:MM)", "", 150)
        row = self.row(card)
        self.button(row, "Add to queue", self.queue)
        card = self.card("Publishing queue")
        self.list = self.note(card, "")
        row = self.row(card)
        self.button(row, "Publish next (asks first)", self.publish)
        self.button(row, "Check status", self.check_status)
        self.button(row, "Remove next unfinished", self.remove, danger=True)

    def client(self):
        client_id, secret = read_client_file(self.client_file.get())
        return YouTubeClient(client_id, secret,
                             TokenStore(self.app.paths.root / "youtube_token.bin"))

    def browse(self):
        if path := filedialog.askopenfilename(filetypes=[("JSON", "*.json")]):
            self.client_file.set(path)

    def browse_video(self):
        if path := filedialog.askopenfilename():
            self.file.set(path)

    def connect(self):
        client = self.client()

        def work(control):
            client.connect(control=control)
            return client.channel()

        self.app.run_job("Waiting for Google sign-in", work, self.show_channel)

    def channel(self):
        client = self.client()
        self.app.run_job("Reading channel", lambda c: client.channel(), self.show_channel)

    def show_channel(self, data):
        self.info.configure(text=f"{data['title']}  •  subscribers: {data['subscribers']}  •  "
                                 f"videos: {data['videos']}")

    def list_videos(self):
        client = self.client()
        self.app.run_job("Loading channel videos", lambda c: client.my_videos(),
                         self.show_videos)

    def show_videos(self, videos):
        self.videos_info.configure(text="\n".join(
            f"{item['title']}  •  {item['video_id']}  •  {item['published_at']}"
            for item in videos) or "No public or accessible uploads were returned.")
        self.video_items = {
            f"{item['title']} — {item['video_id']}": item for item in videos
        }
        choices = list(self.video_items) or ["No videos available"]
        self.video_menu.configure(values=choices)
        self.video_choice.set(choices[0])
        if videos:
            self.select_video()

    def select_video(self):
        item = self.video_items.get(self.video_choice.get())
        if not item:
            raise ZervxError("Load your channel videos first, then choose a video.")
        self.video_id.set(item["video_id"])
        self.title_text.set(item["title"])

    def import_selected_source(self):
        self.select_video()
        path = filedialog.askopenfilename(filetypes=[
            ("Video", "*.mp4 *.mkv *.mov *.avi *.webm"), ("All files", "*.*")])
        if not path:
            return
        video_id = self.video_id.get()
        self.app.load_video(path)
        self.app.show("AI Video Editor")
        self.app.status(f"Local source loaded for YouTube video {video_id}; edit and export it.")

    def open_video(self):
        video_id = self.video_id.get().strip()
        if not video_id or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for ch in video_id):
            raise ZervxError("Enter a valid YouTube video ID.")
        webbrowser.open("https://www.youtube.com/watch?v=" + video_id)

    def disconnect(self):
        if self.app.busy:
            raise ZervxError("Wait for the current job to finish or cancel it before disconnecting YouTube.")
        TokenStore(self.app.paths.root / "youtube_token.bin").delete()
        self.video_items.clear()
        self.video_menu.configure(values=["Load channel videos first"])
        self.video_choice.set("Load channel videos first")
        self.video_id.set("")
        self.title_text.set("")
        self.videos_info.configure(text="Your recent channel videos will appear here.")
        self.info.configure(text="Disconnected. The saved sign-in was deleted.")

    def data(self):
        when = self.when.get().strip()
        if when:
            try:
                datetime.datetime.strptime(when, "%Y-%m-%d %H:%M")
            except ValueError as exc:
                raise ZervxError("Write the time as YYYY-MM-DD HH:MM.") from exc
        return {"path": self.file.get().strip(), "title": self.title_text.get().strip(),
                "description": self.description.get("1.0", "end").strip(),
                "tags": [t.strip() for t in self.tags.get().split(",") if t.strip()],
                "privacy": self.privacy.get(), "publish_at": when,
                "made_for_kids": {"yes": True, "no": False}.get(self.kids.get())}

    @staticmethod
    def to_upload(data):
        when = data["publish_at"]
        return Upload(Path(data["path"]), data["title"], data["description"], data["tags"],
                      data["privacy"], datetime.datetime.strptime(
                          when, "%Y-%m-%d %H:%M").astimezone() if when else None,
                      data["made_for_kids"])

    def queue(self):
        data = self.data()
        self.to_upload(data).body()            # validate before queuing
        if not Path(data["path"]).is_file():
            raise ZervxError("Choose an existing video file.")
        self.app.store.add_upload(data)
        self.on_show()

    def on_show(self):
        items = self.app.store.uploads()
        self.list.configure(text="\n".join(
            f"#{i['id']}  {i['status']:<10} {i['data']['title']}  {i['video_id']}"
            for i in items[-10:]) or "The queue is empty.")

    def next_waiting(self):
        item = next((i for i in self.app.store.uploads() if i["status"] == "waiting"), None)
        if not item:
            raise ZervxError("No new upload is waiting. Review failed or interrupted items first.")
        return item

    def remove(self):
        if self.app.busy:
            raise ZervxError("Wait for the current job before changing the publishing queue.")
        item = next((i for i in self.app.store.uploads() if i["status"] != "uploaded"), None)
        if not item:
            raise ZervxError("There is no unfinished queue item to remove.")
        self.app.store.remove_upload(item["id"])
        self.on_show()

    def publish(self):
        item = self.next_waiting()
        data = item["data"]
        upload = self.to_upload(data)
        upload.body()
        when = data["publish_at"] or "immediately"
        if not messagebox.askyesno(APP_NAME, f"Upload to your channel?\n\n{data['title']}\n"
                                   f"Visibility: {data['privacy']}\nWhen: {when}"):
            return
        client = self.client()

        self.app.store.set_upload(item["id"], "uploading")

        def work(control):
            try:
                video_id = client.upload(upload, approved=True, control=control)
            except Exception:
                self.app.store.set_upload(item["id"], "failed")
                raise
            self.app.store.set_upload(item["id"], "uploaded", video_id)
            return video_id

        def done(video_id):
            self.on_show()
            self.app.status(f"Uploaded: {video_id}. Check its visibility on YouTube.")

        try:
            self.app.run_job("Uploading", work, done)
        except Exception:
            self.app.store.set_upload(item["id"], "waiting")
            raise

    def check_status(self):
        done = [i for i in self.app.store.uploads() if i["video_id"]]
        if not done:
            raise ZervxError("Nothing has been uploaded yet.")
        client, video_id = self.client(), done[-1]["video_id"]
        self.app.run_job("Checking", lambda c: client.video_status(video_id), lambda s:
                         self.app.status(f"{video_id}: {s.get('uploadStatus')}, "
                                         f"{s.get('privacyStatus')} {s.get('processing')}"))


class BatchPage(Page):
    title, icon = "Batch Processing", "⧉"

    def build(self):
        card = self.card("Add videos")
        row = self.row(card)
        self.kind = self.option(row, "Task", list(KINDS.values()))
        self.download = self.check(row, "Allow speech model download", False)
        self.button(row, "Choose videos", self.add)
        row = self.row(card)
        self.button(row, "Start queue", self.start)
        self.button(row, "Retry unfinished", self.retry)
        self.note(card, "Jobs run one after another. Pause and Cancel are at the bottom of the "
                        "window. Pause takes effect between steps.")
        self.list = self.note(self.card("History"), "")

    def batch(self):
        return BatchProcessor(self.app.store, self.app.settings,
                              models_dir=self.app.paths.models_dir)

    def add(self):
        paths = filedialog.askopenfilenames(filetypes=[("Video", "*.mp4 *.mkv *.mov *.avi *.webm")])
        if paths:
            kind = next(k for k, label in KINDS.items() if label == self.kind.get())
            self.batch().add(kind, paths, {"allow_download": self.download.get()})
            self.on_show()

    def retry(self):
        if self.app.busy:
            raise ZervxError("Wait for the current job first.")
        self.batch().retry()
        self.on_show()

    def start(self):
        batch = self.batch()

        def done(summary):
            self.on_show()
            self.app.status(f"Queue finished: {summary['done']} done, {summary['failed']} failed.")

        self.app.run_job("Processing queue", batch.run, done)

    def on_show(self):
        self.list.configure(text="\n".join(
            f"#{j['id']}  {j['status']:<11} {KINDS.get(j['kind'], j['kind'])}: "
            f"{Path(j['source']).name}  {j['error'][:80]}"
            for j in self.app.store.jobs()[-20:]) or "No jobs yet.")


class ProjectsPage(Page):
    title, icon = "Project Manager", "▤"

    def build(self):
        card = self.card("Projects")
        row = self.row(card)
        self.name = self.entry(row, "Name", "", 260)
        self.button(row, "Save current", self.save)
        self.button(row, "Open", self.open)
        self.button(row, "Remove from list", self.delete, danger=True)
        self.note(card, "A project remembers the video, timeline edits and subtitles. Removing it "
                        "never deletes video files.")
        self.list = self.note(card, "")

    def save(self):
        info = self.app.need_video()
        name = self.name.get().strip() or info.path.stem
        subtitles = [[s.start, s.end, s.text]
                     for s in self.app.pages["AI Subtitles"].current()]
        old = self.app.store.projects().get(name)
        if old and old["video"] != str(info.path) and not messagebox.askyesno(
                APP_NAME, f"Replace the project '{name}'? It belongs to another video."):
            return
        timeline = self.app.pages["AI Video Editor"].timeline
        self.app.store.save_project(name, {
            "schema_version": 2,
            "video": str(info.path),
            "subtitles": subtitles,
            "timeline_segments": timeline.model.export_segments(),
        })
        self.name.set(name)
        self.on_show()

    def get(self):
        project = self.app.store.projects().get(self.name.get().strip())
        if project is None:
            raise ZervxError("Type the name of a saved project.")
        return project

    def open(self):
        from zervx_ai_editor.subtitle_engine.model import Segment

        project = self.get()
        if not isinstance(project, dict):
            raise ZervxError("This project is damaged: its saved data is not an object.")
        version = project.get("schema_version", 1)
        if isinstance(version, bool) or not isinstance(version, int) or version not in (1, 2):
            raise ZervxError("This project uses an unsupported version. Update ZervxAiEditor.")
        raw_video = project.get("video")
        if not isinstance(raw_video, str) or not raw_video.strip():
            raise ZervxError("This project does not contain a valid video path.")
        video_path = Path(raw_video)
        if not video_path.is_file():
            raise ZervxError(
                f"Project media is missing: {video_path}. Locate the original video and reopen it."
            )

        # Validate every saved edit before changing the currently open project.
        try:
            info = probe(video_path, self.app.settings.ffmpeg_dir)
            candidate_timeline = TimelineModel(info.duration)
            if "timeline_segments" in project:
                candidate_timeline.set_segments(project["timeline_segments"])
            raw_subtitles = project.get("subtitles", [])
            if not isinstance(raw_subtitles, list):
                raise ValueError("Subtitle data must be a list.")
            segments = []
            for item in raw_subtitles:
                if not isinstance(item, (list, tuple)) or len(item) != 3:
                    raise ValueError("Each subtitle must contain start, end and text.")
                start, end, text = item
                if (isinstance(start, bool) or isinstance(end, bool)
                        or not isinstance(text, str)):
                    raise ValueError("Subtitle times must be numbers and text must be a string.")
                start, end = float(start), float(end)
                if (not math.isfinite(start) or not math.isfinite(end)
                        or start < 0 or end <= start or end > info.duration):
                    raise ValueError("Subtitle times must be finite and inside the video.")
                segments.append(Segment(start, end, text))
        except (TypeError, ValueError, KeyError) as exc:
            raise ZervxError(f"This project's saved data is invalid: {exc}") from exc

        self.app.load_video(video_path)
        timeline = self.app.pages["AI Video Editor"].timeline
        timeline.model.set_segments(candidate_timeline.export_segments())
        timeline.selected_clip_id = (
            timeline.model.clips[0].id if timeline.model.clips else None
        )
        timeline.marker = 0.0
        timeline.draw()
        page = self.app.pages["AI Subtitles"]
        page.load(segments)
        self.app.status("Project opened.")

    def delete(self):
        self.get()
        self.app.store.delete_project(self.name.get().strip())
        self.on_show()

    def on_show(self):
        self.list.configure(text="\n".join(self.app.store.projects()) or "No saved projects.")


class SettingsPage(Page):
    title, icon = "Settings", "⚙"
    labels = {"ffmpeg_dir": "FFmpeg folder (empty: PATH)",
              "output_dir": "Output folder (empty: beside video)", "encoder": "Encoder",
              "quality": "Quality (lower is better)", "silence_db": "Silence level (dB)",
              "min_silence_s": "Shortest pause (s)", "scene_threshold": "Scene sensitivity"}

    def build(self):
        card = self.card("Preferences")
        self.values = {}
        for item in fields(Settings):
            row = self.row(card)
            current = getattr(self.app.settings, item.name)
            label = self.labels[item.name]
            self.values[item.name] = (
                self.option(row, label, ENCODERS, current) if item.name == "encoder"
                else self.entry(row, label, current, 300 if item.type is str else 80))
            if item.name in ("ffmpeg_dir", "output_dir"):
                self.button(row, "Browse", lambda name=item.name: self.browse_folder(name))
        self.button(self.row(card), "Save settings", self.save)

        account = self.card("Connected accounts")
        self.note(account, "Switch the Google account used by YouTube Studio. This removes the "
                           "saved YouTube sign-in; connect again with the other Google account.")
        self.button(self.row(account), "Change YouTube account", self.change_youtube_account)

        # Subscription catalogue is informational until a payment provider and
        # server-side entitlement verification are configured. Never imply a
        # purchase or activate paid features from this local screen.
        plans = self.card("Plans & subscription")
        self.note(plans, "Choose a plan when subscriptions launch. Prices and billing "
                        "will be announced after payment support is verified. "
                        "No payment is collected in this preview.")
        self.plan_status = self.note(plans, "Current access: Free preview • No active subscription")
        catalogue = (
            ("FREE", "Free forever", (
                "Core video editing and manual exports",
                "Local projects and subtitle tools",
                "No payment required",
            )),
            ("CREATOR", "Creator • Subscription", (
                "Everything in Free",
                "Advanced AI-assisted creation tools",
                "Shorts and content workflow upgrades",
                "Higher usage allowances when available",
            )),
            ("STUDIO", "Studio • Subscription", (
                "Everything in Creator",
                "Batch and multi-project productivity tools",
                "Advanced creator workflow features",
                "Priority feature access",
            )),
        )
        for name, heading, features in catalogue:
            plan = self.card(heading)
            self.note(plan, "  •  ".join(features))
            self.note(plan, "Price: Coming soon")
            self.button(self.row(plan), "Selected" if name == "FREE" else "Coming soon",
                        lambda n=name: self.select_plan(n))

    def browse_folder(self, setting_name):
        if setting_name not in ("ffmpeg_dir", "output_dir"):
            raise ZervxError("That setting does not accept a folder.")
        current = self.values[setting_name].get().strip()
        initial = current if Path(current).is_dir() else str(Path.home())
        selected = filedialog.askdirectory(
            title="Choose FFmpeg folder" if setting_name == "ffmpeg_dir"
            else "Choose output folder",
            initialdir=initial, mustexist=True)
        if selected:
            self.values[setting_name].set(selected)

    def change_youtube_account(self):
        if not messagebox.askyesno(
                APP_NAME,
                "Remove the saved YouTube sign-in and choose another Google account next time?"):
            return
        # Reuse the YouTube page's disconnect flow so the saved credential and
        # all channel-specific UI state are cleared together. This prevents a
        # previous account's videos from remaining selectable after a switch.
        youtube = self.app.pages["YouTube Studio"]
        youtube.disconnect()
        self.app.show("YouTube Studio")
        self.app.status("YouTube account disconnected. Select Connect and sign in with another account.")

    def select_plan(self, name):
        if name != "FREE":
            self.app.status("Subscriptions are not active yet. No charge was made.")
            return
        self.plan_status.configure(text="Current access: Free preview • No active subscription")
        self.app.status("Free preview selected.")

    def save(self):
        data = {}
        try:
            for item in fields(Settings):
                text = self.values[item.name].get().strip()
                data[item.name] = item.type(text) if item.type is not str else text
        except ValueError as exc:
            raise ZervxError("A number setting contains text.") from exc
        settings = Settings(**data)
        save_settings(settings, self.app.paths.settings_file)
        # Update in place so everything holding the settings sees the change.
        for key, value in data.items():
            setattr(self.app.settings, key, value)
        self.app.status("Settings saved.")


class AboutPage(Page):
    title, icon = f"About {APP_NAME}", "ⓘ"

    def build(self):
        card = self.card(f"{APP_NAME} {__version__}")
        self.note(card, "Free, local AI video editing for Windows 10 and 11.\n\n"
                        "Built with FFmpeg, OpenCV, NumPy, Pillow, CustomTkinter and, "
                        "optionally, Faster-Whisper.\n\nHighlights and written suggestions are "
                        "aids, not guarantees. Review everything before publishing.")
        self.note(card, f"Data folder: {self.app.paths.root}")
