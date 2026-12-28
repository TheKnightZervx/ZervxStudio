# ZervxStudio

**ZervxStudio** is a direct-command utility toolkit, not an AI chatbot. No model, API key, or cloud account is required.

## Version 6.3.0 — Wi-Fi and network tools

Run with Python 3.10+:

```bash
python zervxstudio.py
```

### Wi-Fi and network commands

| Command | Action |
|---|---|
| /wifi | Current Wi-Fi connection, SSID and signal |
| /wifi-scan | List nearby Wi-Fi network names |
| /ping example.com | Send four connection probes |
| /ip | This device's local IP |
| /dns example.com | Resolve a hostname |
| /headers https://example.com | Read HTTP headers |
| /audit https://example.com | Review public-site security headers |
| /ports | Check selected ports on this device only |

Wi-Fi tools use native OS utilities: Windows `netsh`; Linux NetworkManager `nmcli`. Scanning is read-only; it does not connect to networks or reveal passwords.

### Other tools

| Command | Action |
|---|---|
| /help | Show commands |
| /sys | Device information |
| /pass 24 | Generate a strong password |
| /hash hello | SHA-256 digest |
| /calc (10+5)*2 | Safe calculator |
| /note remember this | Save a local note |
| /notes | Read saved notes |
| /time | Local date/time |
| /exit | Quit |

## Privacy and safety
- No AI, model download, API key, or cloud account.
- Only explicit fixed commands execute; unknown text is not treated as an instruction.
- Wi-Fi scan is read-only and does not reveal passwords.
- Port diagnostics target loopback only.
- Website header audit rejects private/reserved targets.
- Calculator uses restricted arithmetic, not Python eval.
- Only test systems and networks you own or are authorized to use.

## Tests

```bash
python -m py_compile zervxstudio.py HackAi.py
python -m unittest discover -s tests -v
```
