# ZervxAiEditor

Free, local AI video editing and Shorts automation for **Windows 10 and 11**.

**Status:** early development. There is no runnable application and no installer yet.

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
| 9 | Content assistant | Planned |
| 10 | Thumbnails | Planned |
| 11 | YouTube integration | Planned |
| 12 | Batch processing and projects | Planned |
| 13 | Interface | Planned |
| 14 | Integration testing | Planned |
| 15 | Performance and fixes | Planned |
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
