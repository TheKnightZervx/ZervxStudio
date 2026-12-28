#!/usr/bin/env python3
"""ZervxStudio: a cross-platform, bilingual personal assistant.

Core features use only the Python standard library. Optional cloud AI is enabled
only when the user supplies an OpenAI-compatible endpoint and API key through
environment variables. No shell execution, password guessing, or self-modifying
code is provided.
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import os
import platform
import secrets
import socket
import string
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

APP_NAME = "ZervxStudio"
VERSION = "6.0.0"
DATA_DIR = Path(os.environ.get("ZERVXSTUDIO_HOME", Path.home() / ".zervxstudio")).expanduser()
NOTES_FILE = DATA_DIR / "notes.txt"
HISTORY_FILE = DATA_DIR / "history.json"
MAX_HISTORY = 12


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def generate_password(length: int = 20) -> str:
    """Generate a password using the operating system's cryptographic RNG."""
    if not 12 <= length <= 128:
        raise ValueError("Password length must be between 12 and 128.")
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    # Guarantee character variety, then cryptographically shuffle.
    required = [secrets.choice(string.ascii_lowercase), secrets.choice(string.ascii_uppercase),
                secrets.choice(string.digits), secrets.choice("!@#$%^&*()-_=+")]
    required.extend(secrets.choice(alphabet) for _ in range(length - len(required)))
    secrets.SystemRandom().shuffle(required)
    return "".join(required)


_ALLOWED_BINOPS = {ast.Add: lambda a,b:a+b, ast.Sub: lambda a,b:a-b,
                   ast.Mult: lambda a,b:a*b, ast.Div: lambda a,b:a/b,
                   ast.FloorDiv: lambda a,b:a//b, ast.Mod: lambda a,b:a%b,
                   ast.Pow: lambda a,b:a**b}
_ALLOWED_UNARY = {ast.UAdd: lambda a:a, ast.USub: lambda a:-a}


