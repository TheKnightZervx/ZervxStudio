# Changelog

## Unreleased

## 0.16.0
- Removed leftover purple and blue accents from generated thumbnails and the project web page.
- Editor preview now plays sound (first audio track) in step with the picture, following clip order, trims and the playhead; added Pause / resume. Falls back to silent playback without an audio device. No new dependency.
- Unified Windows CI: Python 3.11/3.12 tests, speech tests, GUI screenshots, portable ZIP and unsigned per-user installer run in one workflow.
- Added Inno Setup installer with automated install, desktop-startup and uninstall checks; user data is preserved.
- Fixed scrollable-page navigation and added timeline zoom and horizontal scrolling.
- Added YouTube channel video selection and local-original import; hardened upload queue recovery, metadata and resumable-session URL validation.
- Added project schema-version checks and stricter validation for timeline times and numeric settings.

## 0.15.0
- Fixed review findings: subtitle edits now saved and used by Shorts; no video switch during a job; Shorts no longer repeat footage and respect silence settings; OpenCV pinned below 5 for face tracking; audio tools work on WebM/ProRes; sign-in can be cancelled; CLI never overwrites; batch can download the speech model.
- Checked a 2.6 GB file: analysis and export used under 300 MB of memory.

## 0.14.1
- Added the MotionSites web-builder plugin to the Claude Code project settings and used it to make a project page (site/index.html). Added CLAUDE.md.

## 0.14.0
- Integration tests: full workflow, all five input formats, no audio, multiple tracks, odd sizes, rotated and damaged files.

## 0.13.0
- Desktop interface: splash screen, 12 sections, preview, timeline, progress, pause and cancel. Adds CustomTkinter.

## 0.12.1
- Automatic edit: punch-in zooms on highlights and dip-to-black transitions between cuts.

## 0.12.0
- Batch queue (sequential, cancel, retry, history, pause between steps) and saved projects.

## 0.11.0
- YouTube: OAuth sign-in (PKCE), DPAPI-encrypted tokens, channel info, resumable upload, scheduling, status; approval required.

## 0.10.0
- Thumbnails: frame selection, 1280x720 effects, English/Arabic text, editable settings, JPG/PNG. Adds Pillow.

## 0.9.0
- Content assistant: titles, description, hashtags, tags, captions, thumbnail text and schedule; English and Arabic; optional local Ollama.

## 0.8.0
- Audio: noise reduction, voice enhancement, two-pass loudness, music with ducking, sound effects, fades. Voice/music separation is not included: it needs a large separate AI model.

## 0.7.0
- Subtitles: Faster-Whisper adapter (English/Arabic, word timing), SRT/ASS export, styles, word highlighting, burn-in.

## 0.6.0
- Shorts generation: 15/30/45/60s, 1080x1920, face/movement tracking or whole-picture layout, pause removal, captions and hook text.

## 0.5.0
- Highlight detection from loudness, movement, cuts and transcript phrases. Adds NumPy.

## 0.4.0
- Scene detection (FFmpeg scene score), silence detection, automatic pause removal and a developer command line.

## 0.3.0
- Video import and validation, frame-accurate cut and join, resolution export, NVENC with CPU fallback, progress and cancel.

## 0.2.0
- Settings, data folders, logging, error types, background jobs and SQLite job history.

## 0.1.0
- New project identity: ZervxAiEditor, with a new package layout.
- Removed the previous terminal assistant (still available in Git history, commit f63ce6d).
