#!/usr/bin/env python3
"""ZervxStudio 6.2: offline-first bilingual assistant with local Qwen support."""
from __future__ import annotations
import ast, datetime as dt, hashlib, ipaddress, os, platform, secrets, socket, string
from local_qwen import download_model, model_status, start_local_model, stop_local_model, local_model_chat, local_ai_available
import urllib.error, urllib.parse, urllib.request
from pathlib import Path
from typing import Any

APP_NAME = "ZervxStudio"
VERSION = "6.2.0"
DATA_DIR = Path(os.environ.get("ZERVXSTUDIO_HOME", Path.home() / ".zervxstudio")).expanduser()
NOTES_FILE = DATA_DIR / "notes.txt"
LOCAL_PORTS = (21,22,23,25,53,80,110,139,143,443,445,3306,3389,5432,5900,6379,8080,8443,27017)
SECURITY_HEADERS = ("strict-transport-security","content-security-policy","x-content-type-options","x-frame-options","referrer-policy","permissions-policy")

def ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

def generate_password(length=20):
    if not 12 <= length <= 128:
        raise ValueError("Password length must be between 12 and 128.")
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    chars = [secrets.choice(string.ascii_lowercase), secrets.choice(string.ascii_uppercase),
             secrets.choice(string.digits), secrets.choice("!@#$%^&*()-_=+")]
    chars.extend(secrets.choice(alphabet) for _ in range(length-4))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)

_BINOPS = {ast.Add:lambda a,b:a+b, ast.Sub:lambda a,b:a-b, ast.Mult:lambda a,b:a*b,
           ast.Div:lambda a,b:a/b, ast.FloorDiv:lambda a,b:a//b, ast.Mod:lambda a,b:a%b,
           ast.Pow:lambda a,b:a**b}
_UNARY = {ast.UAdd:lambda a:a, ast.USub:lambda a:-a}

def calculate(expression):
    if len(expression)>120: raise ValueError("Expression is too long.")
    tree=ast.parse(expression,mode="eval")
    def visit(node):
        if isinstance(node,ast.Expression): return visit(node.body)
        if isinstance(node,ast.Constant) and type(node.value) in (int,float): return node.value
        if isinstance(node,ast.BinOp) and type(node.op) in _BINOPS:
            left,right=visit(node.left),visit(node.right)
            if isinstance(node.op,ast.Pow) and abs(right)>10: raise ValueError("Exponent is too large.")
            result=_BINOPS[type(node.op)](left,right)
            if abs(result)>10**100: raise ValueError("Result is too large.")
            return result
        if isinstance(node,ast.UnaryOp) and type(node.op) in _UNARY: return _UNARY[type(node.op)](visit(node.operand))
        raise ValueError("Only basic arithmetic is allowed.")
    return visit(tree)

def system_info():
    return {"OS":f"{platform.system()} {platform.release()}","Architecture":platform.machine(),
            "Python":platform.python_version(),"Device":platform.node() or "Unknown"}

def local_ip():
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        sock.settimeout(1); sock.connect(("1.1.1.1",80)); return sock.getsockname()[0]
    except OSError: return "127.0.0.1"
    finally: sock.close()

def dns_lookup(hostname):
    if not hostname or len(hostname)>253 or any(c.isspace() for c in hostname): raise ValueError("Enter a valid hostname.")
    return sorted({item[4][0] for item in socket.getaddrinfo(hostname,None)})

def http_headers(url):
    parsed=urllib.parse.urlparse(url if "://" in url else "https://"+url)
    if parsed.scheme not in ("http","https") or not parsed.hostname: raise ValueError("Only valid HTTP or HTTPS URLs are supported.")
    request=urllib.request.Request(parsed.geturl(),method="HEAD",headers={"User-Agent":APP_NAME+"/"+VERSION})
    try:
        with urllib.request.urlopen(request,timeout=8) as response: return response.status,dict(response.headers.items())
    except urllib.error.HTTPError as exc: return exc.code,dict(exc.headers.items())

def _require_public_host(hostname):
    try: addresses=[ipaddress.ip_address(hostname)]
    except ValueError:
        try: addresses=[ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(hostname,None)]
        except OSError as exc: raise ValueError("Could not resolve host: "+str(exc)) from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("URL audit only accepts publicly routable hosts.")

def security_audit(url):
    parsed=urllib.parse.urlparse(url if "://" in url else "https://"+url)
    if parsed.scheme not in ("http","https") or not parsed.hostname: raise ValueError("Enter a valid HTTP or HTTPS URL.")
    _require_public_host(parsed.hostname)
    request=urllib.request.Request(parsed.geturl(),method="HEAD",headers={"User-Agent":APP_NAME+"/"+VERSION})
    try:
        with urllib.request.urlopen(request,timeout=10) as response: status,headers=response.status,dict(response.headers.items())
    except urllib.error.HTTPError as exc: status,headers=exc.code,dict(exc.headers.items())
    normalized={key.lower():value for key,value in headers.items()}
    return {"url":parsed.geturl(),"status":status,"https":parsed.scheme=="https",
            "present":[h for h in SECURITY_HEADERS if h in normalized],
            "missing":[h for h in SECURITY_HEADERS if h not in normalized],
            "note":"Header presence is a basic signal, not a full security assessment."}

def scan_local_ports(timeout=0.25):
    """Check fixed TCP ports on this device only; no remote target is accepted."""
    opened=[]
    for port in LOCAL_PORTS:
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        try:
            sock.settimeout(timeout)
            if sock.connect_ex(("127.0.0.1",port))==0: opened.append(port)
        finally: sock.close()
    return opened

