"""ZervxAiEditor: local, free AI video editing for Windows."""
from pathlib import Path

__all__ = ["__version__", "APP_NAME"]
APP_NAME = "ZervxAiEditor"
__version__ = (Path(__file__).parent / "VERSION").read_text(encoding="utf-8").strip()
