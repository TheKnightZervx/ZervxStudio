#!/usr/bin/env python3
"""ZervxStudio v6.1.0: assistant and defensive security toolkit.

Security features are passive website-header review, local file hashing, and
loopback-only port checks. No exploitation, credential attacks, stealth,
persistence, or arbitrary shell execution is provided.
"""
from __future__ import annotations
import ast, datetime as dt, hashlib, json, os, platform, secrets, socket, ssl, string
import urllib.error, urllib.parse, urllib.request
from pathlib import Path
from typing import Any

APP_NAME = "ZervxStudio"
VERSION = "6.1.0"
DATA_DIR = Path(os.environ.get("ZERVXSTUDIO_HOME", Path.home() / ".zervxstudio")).expanduser()
NOTES_FILE = DATA_DIR / "notes.txt"
MAX_FILE_HASH_SIZE = 100 * 1024 * 1024
LOCAL_PORTS = (21, 22, 23, 25, 53, 80, 110, 139, 143, 443, 445, 3306, 3389, 5432, 5900, 8080, 8443)
SECURITY_HEADERS = {
    "strict-transport-security": "Helps enforce HTTPS",
    "content-security-policy": "Helps reduce script-injection impact",
    "x-content-type-options": "Helps prevent MIME sniffing",
    "x-frame-options": "Helps mitigate clickjacking",
    "referrer-policy": "Controls referrer information",
    "permissions-policy": "Restricts browser features",
}

def generate_password(length: int = 20) -> str:
    if not 12 <= length <= 128:
        raise ValueError("Password length must be between 12 and 128.")
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    chars = [secrets.choice(string.ascii_lowercase), secrets.choice(string.ascii_uppercase),
             secrets.choice(string.digits), secrets.choice("!@#$%^&*()-_=+")]
    chars.extend(secrets.choice(alphabet) for _ in range(length - 4))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)

_BINOPS = {ast.Add: lambda a,b:a+b, ast.Sub: lambda a,b:a-b, ast.Mult: lambda a,b:a*b,
           ast.Div: lambda a,b:a/b, ast.FloorDiv: lambda a,b:a//b, ast.Mod: lambda a,b:a%b,
           ast.Pow: lambda a,b:a**b}
_UNARY = {ast.UAdd: lambda a:a, ast.USub: lambda a:-a}

def calculate(expression: str) -> int | float:
    if len(expression) > 120:
        raise ValueError("Expression is too long.")
    tree = ast.parse(expression, mode="eval")
    def visit(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("Exponent is too large.")
            result = _BINOPS[type(node.op)](left, right)
            if abs(result) > 10**100:
                raise ValueError("Result is too large.")
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return _UNARY[type(node.op)](visit(node.operand))
        raise ValueError("Only basic arithmetic is allowed.")
    return visit(tree)

def system_info() -> dict[str, str]:
    return {"OS": f"{platform.system()} {platform.release()}", "Architecture": platform.machine(),
            "Python": platform.python_version(), "Device": platform.node() or "Unknown"}

def local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(1); sock.connect(("1.1.1.1", 80)); return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()

def dns_lookup(hostname: str) -> list[str]:
    if not hostname or len(hostname) > 253 or any(c.isspace() for c in hostname):
        raise ValueError("Enter a valid hostname.")
    return sorted({item[4][0] for item in socket.getaddrinfo(hostname, None)})

def http_headers(url: str) -> tuple[int, dict[str, str]]:
    parsed = urllib.parse.urlparse(url if "://" in url else "https://" + url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only valid HTTP or HTTPS URLs are supported.")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not accepted.")
    req = urllib.request.Request(parsed.geturl(), method="HEAD",
                                 headers={"User-Agent": "ZervxStudio/6.1"})
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            return response.status, dict(response.headers.items())
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers.items())

def website_security_check(url: str) -> dict[str, Any]:
    parsed = urllib.parse.urlparse(url if "://" in url else "https://" + url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Website security check requires a valid HTTPS URL.")
    status, headers = http_headers(parsed.geturl())
    normalized = {k.lower(): v for k, v in headers.items()}
    return {"status": status,
            "present": {k: normalized[k] for k in SECURITY_HEADERS if k in normalized},
            "missing": {k: note for k, note in SECURITY_HEADERS.items() if k not in normalized}}

def check_local_ports(timeout: float = 0.18) -> dict[int, bool]:
    """Check a short, fixed list of TCP ports on loopback only."""
    results = {}
    for port in LOCAL_PORTS:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            results[port] = sock.connect_ex(("127.0.0.1", port)) == 0
    return results

def sha256_file(filename: str) -> str:
    path = Path(filename).expanduser()
    if not path.is_file():
        raise ValueError("File not found.")
    if path.stat().st_size > MAX_FILE_HASH_SIZE:
        raise ValueError("File is larger than the 100 MiB safety limit.")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def save_note(note: str) -> None:
    if not note.strip():
        raise ValueError("Note cannot be empty.")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with NOTES_FILE.open("a", encoding="utf-8") as stream:
        stream.write(note.strip().replace("\n", " ") + "\n")

def read_notes() -> str:
    if not NOTES_FILE.exists():
        return "No notes saved yet."
    return NOTES_FILE.read_text(encoding="utf-8").strip() or "No notes saved yet."

def doctor() -> str:
    lines = [f"{APP_NAME} {VERSION} self-check", f"Python: {platform.python_version()}",
             f"TLS: {ssl.OPENSSL_VERSION}"]
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        probe = DATA_DIR / ".write-test"
        probe.write_text("ok", encoding="utf-8"); probe.unlink()
        lines.append("Data folder: writable")
    except OSError as exc:
        lines.append(f"Data folder: NOT writable ({exc})")
    lines.append("Core status: ready")
    return "\n".join(lines)

def cloud_chat(messages: list[dict[str, str]]) -> str:
    endpoint = os.environ.get("ZERVXSTUDIO_API_URL", "").strip()
    api_key = os.environ.get("ZERVXSTUDIO_API_KEY", "").strip()
    model = os.environ.get("ZERVXSTUDIO_MODEL", "gpt-4o-mini")
    if not endpoint or not api_key:
        raise RuntimeError("Cloud AI is not configured. Set ZERVXSTUDIO_API_URL and ZERVXSTUDIO_API_KEY.")
    if urllib.parse.urlparse(endpoint).scheme != "https":
        raise ValueError("The AI endpoint must use HTTPS.")
    payload = json.dumps({"model": model, "messages": messages}).encode("utf-8")
    req = urllib.request.Request(endpoint, data=payload, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {api_key}",
        "User-Agent": "ZervxStudio/6.1"})
    with urllib.request.urlopen(req, timeout=30) as response:
        data: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"]).strip()

