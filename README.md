# ZervxStudio

**Version:** 0.1.0  
**Stage:** Android mobile foundation

ZervxStudio is a mobile-first AI assistant built with Python and Kivy.

## Current foundation

- Mobile chat interface
- Conversation context during the current session
- English and Arabic-friendly text handling
- Configurable OpenAI-compatible chat API endpoint and model
- Network requests run off the UI thread
- API key is held in memory and is not written to the settings file
- Android packaging configuration for Buildozer

## Run on a development machine

Install Python 3.10+ and Kivy, then run:

```bash
pip install kivy
python main.py
```

Open **Settings** in the app and enter:
- API base URL, ending in `/v1` for providers that use that convention
- Model name supported by your provider
- API key

The adapter calls `/chat/completions`. It works with providers that implement this compatible request format.

## Build an Android package

Buildozer is best run on Linux. On a Linux environment with Buildozer installed:

```bash
pip install buildozer
buildozer android debug
```

The first Android build downloads the Android toolchain and can take a while.

## Security note

This is an early prototype. A key entered in a mobile client can be extracted from a modified device or app process even when it is not saved to disk. Do not ship a public app that embeds a shared API key. Before public release, move provider credentials to a secure backend and have the app authenticate to that backend.

## Roadmap

1. Secure backend and provider selection
2. Persistent chat history and conversation management
3. Streaming responses, retry, and stop generation
4. Voice input and output
5. Tool calling with explicit user approval
6. Improved Arabic/RTL layout and accessibility
7. Android release build and device testing
