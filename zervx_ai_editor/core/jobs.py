"""Background jobs with progress, pause and cancel, so an interface never freezes."""
import logging
import threading
from concurrent.futures import Future, ThreadPoolExecutor

from zervx_ai_editor.core.errors import CancelledError

log = logging.getLogger(__name__)


class JobControl:
    """Shared between a running job and whoever controls it."""

    def __init__(self, on_progress=None):
        self._cancel = threading.Event()
        self._run = threading.Event()
        self._run.set()
        self._on_progress = on_progress

    def child(self, start: float, share: float) -> "JobControl":
        """A step of this job: same pause and cancel, progress mapped into a range."""
        step = JobControl(lambda f: self.progress(start + f * share))
        step._cancel, step._run = self._cancel, self._run
        return step

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def cancel(self) -> None:
        self._cancel.set()
        self._run.set()

    def pause(self) -> None:
        """Takes effect at the job's next checkpoint."""
        self._run.clear()

    def resume(self) -> None:
        self._run.set()

    def checkpoint(self) -> None:
        self._run.wait()
        if self.cancelled:
            raise CancelledError("The operation was cancelled.")

    def progress(self, fraction: float) -> None:
        if self._on_progress:
            self._on_progress(min(1.0, max(0.0, fraction)))


class JobRunner:
    """Runs one job at a time, in order. A job is called as func(control, ...)."""

    def __init__(self):
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="zervx-job")

    def submit(self, func, *args, on_progress=None, **kwargs) -> tuple[Future, JobControl]:
        control = JobControl(on_progress)

        def run():
            try:
                control.checkpoint()
                return func(control, *args, **kwargs)
            except CancelledError:
                raise
            except Exception:
                log.exception("Background job failed")
                raise

        return self._pool.submit(run), control

    def shutdown(self) -> None:
        self._pool.shutdown(wait=True, cancel_futures=True)
