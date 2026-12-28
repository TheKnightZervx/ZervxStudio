# ZervxStudio

**ZervxStudio** is an offline-first bilingual assistant and developer/security toolkit.

## Version 6.2.0 — Local Qwen Edition

ZervxStudio supports **Qwen2.5-Coder-7B-Instruct-Abliterated GGUF, IQ3_M** through llama.cpp. No OpenAI API key or cloud AI account is needed. Model weights download to your computer on demand; the 3.7 GB file is not committed to GitHub.

Model source: https://huggingface.co/mradermacher/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF
Selected file: Qwen2.5-Coder-7B-Instruct-abliterated.IQ3_M.gguf (approximately 3.7 GB).

## Windows 11 setup

1. Install Python 3.10+.
2. Install llama.cpp and ensure `llama-server` is available in PATH. The model publisher documents `winget install llama.cpp`.
3. Run `python zervxstudio.py`.
4. Enter `/model-download` to download the approximately 3.7 GB model. Interrupted downloads can be resumed by repeating the command.
5. Enter `/model-start` to start local inference.
6. Chat normally in ZervxStudio.

The server binds only to `127.0.0.1:8080`. Prompts go to the local model, not a cloud API.

## Model commands

| Command | Description |
|---|---|
| /model | Show model and server status |
| /model-download | Download/resume IQ3_M model |
| /model-start | Start local Qwen via llama.cpp |
| /model-stop | Stop the server started by this app |

Default model path: `~/.zervxstudio/models`; override with `ZERVXSTUDIO_MODEL_DIR`. Keep at least 4 GB free for model storage plus additional memory for inference. Actual speed and RAM needs depend on hardware. Android support is hardware/build dependent and not guaranteed.

## Built-in tools

| Command | Description |
|---|---|
| /help | Show commands |
| /sys | Device information |
| /ip | Local IP |
| /dns example.com | DNS lookup |
| /headers https://example.com | HTTP headers |
| /audit https://example.com | Public-site security headers |
| /ports | Check selected ports on this device only |
| /pass 24 | Secure password |
| /hash hello | SHA-256 |
| /calc (10+5)*2 | Calculator |
| /note remember this | Save note |
| /notes | Read notes |
| /time | Local date/time |
| /exit | Quit |

## Safety and privacy

- Local inference server binds to loopback only.
- No API key is required for local inference.
- Model download is explicit, not automatic at startup.
- No unrestricted shell, credential attacks, stealth scanning, or remote code execution.
- Port diagnostics target this device's loopback only.
- Website header audit rejects private/reserved targets.
- Calculator uses restricted arithmetic, not Python eval.

## Tests

```bash
python -m py_compile zervxstudio.py local_qwen.py HackAi.py
python -m unittest discover -s tests -v
```