def sha256_text(value):
    if not value: raise ValueError("Enter text to hash.")
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def save_note(note):
    if not note.strip(): raise ValueError("Note cannot be empty.")
    ensure_data_dir()
    with NOTES_FILE.open("a",encoding="utf-8") as stream: stream.write(note.strip().replace("\n"," ")+"\n")

def read_notes():
    if not NOTES_FILE.exists(): return "No notes saved yet."
    return NOTES_FILE.read_text(encoding="utf-8").strip() or "No notes saved yet."

def help_text(arabic=False):
    if arabic:
        return """أوامر ZervxStudio 6.1 — يعمل دون API:
 /help المساعدة | /sys معلومات الجهاز | /ip عنوان الشبكة
 /dns <host> فحص DNS | /headers <url> ترويسات الموقع
 /audit <url> مراجعة ترويسات أمان موقع عام
 /ports فحص منافذ الجهاز المحلي فقط
 /pass [length] كلمة مرور قوية | /hash <text> بصمة SHA-256
 /calc <expression> حاسبة | /note <text> حفظ ملاحظة
 /notes عرض الملاحظات | /model حالة النموذج | /model-download تنزيله\n /model-start تشغيل Qwen | /model-stop إيقافه | /time الوقت | /exit خروج
استخدم أدوات الشبكة فقط على الأنظمة التي تملكها أو لديك إذن بفحصها."""
    return f"""{APP_NAME} v{VERSION} — offline tools (no API key)
 /help                 Show this help
 /sys                  Device and OS information
 /ip                   This device's local IP
 /dns <hostname>       Resolve DNS
 /headers <url>        Read HTTP response headers
 /audit <url>          Review security headers on a public website
 /ports                Check common TCP ports on 127.0.0.1 only
 /pass [length]        Generate a secure password (12-128 chars)
 /hash <text>          Calculate a SHA-256 text digest
 /calc <expression>    Safe arithmetic calculator
 /note <text>          Save a local note
 /notes                Read saved notes
 /time                 Show local date and time
 /exit                 Quit
No API key, account, or cloud AI service is required.
Only assess systems you own or are authorized to test."""

class Studio:
    def __init__(self): self.history=[]
    def command(self,line):
        parts=line.strip().split(maxsplit=1); command=parts[0].lower() if parts else ""; arg=parts[1] if len(parts)>1 else ""
        try:
            if command in ("/help","/?"): return help_text()
            if command=="/sys": return "\n".join(f"{k}: {v}" for k,v in system_info().items())
            if command=="/ip": return "Local IP: "+local_ip()
            if command=="/dns": return "\n".join(dns_lookup(arg))
            if command=="/headers":
                status,headers=http_headers(arg); return f"HTTP {status}\n"+"\n".join(f"{k}: {v}" for k,v in headers.items())
            if command=="/audit":
                result=security_audit(arg)
                return (f"URL: {result['url']}\nHTTP: {result['status']}\nHTTPS: {result['https']}\n"
                        f"Present: {', '.join(result['present']) or 'none'}\n"
                        f"Missing: {', '.join(result['missing']) or 'none'}\n{result['note']}")
            if command=="/ports":
                opened=scan_local_ports(); return "Open local ports: "+(", ".join(map(str,opened)) if opened else "none detected")
            if command=="/pass": return generate_password(int(arg) if arg else 20)
            if command=="/hash": return sha256_text(arg)
            if command=="/calc": return str(calculate(arg))
            if command=="/note": save_note(arg); return "Note saved."
            if command=="/notes": return read_notes()
            if command=="/model": return str(model_status())
            if command=="/model-download": return download_model()
            if command=="/model-start": return start_local_model()
            if command=="/model-stop": return stop_local_model()
            if command=="/time": return dt.datetime.now().astimezone().isoformat(timespec="seconds")
            if command in ("/exit","/quit"): return "__EXIT__"
            return None
        except (ValueError,OSError,RuntimeError,KeyError,IndexError,ArithmeticError,SyntaxError) as exc:
            return "Error: "+str(exc)
    def reply(self,prompt):
        """Use the downloaded local Qwen model when its server is running."""
        self.history.append({"role":"user","content":prompt})
        self.history=self.history[-12:]
        text=prompt.strip().lower()
        if "api" in text or "key" in text or "مفتاح" in text:
            return "No AI API key or provider account is needed; ZervxStudio uses local Qwen inference."
        if local_ai_available():
            try:
                answer=local_model_chat(prompt,self.history[:-1])
                self.history.append({"role":"assistant","content":answer})
                self.history=self.history[-12:]
                return answer
            except Exception as exc:
                return "Local Qwen request failed: "+str(exc)
        if any(word in text for word in ("hello","hi","hey","مرحبا","السلام")):
            return "Hello! I'm ZervxStudio. I'm an offline-first assistant; download and start local Qwen with /model-download and /model-start."
        if "help" in text or "مساعدة" in text or "أوامر" in text: return help_text()
        if "version" in text or "الإصدار" in text: return APP_NAME+" v"+VERSION+" — local Qwen edition."
        return "Local Qwen is not running. Use /model-download, then /model-start. No cloud API key is required. Type /help for tools."

def main():
    studio=Studio()
    print(f"{APP_NAME} v{VERSION} — English / العربية — Offline")
    print("No API key required. Type /help for tools.")
    while True:
        try: line=input("\nYou> ").strip()
        except (EOFError,KeyboardInterrupt): print("\nGoodbye."); break
        if not line: continue
        if line.startswith("/"):
            result=studio.command(line)
            if result=="__EXIT__": print("Goodbye."); break
            if result is not None: print(f"\n{APP_NAME}> {result}"); continue
        print(f"\n{APP_NAME}> {studio.reply(line)}")

if __name__=="__main__": main()
