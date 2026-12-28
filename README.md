# ZervxStudio

**Version:** 0.2.0  
**Type:** Python terminal tool — not an app

ZervxStudio is a terminal-first AI assistant. The Python program is the tool; a mobile or desktop app can be built later without replacing its AI engine.

## Features

- Interactive terminal chat and conversation context
- Arabic and English responses (provider/model dependent)
- Configurable OpenAI-compatible API endpoint and model
- AI tool calling with an allowlisted local toolset
- Calculator, local time, directory listing and text-file reading
- File writing only after visible confirmation
- Save and load conversation history
- No shell execution or arbitrary command runner
- Standard-library-only implementation (Python 3.10+)

## Setup

1. Clone this repository.
2. Configure the API endpoint and model:

   python main.py --configure

3. Set your API key as an environment variable.

**Windows PowerShell**

    $env:ZERVX_API_KEY = "your-key"
    python main.py

**Linux/macOS**

    export ZERVX_API_KEY="your-key"
    python main.py

The key is never written into the project or settings file. Settings are stored at ~/.zervxstudio.json and contain only the API URL and model.

## Commands

- /help — show commands
- /config — change endpoint/model
- /tools — list available tools
- /clear — clear current chat
- /save and /load — save or restore chat history
- /exit — quit

## Local tool safety

Tools operate inside the directory where ZervxStudio is started:

- calculate — basic arithmetic
- get_current_time — local date/time
- list_directory — list entries
- read_text_file — read a text file
- write_text_file — write only after asking for terminal confirmation

Paths are restricted to the working directory. Shell and arbitrary process execution are not provided.

## Provider compatibility

The adapter uses the /chat/completions API format and tool calling. Your provider must support both for full tool use. Providers without tool calling may need a compatibility adapter.

## Security

Never commit API keys. If a key was exposed in a chat, screenshot or repository, revoke it and create a replacement. A future public app should use a secure backend instead of embedding a shared key.

## Roadmap

1. Provider compatibility and graceful fallback
2. More tools with explicit permission boundaries
3. Persistent searchable conversations
4. Streaming output and cancellation
5. Plugin architecture for custom tools
6. Tests and packaging
7. Optional mobile interface later
