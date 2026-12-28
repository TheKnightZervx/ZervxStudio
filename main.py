"""ZervxStudio — mobile-first AI assistant."""
import json
import os
import threading
from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex

from ai_engine import AIClient, AIError

BG = "#0B1020"
PANEL = "#131B2E"
PANEL_2 = "#1B2740"
ACCENT = "#7C5CFC"
TEXT = "#F4F6FF"
MUTED = "#9AA7C2"
USER_BUBBLE = "#26365B"
AI_BUBBLE = "#17243B"


def color(value):
    return get_color_from_hex(value)


class MessageBubble(BoxLayout):
    def __init__(self, speaker, message, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None,
                         padding=(dp(13), dp(10)), spacing=dp(5), **kwargs)
        self.size_hint_x = 0.94
        self.pos_hint = {"right": 1} if speaker == "You" else {"x": 0}
        self.background_color = color(USER_BUBBLE if speaker == "You" else AI_BUBBLE)
        title = Label(text=speaker, color=color("#B9A9FF" if speaker != "You" else "#9EC5FF"),
                      bold=True, font_size="12sp", size_hint_y=None, height=dp(20),
                      halign="left", valign="middle")
        title.bind(size=lambda w, s: setattr(w, "text_size", s))
        body = Label(text=message, color=color(TEXT), font_size="15sp",
                     size_hint_y=None, halign="left", valign="top")
        body.bind(width=lambda w, v: setattr(w, "text_size", (max(v-dp(4), dp(40)), None)))
        body.bind(texture_size=lambda w, s: setattr(w, "height", s[1] + dp(5)))
        self.add_widget(title)
        self.add_widget(body)
        self.bind(minimum_height=self.setter("height"))


