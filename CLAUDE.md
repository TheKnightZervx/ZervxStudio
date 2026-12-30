# ZervxAiEditor

Free, local AI video editing for Windows 10/11. Python 3.11–3.12 (validated), package `zervx_ai_editor`.

## Rules
- The owner has authorized Windows CI test packaging (portable ZIP and unsigned per-user installer). Do not publish a production release, sign the installer, merge the PR or enable billing without separate approval.
- No paid APIs. Never commit secrets, tokens or media.
- Never modify or overwrite a user's source video.

## Workflow
- Test: `python -m unittest discover -s tests -t . -v`
- Keep `VERSION` and `zervx_ai_editor/VERSION` equal; update `CHANGELOG.md`.
- Interface and speech tests only run on Windows: check GitHub Actions after pushing.

## Claude skill
`.claude/settings.json` declares the third-party `motionsites-web-builder` plugin.
It is for **web pages only** (`site/`). It has no video, audio or subtitle features.
See `docs/CLAUDE_SKILL.md`.
