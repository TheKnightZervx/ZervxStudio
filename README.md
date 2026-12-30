# ZervxAiEditor

Free, local AI video editing and Shorts automation for **Windows 10 and 11**.

**Status:** in development. Runs from source; no installer or EXE has been built.

## Roadmap

| Part | Area | Status |
|---|---|---|
| 1 | Cleanup and architecture | Done |
| 2 | Core foundation and configuration | Done |
| 3 | Video import and FFmpeg engine | Done |
| 4 | Scene detection and analysis | Done |
| 5 | Highlight detection | Done |
| 6 | Shorts generation | Done |
| 7 | Subtitles | Done |
| 8 | Audio enhancement | Done (no voice/music separation) |
| 9 | Content assistant | Done |
| 10 | Thumbnails | Done |
| 11 | YouTube integration | Done |
| 12 | Batch processing and projects | Done |
| 13 | Interface | Done |
| 14 | Integration testing | Done |
| 15 | Performance and fixes | Done |
| 16 | Final review and documentation | Planned |

## Development (PowerShell)

Requires Python 3.11 or newer and FFmpeg (`winget install Gyan.FFmpeg`).

    python -m unittest discover -s tests -t . -v

## Try the video engine (developer command line)

    python -m zervx_ai_editor info video.mp4
    python -m zervx_ai_editor scenes video.mp4
    python -m zervx_ai_editor silence video.mp4
    python -m zervx_ai_editor remove-pauses video.mp4 output.mp4

Pause removal measures the first audio track only. If your microphone is on a
separate track, results may cut speech, so check the output.

## Run from source (PowerShell)

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    pip install -r requirements-subtitles.txt   # optional: automatic subtitles
    python -m zervx_ai_editor

YouTube setup: see [docs/YOUTUBE_SETUP.md](docs/YOUTUBE_SETUP.md).

Subscription plans are currently a non-purchasable preview. See [billing and launch requirements](docs/BILLING_AND_COMPLIANCE.md) before enabling payments.

## Project page

`site/index.html` is a self-contained page about the editor. Open it in a browser.
It is not published anywhere yet.
