# ZervxAiEditor

Free, local AI video editing for Windows 10/11. Python 3.11+, package `zervx_ai_editor`.

## Rules
- Do not build an EXE, installer or package until the owner says "BUILD THE APP".
- No paid APIs. Never commit secrets, tokens or media.
- Never modify or overwrite a user's source video.
- The Android files (`mobile-gamelab/`, `*.zip`, `build-apk*.yml`) are a separate
  project in this repository. Leave them alone unless asked.

## Workflow
- Test: `python -m unittest discover -s tests -t . -v`
- Keep `VERSION` and `zervx_ai_editor/VERSION` equal; update `CHANGELOG.md`.
- Interface and speech tests only run on Windows: check GitHub Actions after pushing.

## Claude skill
`.claude/settings.json` declares the third-party `motionsites-web-builder` plugin.
It is for **web pages only** (`site/`). It has no video, audio or subtitle features.
See `docs/CLAUDE_SKILL.md`.
