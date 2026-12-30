"""User settings stored as JSON. No secrets are ever stored here."""
import json
import logging
import math
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from zervx_ai_editor.core.errors import ConfigError

log = logging.getLogger(__name__)

ENCODERS = ("auto", "nvenc", "cpu")


@dataclass
class Settings:
    ffmpeg_dir: str = ""          # empty: search PATH
    output_dir: str = ""          # empty: next to the source video
    encoder: str = "auto"         # auto | nvenc | cpu
    quality: int = 20             # CRF/CQ: lower is better, 0-51
    silence_db: float = -35.0
    min_silence_s: float = 0.7
    scene_threshold: float = 0.3

    def validate(self) -> "Settings":
        for field in fields(self):
            value = getattr(self, field.name)
            expected = (int, float) if field.type is float else field.type
            if isinstance(value, bool) or not isinstance(value, expected):
                raise ConfigError(f"Setting '{field.name}' has the wrong type.")
        if self.encoder not in ENCODERS:
            raise ConfigError(f"Encoder must be one of: {', '.join(ENCODERS)}.")
        if not 0 <= self.quality <= 51:
            raise ConfigError("Quality must be between 0 and 51.")
        if not -90 <= self.silence_db < 0:
            raise ConfigError("Silence level must be between -90 and 0 dB.")
        if not math.isfinite(self.silence_db) or not -90 <= self.silence_db < 0:
            raise ConfigError("Silence level must be finite and between -90 and 0 dB.")
        if not math.isfinite(self.min_silence_s) or self.min_silence_s <= 0:
            raise ConfigError("Minimum silence must be finite and greater than zero.")
        if not math.isfinite(self.scene_threshold) or not 0 < self.scene_threshold < 1:
            raise ConfigError("Scene threshold must be finite and between 0 and 1.")
        return self


def load_settings(path: Path) -> Settings:
    """Return saved settings. A damaged file is set aside, never deleted."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ConfigError("Settings file must contain an object.")
        known = {f.name for f in fields(Settings)}
        return Settings(**{k: v for k, v in data.items() if k in known}).validate()
    except FileNotFoundError:
        return Settings()
    except (ValueError, ConfigError) as exc:
        backup = path.with_name(path.name + ".broken")
        os.replace(path, backup)
        log.warning("Settings were invalid (%s). Saved a copy as %s.", exc, backup)
        return Settings()


def save_settings(settings: Settings, path: Path) -> None:
    settings.validate()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
    os.replace(temp, path)
