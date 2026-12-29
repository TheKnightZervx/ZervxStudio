"""SRT and ASS subtitle files: reading, writing and styles."""
import re
from dataclasses import dataclass, replace
from pathlib import Path

from zervx_ai_editor.core.errors import MediaError
from zervx_ai_editor.subtitle_engine.model import Segment, Word

_RTL = re.compile(r"[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")
POSITIONS = {"bottom": 2, "middle": 5, "top": 8}


@dataclass(frozen=True)
class Style:
    font: str = "Arial"
    size: int = 0                  # 0: chosen from the video height
    color: str = "#FFFFFF"
    highlight: str = "#FFD400"
    outline: str = "#000000"
    position: str = "bottom"
    animation: str = "pop"         # none | pop | fade
    highlight_words: bool = True
    box: bool = False


STYLES = {
    "Bold Pop": Style(),
    "Clean": Style(highlight_words=False, animation="none"),
    "Neon": Style(color="#E9D5FF", highlight="#22D3EE", outline="#4C1D95"),
    "Boxed": Style(box=True, animation="fade"),
}


def _colour(value: str) -> str:
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise MediaError(f"Colours look like #RRGGBB, not {value!r}.")
    return f"&H00{value[5:7]}{value[3:5]}{value[1:3]}".upper()


def _escape(text: str) -> str:
    """Stop transcript text from being read as ASS formatting commands."""
    return (text.replace("\\", "\u29f5").replace("{", "(").replace("}", ")")
            .replace("\r", "").replace("\n", " "))


def group_lines(segments, max_chars: int = 24, max_seconds: float = 3.0) -> list[Segment]:
    """Split long speech into short lines that stay readable on a phone."""
    lines = []
    for segment in segments:
        words = segment.words
        if not words:           # no word timing: share the time by character count
            parts = segment.text.split()
            total, position, words = sum(map(len, parts)) or 1, segment.start, []
            for part in parts:
                end = position + (segment.end - segment.start) * len(part) / total
                words.append(Word(position, end, part))
                position = end
        group: list[Word] = []
        for word in words:
            text = " ".join(w.text for w in [*group, word])
            if group and (len(text) > max_chars or word.end - group[0].start > max_seconds):
                lines.append(_line(group))
                group = []
            group.append(word)
        if group:
            lines.append(_line(group))
    return lines


def _line(words) -> Segment:
    return Segment(words[0].start, words[-1].end, " ".join(w.text for w in words), tuple(words))


def _srt_time(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def _ass_time(seconds: float) -> str:
    cs = max(0, round(seconds * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def to_srt(segments) -> str:
    return "".join(f"{i}\n{_srt_time(s.start)} --> {_srt_time(s.end)}\n{s.text.strip()}\n\n"
                   for i, s in enumerate(segments, 1))


def parse_srt(text: str) -> list[Segment]:
    stamp = r"(\d+):(\d\d):(\d\d)[,.](\d{3})"
    result = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").lstrip("\ufeff")):
        lines = block.strip().split("\n")
        for index, line in enumerate(lines):
            match = re.search(stamp + r"\s*-->\s*" + stamp, line)
            if match:
                n = [int(v) for v in match.groups()]
                start = n[0] * 3600 + n[1] * 60 + n[2] + n[3] / 1000
                end = n[4] * 3600 + n[5] * 60 + n[6] + n[7] / 1000
                body = re.sub(r"<[^>]+>", "", " ".join(lines[index + 1:])).strip()
                if body and end > start:
                    result.append(Segment(start, end, body))
                break
    return result


def read_srt(path) -> list[Segment]:
    try:
        segments = parse_srt(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError) as exc:
        raise MediaError(f"Could not read the subtitle file as UTF-8: {exc}") from exc
    if not segments:
        raise MediaError("No subtitles were found in that file.")
    return segments


def to_ass(segments, style: Style, width: int, height: int, hook: str = "") -> str:
    if style.position not in POSITIONS:
        raise MediaError("Position must be bottom, middle or top.")
    size = style.size or max(18, round(min(height * 0.045, width * 0.08)))
    font = re.sub(r"[,\r\n]", " ", style.font)
    margin_v = round(height * (0.18 if height > width else 0.07))
    margin_h = round(width * 0.06)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{font},{size},{_colour(style.color)},{_colour(style.color)},{_colour(style.outline)},&H80000000,-1,0,0,0,100,100,0,0,{3 if style.box else 1},{max(2, size // 14)},1,{POSITIONS[style.position]},{margin_h},{margin_h},{margin_v},-1
Style: Hook,{font},{round(size * 1.15)},{_colour(style.highlight)},{_colour(style.color)},{_colour(style.outline)},&H80000000,-1,0,0,0,100,100,0,0,1,{max(3, size // 10)},1,8,{margin_h},{margin_h},{round(height * 0.1)},-1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    entrance = {"none": "", "fade": r"{\fad(120,80)}",
                "pop": r"{\fscx80\fscy80\t(0,120,\fscx100\fscy100)}"}[style.animation]
    events = []

    def add(start, end, text, name="Main", layer=0):
        if end - start >= 0.01:
            events.append(f"Dialogue: {layer},{_ass_time(start)},{_ass_time(end)},{name},,0,0,0,,{text}")

    if hook.strip():
        add(0, 3, r"{\fad(100,200)}" + _escape(hook.strip()), "Hook", 1)
    for line in group_lines(segments, max_chars=24 if height > width else 42):
        # Colour changes inside a right-to-left line can reorder words, so Arabic
        # is highlighted as a whole line rather than word by word.
        if style.highlight_words and line.words and not _RTL.search(line.text):
            for index, word in enumerate(line.words):
                start = line.start if index == 0 else word.start
                end = line.words[index + 1].start if index + 1 < len(line.words) else line.end
                parts = [_escape(w.text) for w in line.words]
                parts[index] = (f"{{\\1c{_colour(style.highlight)}&}}{parts[index]}"
                                f"{{\\1c{_colour(style.color)}&}}")
                add(start, end, (entrance if index == 0 else "") + " ".join(parts))
        else:
            add(line.start, line.end, entrance + _escape(line.text))
    return header + "\n".join(events) + "\n"


def with_overrides(name: str, **changes) -> Style:
    return replace(STYLES[name], **changes)
