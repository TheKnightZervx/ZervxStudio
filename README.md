# ZervxAiEditor

Free, local AI video editing and Shorts automation for **Windows 10 and 11**.

**Status:** early development. There is no runnable application and no installer yet.

## Roadmap

| Part | Area | Status |
|---|---|---|
| 1 | Cleanup and architecture | Done |
| 2 | Core foundation and configuration | Done |
| 3 | Video import and FFmpeg engine | Done |
| 4 | Scene detection and analysis | Planned |
| 5 | Highlight detection | Planned |
| 6 | Shorts generation | Planned |
| 7 | Subtitles | Planned |
| 8 | Audio enhancement | Planned |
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
