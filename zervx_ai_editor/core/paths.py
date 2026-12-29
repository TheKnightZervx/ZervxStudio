"""Where user data lives. Windows uses %LOCALAPPDATA%\\ZervxAiEditor."""
import os
from dataclasses import dataclass
from pathlib import Path

from zervx_ai_editor import APP_NAME


@dataclass(frozen=True)
class AppPaths:
    root: Path

    @classmethod
    def default(cls) -> "AppPaths":
        override = os.environ.get("ZERVX_HOME")
        if override:
            return cls(Path(override))
        base = os.environ.get("LOCALAPPDATA")
        return cls(Path(base) / APP_NAME if base else Path.home() / "AppData" / "Local" / APP_NAME)

    @property
    def settings_file(self) -> Path:
        return self.root / "settings.json"

    @property
    def database_file(self) -> Path:
        return self.root / "zervx.db"

    @property
    def log_dir(self) -> Path:
        return self.root / "logs"

    @property
    def models_dir(self) -> Path:
        return self.root / "models"

    def ensure(self) -> "AppPaths":
        for folder in (self.root, self.log_dir, self.models_dir):
            folder.mkdir(parents=True, exist_ok=True)
        return self
