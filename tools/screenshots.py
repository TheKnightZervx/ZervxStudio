"""Capture the splash screen and main pages (used by CI to review the design)."""
import sys
import tempfile
import time
from pathlib import Path

from PIL import ImageGrab

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.media import make_video                                  # noqa: E402
from zervx_ai_editor.core.paths import AppPaths                     # noqa: E402
from zervx_ai_editor.interface.app import App                       # noqa: E402
from zervx_ai_editor.interface.splash import Splash                 # noqa: E402


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.03)


def grab(window, out, name):
    x, y = window.winfo_rootx(), window.winfo_rooty()
    box = (x, y, x + window.winfo_width(), y + window.winfo_height())
    ImageGrab.grab(bbox=box).save(out / f"{name}.png")


def main():
    out = Path("screenshots")
    out.mkdir(exist_ok=True)
    home = Path(tempfile.mkdtemp())
    app = App(AppPaths(home / "home"), splash_ms=0)
    app.geometry("1180x700+0+0")
    splash = Splash(app, 60000, lambda: None)
    splash.lift()
    pump(app, 2)
    grab(splash, out, "0 splash")
    splash.destroy()
    app.load_video(make_video(home / "demo.mp4", "1280x720"))
    for number, name in enumerate(app.pages, 1):
        app.show(name)
        app.lift()
        pump(app, 1.5)
        grab(app, out, f"{number:02} {name}")
    app.close()


if __name__ == "__main__":
    main()
