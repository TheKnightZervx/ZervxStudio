# ZervxStudio

**ZervxStudio** is a cross-platform, bilingual (English / Arabic) personal assistant and developer utility toolkit. The project is designed for Windows 11, Linux, macOS, and Android Python environments such as Termux or Pydroid.

> This is an evolving project, not a claim that a local script is already more capable than hosted AI systems. Its goal is to become a reliable, extensible assistant with useful tools and optional AI-provider integration.

## Current version: 6.0.0

### Included
- Bilingual command-line assistant foundation.
- Device and local IP information.
- DNS resolution and HTTP response-header inspection.
- Cryptographically secure password generation.
- Safe arithmetic calculator (no Python eval).
- Local notes and date/time.
- Optional OpenAI-compatible AI endpoint configured through environment variables.
- Standard-library core; no mandatory third-party dependencies.
- Automated unit tests.

### Run

Requires Python 3.10 or newer.

```bash
python zervxstudio.py
```

Legacy launcher remains available:

```bash
python HackAi.py
```

### Optional cloud AI

Configure an OpenAI-compatible chat-completions endpoint and key in your own environment. Never commit API keys or paste them into source files.

PowerShell:
```powershell
$env:ZERVXSTUDIO_API_URL="https://your-provider.example/v1/chat/completions"
$env:ZERVXSTUDIO_API_KEY="your-private-key"
$env:ZERVXSTUDIO_MODEL="your-model"
python .\zervxstudio.py
```

Linux / Termux:
```bash
export ZERVXSTUDIO_API_URL="https://your-provider.example/v1/chat/completions"
export ZERVXSTUDIO_API_KEY="your-private-key"
export ZERVXSTUDIO_MODEL="your-model"
python zervxstudio.py
```

Without cloud credentials, the local utilities continue to work.

### Commands

| Command | Description |
|---|---|
| `/help` | Show commands |
| `/sys` | Device and OS details |
| `/ip` | Local IP |
| `/dns example.com` | Resolve a hostname |
| `/headers https://example.com` | Inspect HTTP headers |
| `/pass 24` | Generate a secure password |
| `/calc (10+5)*2` | Calculate arithmetic |
| `/note remember this` | Save a note |
| `/notes` | Read notes |
| `/time` | Local date and time |
| `/exit` | Quit |

### Security design
- No unrestricted shell command execution.
- No password brute-force or login-guessing feature.
- No self-modifying code or unauthenticated remote script replacement.
- No embedded secrets; cloud credentials are read from environment variables.
- Password generation uses Python's `secrets` module.
- Calculator accepts a restricted arithmetic syntax rather than evaluating arbitrary code.

Network lookups should be used only for systems and services you own or are authorized to inspect.

## Development

Run tests:

```bash
python -m unittest discover -s tests -v
```

## Roadmap
1. Expand tested platform adapters for Windows and Android.
2. Add a modular plugin interface with explicit permissions.
3. Add encrypted local settings and secure credential-store integration.
4. Add provider adapters, conversation persistence controls, and streaming chat.
5. Build a graphical interface after the shared core stabilizes.
6. Add signed release artifacts and verifiable update manifests.

Contributions should include tests and avoid storing secrets in the repository.
