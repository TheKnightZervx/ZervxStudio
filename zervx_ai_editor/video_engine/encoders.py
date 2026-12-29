"""Choose an H.264 encoder: NVIDIA NVENC when it really works, otherwise CPU."""
from functools import lru_cache

from zervx_ai_editor.core.errors import FFmpegError
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg


@lru_cache(maxsize=None)
def nvenc_works(ffmpeg_dir: str = "") -> bool:
    """A listed encoder may still fail without a GPU or driver, so try it."""
    try:
        run_ffmpeg(["-f", "lavfi", "-i", "color=size=256x256:rate=30:duration=0.2",
                    "-c:v", "h264_nvenc", "-f", "null", "-"], ffmpeg_dir=ffmpeg_dir, log_failure=False)
        return True
    except FFmpegError:
        return False


def video_args(preference: str = "auto", quality: int = 20, ffmpeg_dir: str = "") -> list[str]:
    if preference not in ("auto", "nvenc", "cpu"):
        raise ValueError("Encoder must be auto, nvenc or cpu.")
    if preference != "cpu" and nvenc_works(ffmpeg_dir):
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr",
                "-cq", str(quality), "-b:v", "0", "-pix_fmt", "yuv420p"]
    if preference == "nvenc":
        raise FFmpegError("NVIDIA encoding is not available. Choose 'auto' or 'cpu'.")
    return ["-c:v", "libx264", "-preset", "medium", "-crf", str(quality),
            "-pix_fmt", "yuv420p"]
