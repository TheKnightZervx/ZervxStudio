#!/usr/bin/env python3
"""ZervxStudio 6.3: direct offline utilities and Wi-Fi diagnostics."""
from __future__ import annotations
import ast, datetime as dt, hashlib, ipaddress, os, platform, secrets, socket, string, subprocess, re
import urllib.error, urllib.parse, urllib.request
from pathlib import Path
from typing import Any

APP_NAME = "ZervxStudio"
VERSION = "6.3.0"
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


def wifi_info():
    system = platform.system()
    if system == "Windows":
        result = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, timeout=8)
        if result.returncode: raise RuntimeError("Windows could not read Wi-Fi status.")
        data = {}
        for line in result.stdout.splitlines():
            if ":" in line:
                k, v = line.split(":", 1); data[k.strip().lower()] = v.strip()
        if data.get("state", "").lower() != "connected": return "Wi-Fi: disconnected"
        return "\n".join(["Wi-Fi: connected", "SSID: "+data.get("ssid","unknown"),
            "Signal: "+data.get("signal","unknown"), "Radio: "+data.get("radio type","unknown"),
            "Channel: "+data.get("channel","unknown"), "Authentication: "+data.get("authentication","unknown")])
    if system == "Linux":
        result = subprocess.run(["nmcli","-t","-f","ACTIVE,SSID,SIGNAL,SECURITY","dev","wifi"],capture_output=True,text=True,timeout=8)
        if result.returncode: raise RuntimeError("nmcli is unavailable; install NetworkManager.")
        for line in result.stdout.splitlines():
            fields=line.split(":")
            if fields and fields[0]=="yes":
                fields += ["unknown"]*4
                return "Wi-Fi: connected\nSSID: %s\nSignal: %s%%\nSecurity: %s" % (fields[1],fields[2],fields[3])
        return "Wi-Fi: disconnected"
    raise RuntimeError("Wi-Fi status is supported on Windows and Linux.")
def wifi_scan():
    system=platform.system()
    if system=="Windows":
        result=subprocess.run(["netsh","wlan","show","networks","mode=bssid"],capture_output=True,text=True,timeout=15)
        if result.returncode: raise RuntimeError("Windows Wi-Fi scan failed.")
        names=[line.split(":",1)[1].strip() for line in result.stdout.splitlines() if line.strip().lower().startswith("ssid ") and ":" in line]
    elif system=="Linux":
        result=subprocess.run(["nmcli","-t","-f","SSID","dev","wifi","list"],capture_output=True,text=True,timeout=15)
        if result.returncode: raise RuntimeError("Wi-Fi scan failed; check NetworkManager permissions.")
        names=[line.replace("\\:",":") for line in result.stdout.splitlines()]
    else: raise RuntimeError("Wi-Fi scanning is supported on Windows and Linux.")
    names=sorted({n for n in names if n},key=str.lower)
    return "Nearby Wi-Fi networks:\n"+("\n".join("- "+n for n in names) if names else "No network names found.")
def ping_host(hostname):
    if not hostname or len(hostname)>253 or not re.fullmatch(r"[A-Za-z0-9.:-]+",hostname):
        raise ValueError("Enter a valid hostname or IP address.")
    command=["ping","-n" if platform.system()=="Windows" else "-c","4",hostname]
    result=subprocess.run(command,capture_output=True,text=True,timeout=20)
    return (result.stdout or result.stderr).strip() or "Ping returned no output."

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
        return """أوامر ZervxStudio 6.3 — أدوات مباشرة بدون AI:
 /help | /sys | /ip | /wifi | /wifi-scan | /ping <host> | /dns <host>
 /headers <url> | /audit <url> | /ports | /pass [length] | /hash <text>
 /calc <expression> | /note <text> | /notes | /time | /exit
استخدم أدوات الشبكة فقط على الأنظمة التي تملكها أو لديك إذن بفحصها."""
    return f"""{APP_NAME} v{VERSION} — direct tools, no AI
 /help                 Show commands
 /sys                  Device and OS information
 /ip                   This device's local IP
 /wifi                 Current Wi-Fi connection and signal
 /wifi-scan            List nearby Wi-Fi network names
 /ping <host>          Send four connectivity probes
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
Commands execute fixed actions; there is no chatbot, AI model, or API key.
Only assess systems you own or are authorized to test."""

class Studio:
    def command(self,line):
        parts=line.strip().split(maxsplit=1); command=parts[0].lower() if parts else ""; arg=parts[1] if len(parts)>1 else ""
        try:
            if command in ("/help","/?"): return help_text()
            if command=="/sys": return "\n".join(f"{k}: {v}" for k,v in system_info().items())
            if command=="/ip": return "Local IP: "+local_ip()
            if command=="/wifi": return wifi_info()
            if command=="/wifi-scan": return wifi_scan()
            if command=="/ping": return ping_host(arg)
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
            if command=="/time": return dt.datetime.now().astimezone().isoformat(timespec="seconds")
            if command in ("/exit","/quit"): return "__EXIT__"
            return "Unknown command. Type /help to see available tools."
        except (ValueError,OSError,RuntimeError,KeyError,IndexError,ArithmeticError,SyntaxError,subprocess.TimeoutExpired) as exc:
            return "Error: "+str(exc)

def main():
    studio=Studio()
    print(f"{APP_NAME} v{VERSION} — direct tools / أدوات مباشرة")
    print("No AI, model, or API key. Type /help for commands.")
    while True:
        try: line=input("\nYou> ").strip()
        except (EOFError,KeyboardInterrupt): print("\nGoodbye."); break
        if not line: continue
        if line.startswith("/"):
            result=studio.command(line)
            if result=="__EXIT__": print("Goodbye."); break
            if result is not None: print(f"\n{APP_NAME}> {result}"); continue
        print(f"\n{APP_NAME}> Unknown command. Type /help to see available tools.")

if __name__=="__main__": main()