def calculate(expression: str) -> int | float:
    """Evaluate a small arithmetic grammar without eval() or builtins."""
    if len(expression) > 120:
        raise ValueError("Expression is too long.")
    tree = ast.parse(expression, mode="eval")

    def visit(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("Exponent is too large.")
            result = _ALLOWED_BINOPS[type(node.op)](left, right)
            if abs(result) > 10**100:
                raise ValueError("Result is too large.")
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARY:
            return _ALLOWED_UNARY[type(node.op)](visit(node.operand))
        raise ValueError("Only basic arithmetic is allowed.")

    return visit(tree)


def system_info() -> dict[str, str]:
    return {
        "OS": f"{platform.system()} {platform.release()}",
        "Architecture": platform.machine(),
        "Python": platform.python_version(),
        "Device": platform.node() or "Unknown",
    }


def local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(1)
        sock.connect(("1.1.1.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def dns_lookup(hostname: str) -> list[str]:
    """Resolve a hostname using the operating system resolver."""
    if not hostname or len(hostname) > 253 or any(c.isspace() for c in hostname):
        raise ValueError("Enter a valid hostname.")
    return sorted({item[4][0] for item in socket.getaddrinfo(hostname, None)})


def http_headers(url: str) -> tuple[int, dict[str, str]]:
    """Fetch response headers from an explicitly supplied HTTP(S) URL."""
    parsed = urllib.parse.urlparse(url if "://" in url else "https://" + url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only valid HTTP or HTTPS URLs are supported.")
    request = urllib.request.Request(parsed.geturl(), method="HEAD",
                                     headers={"User-Agent": "ZervxStudio/6"})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            return response.status, dict(response.headers.items())
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers.items())


def save_note(note: str) -> None:
    if not note.strip():
        raise ValueError("Note cannot be empty.")
    ensure_data_dir()
    with NOTES_FILE.open("a", encoding="utf-8") as stream:
        stream.write(note.strip().replace("\n", " ") + "\n")


def read_notes() -> str:
    if not NOTES_FILE.exists():
        return "No notes saved yet."
    return NOTES_FILE.read_text(encoding="utf-8").strip() or "No notes saved yet."


def cloud_chat(messages: list[dict[str, str]]) -> str:
    """Optional OpenAI-compatible chat endpoint; credentials stay in environment."""
    endpoint = os.environ.get("ZERVXSTUDIO_API_URL", "").strip()
    api_key = os.environ.get("ZERVXSTUDIO_API_KEY", "").strip()
    model = os.environ.get("ZERVXSTUDIO_MODEL", "gpt-4o-mini")
    if not endpoint or not api_key:
        raise RuntimeError("Cloud AI is not configured. Set ZERVXSTUDIO_API_URL and ZERVXSTUDIO_API_KEY.")
    if urllib.parse.urlparse(endpoint).scheme != "https":
        raise ValueError("The AI endpoint must use HTTPS.")
    payload = json.dumps({"model": model, "messages": messages}).encode("utf-8")
    request = urllib.request.Request(endpoint, data=payload, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {api_key}",
        "User-Agent": "ZervxStudio/6",
    })
    with urllib.request.urlopen(request, timeout=30) as response:
        data: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"]).strip()


def help_text(arabic: bool = False) -> str:
    if arabic:
        return """أوامر ZervxStudio:
 /help المساعدة | /sys معلومات الجهاز | /ip عنوان الشبكة
 /dns <host> فحص DNS | /headers <url> ترويسات الموقع
 /pass [length] كلمة مرور قوية | /calc <expression> حاسبة
 /note <text> حفظ ملاحظة | /notes عرض الملاحظات
 /time الوقت والتاريخ | /exit خروج
تعمل أدوات الشبكة للاستعلامات العادية فقط؛ استخدمها على أنظمة تملكها أو لديك إذن بفحصها."""
    return """ZervxStudio commands:
 /help                 Show this help
 /sys                  Device and OS information
 /ip                   Show the local network IP
 /dns <hostname>       Resolve DNS
 /headers <url>        Read HTTP response headers
 /pass [length]        Generate a secure password (12-128 chars)
 /calc <expression>    Safe arithmetic calculator
 /note <text>          Save a note
 /notes                Read saved notes
 /time                 Show local date and time
 /exit                 Quit
Network lookups are informational. Only test systems you own or are authorized to assess."""


class Studio:
    def __init__(self) -> None:
        self.history: list[dict[str, str]] = []

    def command(self, line: str) -> str | None:
        parts = line.strip().split(maxsplit=1)
        command = parts[0].lower() if parts else ""
        arg = parts[1] if len(parts) > 1 else ""
        try:
            if command in ("/help", "/?"):
                return help_text()
            if command == "/sys":
                return "\n".join(f"{k}: {v}" for k, v in system_info().items())
            if command == "/ip":
                return f"Local IP: {local_ip()}"
            if command == "/dns":
                return "\n".join(dns_lookup(arg))
            if command == "/headers":
                status, headers = http_headers(arg)
                return f"HTTP {status}\n" + "\n".join(f"{k}: {v}" for k, v in headers.items())
            if command == "/pass":
                length = int(arg) if arg else 20
                return generate_password(length)
            if command == "/calc":
                return str(calculate(arg))
            if command == "/note":
                save_note(arg)
                return "Note saved."
            if command == "/notes":
                return read_notes()
            if command == "/time":
                return dt.datetime.now().astimezone().isoformat(timespec="seconds")
            if command in ("/exit", "/quit"):
                return "__EXIT__"
            return None
        except (ValueError, OSError, RuntimeError, KeyError, IndexError, ArithmeticError, SyntaxError) as exc:
            return f"Error: {exc}"

    def reply(self, prompt: str) -> str:
        self.history.append({"role": "user", "content": prompt})
        self.history = self.history[-MAX_HISTORY:]
        try:
            answer = cloud_chat([{"role": "system", "content":
                "You are ZervxStudio, a helpful bilingual English and Arabic assistant. "
                "Be accurate, explain uncertainty, and only assist with authorized security work."},
                *self.history])
            self.history.append({"role": "assistant", "content": answer})
            self.history = self.history[-MAX_HISTORY:]
            return answer
        except Exception as exc:
            return ("Cloud AI unavailable (" + str(exc) + ").\n"
                    "Core offline tools still work. Type /help for commands. "
                    "يمكنك استخدام الأوامر الأساسية بدون اتصال بالذكاء الاصطناعي.")


def main() -> None:
    studio = Studio()
    print(f"{APP_NAME} v{VERSION} — English / العربية")
    print("Type /help for tools. Cloud AI is optional and configured by environment variables.")
    while True:
        try:
            line = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if not line:
            continue
        if line.startswith("/"):
            result = studio.command(line)
            if result == "__EXIT__":
                print("Goodbye.")
                break
            if result is not None:
                print(f"\n{APP_NAME}> {result}")
                continue
        print(f"\n{APP_NAME}> {studio.reply(line)}")


if __name__ == "__main__":
    main()