HELP = """ZervxStudio v6.1.0 commands:
  /help                    Show commands
  /doctor                  Check this installation
  /sys                     Device and OS information
  /ip                      Show local network IP
  /dns <hostname>          Resolve a hostname
  /headers <https-url>     Read HTTP response headers
  /webcheck <https-url>    Passively review common security headers
  /ports                   Check common TCP ports on THIS device only
  /sha256 <file>           Calculate a local file's SHA-256 hash
  /pass [length]           Generate a secure password (12-128 chars)
  /calc <expression>       Safe arithmetic calculator
  /note <text>             Save a note
  /notes                   Read saved notes
  /time                    Show local date and time
  /exit                    Quit
Security checks are passive/local. Only assess systems you own or are authorized to test."""

class Studio:
    def __init__(self) -> None:
        self.history: list[dict[str, str]] = []
    def command(self, line: str) -> str | None:
        parts = line.strip().split(maxsplit=1)
        cmd = parts[0].lower() if parts else ""
        arg = parts[1] if len(parts) > 1 else ""
        try:
            if cmd in ("/help", "/?"): return HELP
            if cmd == "/doctor": return doctor()
            if cmd == "/sys": return "\n".join(f"{k}: {v}" for k,v in system_info().items())
            if cmd == "/ip": return f"Local IP: {local_ip()}"
            if cmd == "/dns": return "\n".join(dns_lookup(arg))
            if cmd == "/headers":
                status, headers = http_headers(arg)
                return f"HTTP {status}\n" + "\n".join(f"{k}: {v}" for k,v in headers.items())
            if cmd == "/webcheck":
                report = website_security_check(arg)
                lines = [f"HTTP status: {report['status']}", "Present security headers:"]
                lines.extend(f"  [OK] {k}: {v}" for k,v in report["present"].items())
                lines.append("Missing security headers (review, not automatic vulnerabilities):")
                lines.extend(f"  [--] {k}: {v}" for k,v in report["missing"].items())
                return "\n".join(lines)
            if cmd == "/ports":
                opened = [str(p) for p, yes in check_local_ports().items() if yes]
                return "Loopback (127.0.0.1) only. Open ports: " + (", ".join(opened) if opened else "none detected")
            if cmd == "/sha256": return f"SHA-256  {sha256_file(arg)}"
            if cmd == "/pass": return generate_password(int(arg) if arg else 20)
            if cmd == "/calc": return str(calculate(arg))
            if cmd == "/note": save_note(arg); return "Note saved."
            if cmd == "/notes": return read_notes()
            if cmd == "/time": return dt.datetime.now().astimezone().isoformat(timespec="seconds")
            if cmd in ("/exit", "/quit"): return "__EXIT__"
            return None
        except (ValueError, OSError, RuntimeError, KeyError, IndexError, ArithmeticError,
                SyntaxError, urllib.error.URLError) as exc:
            return f"Error: {exc}"
    def reply(self, prompt: str) -> str:
        self.history.append({"role": "user", "content": prompt})
        self.history = self.history[-12:]
        try:
            answer = cloud_chat([{"role": "system", "content":
                "You are ZervxStudio, a helpful bilingual English and Arabic assistant. "
                "Be accurate, explain uncertainty, and only assist with authorized security work."},
                *self.history])
            self.history.append({"role": "assistant", "content": answer})
            self.history = self.history[-12:]
            return answer
        except Exception as exc:
            return (f"Cloud AI unavailable ({exc}). Offline tools still work; type /help. "
                    "يمكنك استخدام الأدوات الأساسية دون اتصال بالذكاء الاصطناعي.")

def main() -> None:
    studio = Studio()
    print(f"{APP_NAME} v{VERSION} — English / العربية")
    print("Type /help for tools. Optional cloud AI uses your own HTTPS endpoint and API key.")
    while True:
        try:
            line = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye."); break
        if not line: continue
        if line.startswith("/"):
            result = studio.command(line)
            if result == "__EXIT__":
                print("Goodbye."); break
            if result is not None:
                print(f"\n{APP_NAME}> {result}"); continue
        print(f"\n{APP_NAME}> {studio.reply(line)}")

if __name__ == "__main__":
    main()
