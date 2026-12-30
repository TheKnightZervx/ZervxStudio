# Known limitations

This is a development/test build, not a production release.

- **Preview:** the editor extracts still frames for preview. **Open in player**
  launches the original source in the Windows default player; it does not play the
  edited timeline inside the app.
- **Timeline:** video segments can be split, trimmed, moved and exported. Audio and
  subtitle lanes are visual overlays/analysis aids, not a full independent
  multitrack audio/video compositor.
- **Media dependency:** FFmpeg and FFprobe must be installed separately and
  available on PATH or configured in Settings.
- **AI features:** highlight detection uses local audio, motion, cut and transcript
  signals. The content assistant can use templates and optional local Ollama; it
  does not call a paid cloud AI service. Faster-Whisper subtitles require the
  optional subtitle dependencies and a local model.
- **YouTube:** the Data API can list channel videos and upload finished exports, but
  it does not provide source-video downloads. Select a local original yourself.
  Live OAuth and a real channel upload still need account-owner verification;
  automated tests use controlled test responses.
- **Payments:** subscription screens are previews only. There is no active checkout
  or payment provider.
- **Installer:** the per-user Windows installer is unsigned. SmartScreen may show
  an unknown-publisher warning. CI verifies install, launch and uninstall on a
  Windows runner, but a clean-machine test on the owner's own Windows PC has not
  yet been performed.
- **Release:** CI artifacts expire and are for testing. No public production
  release has been published.
