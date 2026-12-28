# ZervxStudio

**ZervxStudio** is a direct-command utility toolkit, not an AI chatbot. No model, API key, or cloud account is required.

## Version 6.4.0 — colorful interactive menu

Run with Python 3.10+:

```bash
python zervxstudio.py
```

### New menu experience
- Colorful boxed control-center menu with separate Wi-Fi, Network, Web, System, Utilities and Notes sections.
- Select a section to open its dedicated page.
- A ZervxStudio splash screen appears for 3 seconds when entering a section, then clears to reveal the section.
- Each section includes a placeholder area where additional tools can be added later.
- ANSI colors are used in interactive terminals and automatically omitted when output is redirected.
- You can still type commands directly from the main menu or inside a section.

### Wi-Fi and network commands

| Command | Action |
|---|---|
| /wifi | Current Wi-Fi connection, SSID and signal |
| /wifi-scan | List nearby Wi-Fi network names |
| /ping example.com | Send four connection probes |
| /ip | This device's local IP |
| /dns example.com | Resolve a hostname |
| /ports | Check selected ports on this device only |

Wi-Fi tools use native OS utilities: Windows `netsh`; Linux NetworkManager `nmcli`. Scanning is read-only; it does not connect to networks or reveal passwords.

### Other tools

| Command | Action |
|---|---|
| /headers https://example.com | Read HTTP headers |
| /audit https://example.com | Review public-site security headers |
| /sys | Device information |
| /pass 24 | Generate a strong password |
| /hash hello | SHA-256 digest |
| /calc (10+5)*2 | Safe calculator |
| /note remember this | Save a local note |
| /notes | Read saved notes |
| /time | Local date/time |
| /help | Show command reference |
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
