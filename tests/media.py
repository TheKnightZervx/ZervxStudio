"""Create a tiny real test video: picture changes at 2s, silence from 2s to 4s."""
from zervx_ai_editor.video_engine.ffmpeg import run_ffmpeg


def make_video(path, size="320x180"):
    run_ffmpeg([
        "-y",
        "-f", "lavfi", "-i", f"color=c=red:size={size}:rate=30:duration=2",
        "-f", "lavfi", "-i", f"color=c=blue:size={size}:rate=30:duration=4",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
        "-filter_complex",
        "[0:v][1:v]concat=n=2:v=1:a=0[v];[2:a]volume=0:enable='between(t,2,4)'[a]",
        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", path])
    return path
