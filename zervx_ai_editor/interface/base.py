"""Shared building blocks for pages."""
import tkinter as tk

import customtkinter as ctk

from zervx_ai_editor.interface import theme


class Page(ctk.CTkScrollableFrame):
    title = ""
    icon = ""

    def __init__(self, master, app):
        super().__init__(master, fg_color=theme.BACKGROUND)
        self.app = app
        ctk.CTkLabel(self, text=self.title, font=(theme.FONT, 24, "bold"),
                     text_color=theme.TEXT).pack(anchor="w", pady=(4, 10), padx=8)
        self.build()

    def build(self):
        raise NotImplementedError

    def on_show(self):
        """Refresh anything that may have changed."""

    def card(self, title=""):
        frame = ctk.CTkFrame(self, fg_color=theme.CARD, border_color=theme.BORDER,
                             border_width=1, corner_radius=12)
        frame.pack(fill="x", padx=8, pady=6)
        if title:
            ctk.CTkLabel(frame, text=title, font=(theme.FONT, 14, "bold"),
                         text_color=theme.GOLD_BRIGHT).pack(anchor="w", padx=12, pady=(10, 4))
        return frame

    def row(self, parent):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=10, pady=4)
        return frame

    def note(self, parent, text):
        label = ctk.CTkLabel(parent, text=text, text_color=theme.MUTED, justify="left",
                             wraplength=720, anchor="w")
        label.pack(fill="x", padx=12, pady=4)
        return label

    def button(self, parent, text, command, danger=False):
        button = ctk.CTkButton(parent, text=text, command=lambda: self.app.safely(command),
                               fg_color=theme.DANGER if danger else theme.GOLD,
                               hover_color=theme.GOLD_HOVER,
                               text_color=theme.BACKGROUND if not danger else theme.TEXT,
                               corner_radius=8, height=34)
        button.pack(side="left", padx=4)
        return button

    def entry(self, parent, label, default="", width=120):
        variable = tk.StringVar(value=str(default))
        ctk.CTkLabel(parent, text=label, text_color=theme.TEXT).pack(side="left", padx=(6, 2))
        ctk.CTkEntry(parent, textvariable=variable, width=width).pack(side="left", padx=2)
        return variable

    def option(self, parent, label, values, default=None):
        values = [str(v) for v in values]
        variable = tk.StringVar(value=str(default) if default is not None else values[0])
        ctk.CTkLabel(parent, text=label, text_color=theme.TEXT).pack(side="left", padx=(6, 2))
        ctk.CTkOptionMenu(parent, values=values, variable=variable, width=130,
                          fg_color=theme.BORDER, button_color=theme.GOLD, button_hover_color=theme.GOLD_HOVER,\n                          text_color=theme.TEXT, dropdown_fg_color=theme.CARD).pack(side="left",
                                                                                 padx=2)
        return variable

    def check(self, parent, label, default=False):
        variable = tk.BooleanVar(value=default)
        ctk.CTkCheckBox(parent, text=label, variable=variable,
                        fg_color=theme.GOLD, hover_color=theme.GOLD_HOVER,\n                        text_color=theme.BACKGROUND).pack(side="left", padx=8)
        return variable

    def textbox(self, parent, height=160):
        box = ctk.CTkTextbox(parent, height=height, fg_color=theme.BACKGROUND, wrap="word")
        box.pack(fill="x", padx=12, pady=6)
        return box

    @staticmethod
    def set_text(box, text):
        box.delete("1.0", "end")
        box.insert("1.0", text)
