# Architecture

ZervxAiEditor is a Windows desktop application. UI code is separated from the
processing engines so most media logic can be tested without creating a window.

## Application and interface

- `interface/app.py` owns the CustomTkinter root, navigation, global job state,
  application paths and shutdown.
- The 12 pages live in `interface/pages_*.py` and use reusable widgets from
  `interface/widgets.py`.
- Pages are CustomTkinter scrollable frames. Their outer `_parent_frame` is the
  actual stacked container; navigation raises that container so the selected page
  is visible.
- The timeline model is independent of Tkinter and validates source ranges,
  reordered clips, trims, splits, undo and redo. The UI provides zoom and horizontal
  navigation.

## Background work

- `core/jobs.py` provides cancellable job controls and the worker runner.
- `core/pipeline.py` coordinates media processing and batch jobs.
- Workers report progress through callbacks; Tk widgets are updated on the UI
  thread. Preview shutdown cancels stale frame requests and waits for workers.

## Processing engines

- `video_engine/`: FFmpeg/FFprobe import, analysis, cuts, effects, export and
  process cancellation.
- `shorts_engine/`: highlight-to-Shorts generation and OpenCV framing.
- `subtitle_engine/`: optional Faster-Whisper transcription, word timing, SRT/ASS
  formatting and burn-in.
- `video_engine/playback.py`, `audio_output.py`: preview sound. FFmpeg streams the
  timeline's audio to Windows waveOut; the sound card's position is the clock that
  video frames follow, with the system timer as fallback.
- `audio_engine/`: enhancement, loudness normalization, fades, music and effects.
- `thumbnail_engine/` and `content_assistant/`: local thumbnail rendering and
  template-based content assistance, with optional local Ollama integration.

## Persistence and privacy

- `database/store.py` stores jobs, projects and YouTube upload queue records in
  SQLite under the user data directory.
- Project files are JSON data with supported schema versions; loading validates
  media paths, media metadata, timeline ranges and subtitles before changing the
  current workspace.
- Interrupted jobs and uploads are marked for recovery at startup. Failed or
  interrupted YouTube uploads are not silently retried.
- YouTube OAuth uses PKCE. Windows tokens are encrypted with DPAPI. Resumable
  upload URLs are restricted to Google's HTTPS upload endpoint. No raw card data
  or payment credentials are stored; billing is not active.

## Windows packaging and CI

- PyInstaller creates a one-directory portable application.
- Inno Setup creates a per-user installer. The installer is unsigned; no code
  signing certificate is configured.
- One GitHub Actions workflow runs Python 3.11/3.12 tests, real speech tests,
  screenshot capture, portable packaging and installer install/launch/uninstall
  smoke tests in parallel.
- FFmpeg and FFprobe remain external dependencies and must be installed separately.

See [known limitations](KNOWN_LIMITATIONS.md) before treating the project as a
production-ready editor.
