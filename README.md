# ZervxStudio

**Version 6.1.0** — a cross-platform English/Arabic assistant and defensive security utility toolkit for Windows, Linux, macOS, and Android Python environments.

This is a Python CLI foundation, not an exploit framework. Security functions are passive website-header review, local file hashing, and loopback-only port checks. Use security checks only on systems you own or have explicit permission to assess.

## Run

Requires Python 3.10+ and no third-party packages.

```bash
python ZervxStudio.py
```

Compatibility launchers also work:

```bash
python zervxstudio.py
python HackAi.py
```

## Commands

| Command | Purpose |
|---|---|
| `/help` | Show help |
| `/doctor` | Check Python, TLS, and local data-folder write access |
| `/sys` | Device and OS details |
| `/ip` | Local network IP |
| `/dns example.com` | DNS lookup |
| `/headers https://example.com` | Read HTTP response headers |
| `/webcheck https://example.com` | Passively review common HTTPS security headers |
| `/ports` | Check common TCP ports on 127.0.0.1 only |
| `/sha256 path/to/file` | Hash a local file (100 MiB maximum) |
| `/pass 24` | Generate a cryptographically random password |
| `/calc (10+5)*2` | Safe arithmetic |
| `/note text` | Save a local note |
| `/notes` | Read notes |
| `/time` | Local time |
| `/exit` | Quit |

## Optional AI chat

Set your own OpenAI-compatible HTTPS chat-completions endpoint and API key as environment variables. Never commit secrets to GitHub.

PowerShell:

```powershell
$env:ZERVXSTUDIO_API_URL="https://your-provider.example/v1/chat/completions"
$env:ZERVXSTUDIO_API_KEY="your-private-key"
$env:ZERVXSTUDIO_MODEL="your-model"
python .\\ZervxStudio.py
```

Without these variables, local commands still work and ordinary chat displays a clear configuration message.

## Test

```bash
python -m py_compile ZervxStudio.py zervxstudio.py HackAi.py
python -m unittest discover -s tests -v
```

## Safety boundaries

No password guessing, account takeover, exploit payloads, stealth, persistence, arbitrary shell execution, or remote script replacement. `/ports` targets loopback only; `/webcheck` makes a passive HTTPS HEAD request; `/sha256` reads a local file only.
