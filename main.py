"""ZervxStudio terminal AI assistant."""
import argparse
import json
import os
from pathlib import Path
from ai_engine import AIClient, AIError
from toolkit import ToolKit

CONFIG_PATH = Path.home() / ".zervxstudio.json"
HISTORY_PATH = Path.home() / ".zervxstudio_history.json"


def load_config():
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return {"base_url": data.get("base_url", "https://api.openai.com/v1"),
                "model": data.get("model", "gpt-4o-mini")}
    except (OSError, ValueError, TypeError):
        return {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"}


def save_config(config):
    CONFIG_PATH.write_text(json.dumps({"base_url": config["base_url"],
                                       "model": config["model"]}, indent=2), encoding="utf-8")


def configure(config):
    print("\nConfigure provider. API key is read from ZERVX_API_KEY.")
    endpoint = input(f"API base URL [{config['base_url']}]: ").strip()
    model = input(f"Model [{config['model']}]: ").strip()
    if endpoint:
        config["base_url"] = endpoint.rstrip("/")
    if model:
        config["model"] = model
    save_config(config)
    print("Settings saved to", CONFIG_PATH)
    if not os.environ.get("ZERVX_API_KEY"):
        print("Set ZERVX_API_KEY in your terminal before chatting.")
    return config


def main():
    parser = argparse.ArgumentParser(description="ZervxStudio Python AI assistant")
    parser.add_argument("--configure", action="store_true")
    args = parser.parse_args()
    config = load_config()
    if args.configure:
        configure(config)
        return

    print("\n=== ZervxStudio ===")
    print("Python AI assistant | /help for commands\n")
    toolkit = ToolKit(Path.cwd())
    history = []
    while True:
        try:
            prompt = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if not prompt:
            continue
        cmd = prompt.lower()
        if cmd in ("/exit", "/quit"):
            break
        if cmd == "/help":
            print("/help /config /tools /clear /save /load /exit")
            continue
        if cmd == "/config":
            config = configure(config)
            continue
        if cmd == "/tools":
            for spec in toolkit.describe_tools():
                fn = spec["function"]
                print("-", fn["name"] + ": " + fn["description"])
            continue
        if cmd == "/clear":
            history.clear()
            print("Conversation cleared.")
            continue
        if cmd == "/save":
            HISTORY_PATH.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
            print("Saved:", HISTORY_PATH)
            continue
        if cmd == "/load":
            try:
                saved = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
                if isinstance(saved, list):
                    history = saved
                    print("Loaded", len(history), "messages.")
                else:
                    print("Invalid history file.")
            except (OSError, ValueError):
                print("No saved conversation.")
            continue
        key = os.environ.get("ZERVX_API_KEY", "").strip()
        if not key:
            print("Missing ZERVX_API_KEY. Set it in your terminal first.")
            continue
        history.append({"role": "user", "content": prompt})
        try:
            answer = AIClient(config["base_url"], config["model"], key).reply(history, toolkit)
            history.append({"role": "assistant", "content": answer})
            print("\nZervxStudio > " + answer + "\n")
        except AIError as exc:
            history.pop()
            print("Error:", exc)
        except KeyboardInterrupt:
            history.pop()
            print("\nRequest cancelled.")


if __name__ == "__main__":
    main()
