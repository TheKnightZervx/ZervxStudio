import importlib
import pkgutil
import unittest
from pathlib import Path

import zervx_ai_editor

ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_versions_match(self):
        root_version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(zervx_ai_editor.__version__, root_version)

    def test_frozen_app_smoke_test_mode_imports_gui_without_opening_window(self):
        from zervx_ai_editor.__main__ import main

        self.assertEqual(main(["--self-test"]), 0)

    def test_all_modules_import(self):
        for module in pkgutil.walk_packages(zervx_ai_editor.__path__, "zervx_ai_editor."):
            try:
                importlib.import_module(module.name)
            except ModuleNotFoundError as exc:
                if exc.name not in ("tkinter", "customtkinter"):
                    raise


if __name__ == "__main__":
    unittest.main()