class ZervxStudioApp(App):
    title = "ZervxStudio"

    def build(self):
        self.settings_path = os.path.join(self.user_data_dir, "settings.json")
        self.settings = self.load_settings()
        self.api_key = ""  # Kept in memory only; never written to the settings file.
        self.history = []
        self.busy = False

        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        root.canvas.before.clear()
        with root.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*color(BG))
            self.bg_rect = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=self._sync_bg, size=self._sync_bg)

        header = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(8))
        brand = BoxLayout(orientation="vertical", spacing=0)
        brand.add_widget(Label(text="[b]ZervxStudio[/b]", markup=True, color=color(TEXT),
                               font_size="21sp", halign="left", valign="middle"))
        brand.add_widget(Label(text="YOUR AI, YOUR SPACE", color=color(MUTED),
                               font_size="9sp", halign="left", valign="top"))
        header.add_widget(brand)
        settings_btn = Button(text="⚙", size_hint_x=None, width=dp(48),
                              background_normal="", background_color=color(PANEL_2),
                              color=color(TEXT), font_size="22sp")
        settings_btn.bind(on_release=lambda *_: self.open_settings())
        header.add_widget(settings_btn)
        root.add_widget(header)

        self.status = Label(text="Ready when you are", color=color(MUTED),
                            size_hint_y=None, height=dp(22), font_size="12sp",
                            halign="left", valign="middle")
        root.add_widget(self.status)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.messages = BoxLayout(orientation="vertical", size_hint_y=None,
                                  spacing=dp(12), padding=(0, dp(8)))
        self.messages.bind(minimum_height=self.messages.setter("height"))
        self.scroll.add_widget(self.messages)
        root.add_widget(self.scroll)

        if not self.settings.get("model") or not self.settings.get("base_url"):
            self.add_message("ZervxStudio", "Hey! I'm ready. Open settings to connect an AI provider, then send me a message.")
        else:
            self.add_message("ZervxStudio", "Welcome back. What would you like to work on?")

        composer = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(8),
                             padding=(dp(6), dp(5)))
        self.prompt = TextInput(hint_text="Message ZervxStudio...", multiline=False,
                                font_size="15sp", foreground_color=color(TEXT),
                                hint_text_color=color(MUTED), cursor_color=color(ACCENT),
                                background_normal="", background_active="",
                                background_color=color(PANEL_2), padding=(dp(12), dp(17)))
        self.prompt.bind(on_text_validate=self.send_message)
        composer.add_widget(self.prompt)
        self.send_btn = Button(text="➤", size_hint_x=None, width=dp(54),
                               background_normal="", background_color=color(ACCENT),
                               color=color(TEXT), font_size="22sp")
        self.send_btn.bind(on_release=self.send_message)
        composer.add_widget(self.send_btn)
        root.add_widget(composer)
        return root

    def _sync_bg(self, widget, *_):
        self.bg_rect.pos = widget.pos
        self.bg_rect.size = widget.size

    def load_settings(self):
        try:
            with open(self.settings_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {"base_url": data.get("base_url", ""),
                        "model": data.get("model", "")}
        except (OSError, ValueError, TypeError):
            return {"base_url": "", "model": ""}

    def save_settings(self):
        os.makedirs(self.user_data_dir, exist_ok=True)
        safe_settings = {"base_url": self.settings.get("base_url", ""),
                         "model": self.settings.get("model", "")}
        with open(self.settings_path, "w", encoding="utf-8") as f:
            json.dump(safe_settings, f, indent=2)

    def add_message(self, speaker, message):
        bubble = MessageBubble(speaker, message)
        self.messages.add_widget(bubble)
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.1)

    def open_settings(self):
        panel = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))
        panel.add_widget(Label(text="Connect your AI provider", color=color(TEXT),
                               font_size="18sp", size_hint_y=None, height=dp(34)))
        endpoint = TextInput(text=self.settings.get("base_url", ""),
                             hint_text="API base URL (e.g. https://api.example.com/v1)",
                             multiline=False, size_hint_y=None, height=dp(48),
                             foreground_color=color(TEXT), hint_text_color=color(MUTED),
                             background_color=color(PANEL_2))
        model = TextInput(text=self.settings.get("model", ""),
                          hint_text="Model name", multiline=False,
                          size_hint_y=None, height=dp(48),
                          foreground_color=color(TEXT), hint_text_color=color(MUTED),
                          background_color=color(PANEL_2))
        key = TextInput(password=True, hint_text="API key (kept in memory only)",
                        multiline=False, size_hint_y=None, height=dp(48),
                        foreground_color=color(TEXT), hint_text_color=color(MUTED),
                        background_color=color(PANEL_2))
        panel.add_widget(endpoint)
        panel.add_widget(model)
        panel.add_widget(key)
        panel.add_widget(Label(text="For this prototype, the key is not saved after closing the app. A secure backend is recommended before public release.",
                               color=color(MUTED), font_size="11sp",
                               size_hint_y=None, height=dp(48)))
        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        popup = Popup(title="Settings", content=panel, size_hint=(0.94, None),
                      height=dp(390), separator_color=color(ACCENT),
                      background_color=color(PANEL))
        cancel = Button(text="Cancel", background_normal="",
                        background_color=color(PANEL_2))
        save = Button(text="Save", background_normal="",
                      background_color=color(ACCENT))
        cancel.bind(on_release=popup.dismiss)
        def do_save(*_):
            self.settings["base_url"] = endpoint.text.strip().rstrip("/")
            self.settings["model"] = model.text.strip()
            self.api_key = key.text.strip()
            self.save_settings()
            self.status.text = "Provider settings saved" if self.api_key else "Settings saved — enter an API key to chat"
            popup.dismiss()
        save.bind(on_release=do_save)
        actions.add_widget(cancel)
        actions.add_widget(save)
        panel.add_widget(actions)
        popup.open()

    def send_message(self, *_):
        prompt = self.prompt.text.strip()
        if not prompt or self.busy:
            return
        if not self.settings.get("base_url") or not self.settings.get("model") or not self.api_key:
            self.open_settings()
            self.status.text = "Connect a provider and enter its API key first"
            return
        self.prompt.text = ""
        self.add_message("You", prompt)
        self.history.append({"role": "user", "content": prompt})
        self.busy = True
        self.send_btn.disabled = True
        self.status.text = "ZervxStudio is thinking..."
        client = AIClient(self.settings["base_url"], self.settings["model"], self.api_key)
        threading.Thread(target=self._ask_ai, args=(client,), daemon=True).start()

    def _ask_ai(self, client):
        try:
            answer = client.reply(self.history)
            Clock.schedule_once(lambda dt: self._finish_reply(answer, None), 0)
        except AIError as exc:
            Clock.schedule_once(lambda dt: self._finish_reply(None, str(exc)), 0)
        except Exception:
            Clock.schedule_once(lambda dt: self._finish_reply(None, "Something went wrong. Check your connection and provider settings."), 0)

    def _finish_reply(self, answer, error):
        self.busy = False
        self.send_btn.disabled = False
        if error:
            self.status.text = "Couldn't get a response"
            self.add_message("ZervxStudio", error)
            if self.history and self.history[-1]["role"] == "user":
                self.history.pop()
        else:
            self.history.append({"role": "assistant", "content": answer})
            self.add_message("ZervxStudio", answer)
            self.status.text = "Ready"
