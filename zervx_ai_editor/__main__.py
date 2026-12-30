"""Developer command line, to try the engines on real videos before the interface exists."""
import argparse
import sys
from pathlib import Path

from zervx_ai_editor import APP_NAME, __version__
from zervx_ai_editor.core.errors import ZervxError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.video_engine.analysis import detect_scenes, detect_silence
from zervx_ai_editor.video_engine.autocut import remove_pauses
from zervx_ai_editor.video_engine.probe import probe


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="zervx_ai_editor", description=APP_NAME)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--self-test", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("command", choices=["gui", "info", "scenes", "silence", "remove-pauses"],
                        nargs="?", default="gui")
    parser.add_argument("video", nargs="?")
    parser.add_argument("output", nargs="?")
    args = parser.parse_args(argv)
    if args.self_test:
        # Import the complete desktop interface without creating a window. This
        # verifies the frozen GUI package and bundled resources in CI.
        from zervx_ai_editor.interface.app import App
        app = App(splash_ms=0)
        try:
            app.update_idletasks()
        finally:
            app.close()
        return 0
    if args.command == "gui":
        try:
            from zervx_ai_editor.interface.app import run
        except ImportError as exc:
            print(f"The interface needs extra packages: pip install -r requirements.txt ({exc})",
                  file=sys.stderr)
            return 1
        run()
        return 0
    if not args.video:
        parser.error(f"{args.command} needs a video file")
    try:
        if args.command == "info":
            print(probe(args.video))
        elif args.command == "scenes":
            for start, end in detect_scenes(args.video):
                print(f"{start:9.2f} - {end:9.2f}")
        elif args.command == "silence":
            for start, end in detect_silence(args.video):
                print(f"{start:9.2f} - {end:9.2f}")
        else:
            if not args.output:
                parser.error("remove-pauses needs an output file")
            if Path(args.output).exists():
                parser.error("the output file already exists; choose a new name")
            show = JobControl(lambda f: print(f"\r{f:4.0%}", end="", flush=True))
            print("\nSaved:", remove_pauses(args.video, args.output, control=show))
    except ZervxError as exc:
        print("Error:", exc, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
