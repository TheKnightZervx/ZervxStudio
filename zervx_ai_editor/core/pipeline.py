"""The editing tasks, and a persistent queue that runs them one after another."""
from pathlib import Path

from zervx_ai_editor.audio_engine.processing import AudioOptions, enhance
from zervx_ai_editor.config.settings import Settings
from zervx_ai_editor.core.errors import CancelledError, ZervxError
from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.database.store import Store
from zervx_ai_editor.shorts_engine.generator import make_shorts
from zervx_ai_editor.subtitle_engine import transcribe as speech
from zervx_ai_editor.subtitle_engine.formats import STYLES
from zervx_ai_editor.video_engine.autocut import remove_pauses
from zervx_ai_editor.video_engine.effects import auto_edit

KINDS = {"auto_edit": "Automatic edit", "remove_pauses": "Remove pauses", "shorts": "Make Shorts",
         "subtitles": "Create subtitles", "enhance_audio": "Enhance audio"}


def output_folder(source: Path, settings: Settings) -> Path:
    return Path(settings.output_dir) if settings.output_dir else source.parent / "ZervxAiEditor"


def unused(path: Path) -> Path:
    """Never replace an earlier result: add (2), (3), and so on."""
    candidate, number = path, 2
    while candidate.exists():
        candidate, number = path.with_name(f"{path.stem} ({number}){path.suffix}"), number + 1
    return candidate


def run_task(kind: str, source, options: dict, settings: Settings,
             control: JobControl, models_dir=None) -> list[Path]:
    source = Path(source)
    folder = output_folder(source, settings)
    common = dict(ffmpeg_dir=settings.ffmpeg_dir)
    video = dict(common, encoder=settings.encoder, quality=settings.quality)
    if kind == "remove_pauses":
        return [remove_pauses(source, unused(folder / f"{source.stem} tight.mp4"),
                              noise_db=settings.silence_db, min_silence=settings.min_silence_s,
                              control=control, **video)]
    if kind == "auto_edit":
        return [auto_edit(source, unused(folder / f"{source.stem} edited.mp4"),
                          remove_silence=options.get("remove_silence", True),
                          zoom=options.get("zoom", True),
                          transition=options.get("transition", 0.15),
                          noise_db=settings.silence_db, min_silence=settings.min_silence_s,
                          control=control, **video)]
    if kind == "enhance_audio":
        return [enhance(source, unused(folder / f"{source.stem} audio.mp4"),
                        AudioOptions(**options.get("audio", {})), control=control, **common)]

    def listen(step):
        return speech.transcribe(source, language=options.get("language"),
                                 model=options.get("model", "small"), model_dir=models_dir,
                                 allow_download=options.get("allow_download", False),
                                 control=step)

    if kind == "subtitles":
        segments = listen(control.child(0.0, 0.7 if options.get("burn") else 1.0))
        if not segments:
            raise ZervxError("No speech was found in this video.")
        outputs = [speech.save_srt(segments, unused(folder / f"{source.stem}.srt"))]
        if options.get("burn"):
            outputs.append(speech.burn_subtitles(
                source, segments, unused(folder / f"{source.stem} subtitled.mp4"),
                style=STYLES[options.get("style", "Bold Pop")],
                control=control.child(0.7, 0.3), **video))
        return outputs
    if kind == "shorts":
        captions = options.get("captions", False)
        transcript = (options.get("transcript") or None) if captions else None
        step = control
        if captions and not transcript:
            transcript, step = listen(control.child(0.0, 0.3)), control.child(0.3, 0.7)
        results = make_shorts(
            source, folder, length=options.get("length", 30), count=options.get("count", 3),
            layout=options.get("layout", "track"),
            remove_silence=options.get("remove_silence", True), transcript=transcript,
            style=options.get("style_object") or STYLES[options.get("style", "Bold Pop")],
            silence_db=settings.silence_db, min_silence=settings.min_silence_s, hook=options.get("hook", ""),
            control=step, **video)
        return [r.path for r in results]
    raise ZervxError(f"Unknown task: {kind}")


class BatchProcessor:
    """Run queued jobs in order. State is saved, so work survives a restart."""

    def __init__(self, store: Store, settings: Settings, task=run_task, models_dir=None):
        self.store, self.settings, self.task = store, settings, task
        self.models_dir = models_dir

    def add(self, kind: str, sources, options: dict | None = None) -> list[int]:
        if kind not in KINDS:
            raise ZervxError(f"Unknown task: {kind}")
        return [self.store.add_job(kind, source, options) for source in sources]

    def retry(self) -> int:
        """Queue failed, cancelled and interrupted jobs again. A job restarts from its start."""
        jobs = [j for status in ("failed", "cancelled", "interrupted")
                for j in self.store.jobs(status)]
        for job in jobs:
            self.store.set_status(job["id"], "queued")
        return len(jobs)

    def cancel_queued(self, job_id: int) -> None:
        job = self.store.job(job_id)
        if job and job["status"] == "queued":
            self.store.set_status(job_id, "cancelled")

    def run(self, control: JobControl) -> dict:
        """Process until the queue is empty. One failure does not stop the rest."""
        summary = {"done": 0, "failed": 0, "outputs": []}
        finished = 0
        while queue := self.store.jobs("queued"):
            control.checkpoint()
            job, total = queue[0], finished + len(queue)
            self.store.set_status(job["id"], "running")
            try:
                outputs = self.task(job["kind"], job["source"], job["options"], self.settings,
                                    control.child(finished / total, 1 / total),
                                    self.models_dir)
                self.store.set_status(job["id"], "done")
                summary["done"] += 1
                summary["outputs"] += outputs
            except CancelledError:
                self.store.set_status(job["id"], "cancelled")
                raise
            except Exception as exc:
                self.store.set_status(job["id"], "failed", str(exc))
                summary["failed"] += 1
            finished += 1
        control.progress(1.0)
        return summary
