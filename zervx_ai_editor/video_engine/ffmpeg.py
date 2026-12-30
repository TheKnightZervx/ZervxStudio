"""Locate and run FFmpeg safely: no shell, progress, cancellation, readable errors."""
import logging
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from zervx_ai_editor.core.errors import CancelledError, FFmpegError, FFmpegNotFoundError
from zervx_ai_editor.core.jobs import JobControl

log = logging.getLogger(__name__)

# Hide console windows on Windows; zero elsewhere (used by tests only).
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find_tool(name: str, ffmpeg_dir: str = "") -> str:
    """Find ffmpeg or ffprobe in the configured folder, else on PATH."""
    if ffmpeg_dir:
        found = shutil.which(name, path=ffmpeg_dir)
    else:
        found = shutil.which(name)
    if not found:
        raise FFmpegNotFoundError(
            f"{name} was not found. Install it with 'winget install Gyan.FFmpeg' "
            "or choose the FFmpeg folder in settings.")
    return found


def run_ffmpeg(args, *, ffmpeg_dir="", duration=None, control: JobControl | None = None,
               loglevel="error", log_failure=True, cwd=None) -> str:
    """Run ffmpeg and return its log output. `duration` enables progress reports."""
    control = control or JobControl()
    control.checkpoint()
    command = [find_tool("ffmpeg", ffmpeg_dir), "-hide_banner", "-nostdin", "-nostats",
               "-loglevel", loglevel, "-progress", "pipe:1", *map(str, args)]
    # stderr goes to a file so a chatty run can never fill a pipe and hang.
    with tempfile.TemporaryFile() as errors:
        try:
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors,
                                       creationflags=NO_WINDOW, cwd=cwd)
        except OSError as exc:
            raise FFmpegError(f"Could not start FFmpeg: {exc}") from exc
        finished = threading.Event()

        def watch_for_cancel():
            while not finished.wait(0.1):
                if control.cancelled:
                    process.kill()
                    return

        watcher = threading.Thread(target=watch_for_cancel, daemon=True)
        watcher.start()
        try:
            for raw in process.stdout:
                key, _, value = raw.decode("ascii", "replace").strip().partition("=")
                if duration and key == "out_time_us" and value.isdigit():
                    control.progress(int(value) / 1_000_000 / duration)
            code = process.wait()
        finally:
            finished.set()
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()
            watcher.join()
        errors.seek(0)
        output = errors.read().decode("utf-8", "replace")
    if control.cancelled:
        raise CancelledError("The operation was cancelled.")
    if code != 0:
        if log_failure:
            log.error("ffmpeg failed (%s): %s", code, output[-4000:])
        lines = [line for line in output.splitlines() if line.strip()]
        raise FFmpegError("FFmpeg failed: " + " | ".join(lines[-3:]))
    return output


def partial_path(output: Path) -> Path:
    """A unique temporary name that keeps the extension ffmpeg needs."""
    handle, name = tempfile.mkstemp(prefix=output.stem[:40] + ".partial-",
                                    suffix=output.suffix, dir=output.parent)
    os.close(handle)
    return Path(name)
