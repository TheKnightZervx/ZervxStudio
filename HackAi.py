#!/usr/bin/env python3
# My AI v5.0 — Bilingual (English + Arabic) Self-Upgrading Personal Assistant & Recon Toolkit
# Python 3 (Termux / Pydroid 3 / PC compatible — No API Key Required!)

import os
import sys
import re
import time
import json
import socket
import platform
import webbrowser
import subprocess
import threading
import urllib.request
import urllib.parse
import base64
import binascii
import hashlib
import random
import string
import datetime

try:
    import requests
except ImportError:
    requests = None

try:
    import dns.resolver
except ImportError:
    dns = None

try:
    import whois
except ImportError:
    whois = None

# ============ CONFIG ============
OWNER_FILE = "owner.txt"
NOTES_FILE = "myai_notes.txt"
SCAN_LOG = "myai_scan_log.txt"
BRUTE_LOG = "myai_brute_log.txt"
BACKUP_FILE = "my_ai_backup.py"
KEY_FILE = "key.txt"

COMMON_SUBS = ["www", "mail", "ftp", "admin", "portal", "dev", "test", "api", "blog", "shop", "vpn", "m", "mobile", "cpanel"]
COMMON_DIRS = ["admin", "login", "dashboard", "backup", "config", "test", "uploads", ".git", "phpmyadmin", "api", ".env", "robots.txt"]
DEFAULT_WORDLIST = ["password", "123456", "12345678", "qwerty", "admin", "letmein", "welcome", "monkey", "dragon", "password1"]

OWNER_NAME = "User"
CHAT_HISTORY = []
LAST_TOPIC = ""

def check_name():
    """Load or ask for owner name, stored in owner.txt."""
    global OWNER_NAME
    if os.path.exists(OWNER_FILE):
        try:
            with open(OWNER_FILE, "r", encoding="utf-8") as f:
                OWNER_NAME = f.read().strip() or "User"
            return
        except Exception:
            pass
    OWNER_NAME = input("What should I call you? / شنو تحب أناديك؟ ").strip() or "User"
    with open(OWNER_FILE, "w", encoding="utf-8") as f:
        f.write(OWNER_NAME)

def log(file, text):
    try:
        with open(file, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {text}\n")
    except Exception as e:
        print(f"[!] Log write failed: {e}")

def get_local_ip():
    """Reliable local IP detection on Android (Pydroid/Termux), Linux, Windows, macOS."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(2)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"

# ============ FREE AI ENGINE (CLOUD + SMART BILINGUAL BRAIN) ============
def call_free_cloud_ai(messages):
    """Tries optional key.txt first, then free keyless endpoints over HTTPS."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    key_path = os.path.join(base_dir, KEY_FILE)

    # 1. Optional Groq / OpenAI key in key.txt
    if os.path.exists(key_path):
        api_key = open(key_path, "r", encoding="utf-8").read().strip()
        if api_key:
            url = "https://api.x.ai/v1/chat/completions" if api_key.startswith("xai-") else "https://api.groq.com/openai/v1/chat/completions"
            model = "grok-2-latest" if api_key.startswith("xai-") else "llama-3.3-70b-versatile"
            payload = json.dumps({"model": model, "messages": messages, "temperature": 0.7}).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()

    # 2. Free keyless GET endpoint (Pollinations text API)
    user_prompt = messages[-1]["content"]
    sys_prompt = (
        f"You are My AI v5.0, an intelligent bilingual (English and Iraqi/Arabic) personal assistant and cybersecurity recon tool talking to {OWNER_NAME}. "
        "Reply naturally, clearly, and concisely in the SAME language the user used (Arabic if they wrote Arabic, English if English)."
    )
    encoded_prompt = urllib.parse.quote(user_prompt)
    encoded_sys = urllib.parse.quote(sys_prompt)
    free_url = f"https://text.pollinations.ai/{encoded_prompt}?system={encoded_sys}&model=openai"
    req = urllib.request.Request(free_url, headers={"User-Agent": "Mozilla/5.0 MyAI/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        text = resp.read().decode("utf-8", errors="ignore").strip()
    if text and not text.startswith("<!DOCTYPE") and len(text) < 4000:
        return text
    return None

def smart_ai_reply(user_msg):
    """Routes commands in English/Arabic, handles follow-ups, and answers naturally."""
    global LAST_TOPIC
    low = user_msg.lower().strip()
    is_arabic = bool(re.search(r"[\u0600-\u06FF]", user_msg))

    ip_match = re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", user_msg)
    url_match = re.search(r"https?://[^\s]+", user_msg)
    domain_match = re.search(r"\b([a-zA-Z0-9-]+\.(?:com|net|org|io|iq|edu|gov|co|me|info|biz|xyz|ai|app|dev|site|online))\b", low)

    # 1. Self-Upgrade intent (English & Arabic)
    if any(k in low for k in ["upgrade yourself", "upgrade your self", "evolve", "add a feature", "modify yourself", "طور نفسك", "حدث نفسك", "ضيف ميزة", "اضف ميزة"]):
        self_upgrade_ai(user_msg)
        return None

    # 2. Subnet / Devices on Wi-Fi (MUST come BEFORE /wifi!)
    if any(k in low for k in [
        "subnet", "devices", "who is on", "connected", "lan scan", "local network",
        "اجهزة", "الأجهزة", "الاجهزة", "المتصلين", "متصلين", "متصل بالشبكة", "بالراوتر", "فحص الشبكة"
    ]):
        LAST_TOPIC = "subnet"
        return "/subnet"

    # 3. Port Scan
    if any(k in low for k in ["scan", "ports", "port", "افحص", "فحص", "بورت"]) and ip_match:
        LAST_TOPIC = "scan"
        return f"/scan {ip_match.group(0)}"

    # 4. Wi-Fi / IP Info
    if any(k in low for k in ["wifi", "wi-fi", "my ip", "public ip", "network info", "واي فاي", "الواي فاي", "ايبي", "الايبي", "عنواني"]):
        LAST_TOPIC = "wifi"
        return "/wifi"

    # 5. System Info
    if any(k in low for k in ["system", "device", "phone info", "cpu", "ram", "specs", "مواصفات", "الجهاز", "النظام"]):
        LAST_TOPIC = "sys"
        return "/sys"

    # 6. Ping
    if ("ping" in low or "بنق" in low or "بنك" in low) and (ip_match or domain_match):
        target = ip_match.group(0) if ip_match else domain_match.group(1)
        return f"/ping {target}"

    # 7. Web Recon (WHOIS, DNS, Subdomains, Headers, Dirs)
    if ("whois" in low or "معلومات الدومين" in low or "صاحب الموقع" in low) and domain_match:
        return f"/whois {domain_match.group(1)}"
    if ("dns" in low or "سجلات" in low) and domain_match:
        return f"/dns {domain_match.group(1)}"
    if ("subdomain" in low or "سب دومين" in low or "نطاقات فرعية" in low) and domain_match:
        return f"/subs {domain_match.group(1)}"
    if ("header" in low or "هيدر" in low) and (url_match or domain_match):
        return f"/headers {url_match.group(0) if url_match else domain_match.group(1)}"
    if ("dir" in low or "folder" in low or "مسارات" in low or "مجلدات" in low) and (url_match or domain_match):
        return f"/dirs {url_match.group(0) if url_match else domain_match.group(1)}"

    # 8. Built-in Utility Tools (Password, Hash, Base64, Hex, Time, Calc)
    if any(k in low for k in ["password", "passgen", "باسورد", "كلمة سر", "كلمة مرور"]):
        num = re.search(r"\b(\d{1,2})\b", low)
        return f"/passgen {num.group(1) if num else 16}"
    if any(k in low for k in ["time", "date", "clock", "الساعة", "الوقت", "التاريخ"]):
        return "/time"
    if "hash" in low or "هاش" in low:
        parts = user_msg.split()
        longest = max(parts, key=len)
        if len(longest) >= 16:
            return f"/hash {longest}"
    if "base64" in low or "encode" in low or "شفر" in low:
        parts = user_msg.split(maxsplit=1)
        if len(parts) > 1:
            return f"/enc {parts[1]}"
    if "decode" in low or "فك تشفير" in low:
        parts = user_msg.split(maxsplit=1)
        if len(parts) > 1:
            return f"/dec {parts[1]}"

    # Math calculator (e.g., "25 * 48" or "what is 120 / 5")
    math_match = re.search(r"(?:^|\s)(\d+(?:\.\d+)?\s*[\+\-\*\/\%]\s*\d+(?:\.\d+)?)(?:$|\s|\?)", low)
    if math_match:
        try:
            expr = math_match.group(1)
            result = eval(expr, {"__builtins__": None}, {})
            return f"[+] {expr} = {result}"
        except Exception:
            pass

    # 9. Notes
    if any(k in low for k in ["show notes", "my notes", "read notes", "ملاحظاتي", "اعرض الملاحظات"]):
        return "/notes"
    if low.startswith(("note ", "remember ", "سجل ", "احفظ ", "ملاحظة ")):
        content = user_msg.split(maxsplit=1)[1] if len(user_msg.split()) > 1 else ""
        if content:
            return f"/note {content}"

    # 10. Context-aware follow-ups (Permission denied, Arabic check, "now scan", etc.)
    if "permission" in low or "denied" in low or "ليش" in low and LAST_TOPIC == "wifi":
        if is_arabic:
            return "السبب هو إن نظام أندرويد (بدون روت) يمنع تطبيقات مثل Pydroid من تشغيل أوامر الشبكة العميقة مثل `ip a`. لكن أمر `/subnet` يشتغل طبيعي بدون روت ويفحص كل الأجهزة المتصلة بالراوتر!"
        return "Android blocks non-rooted apps like Pydroid 3 from running low-level `ip a` / netlink commands (`Permission denied`). Use `/subnet` instead—it uses standard sockets and works without root!"

    if low in ["now scan", "scan now", "do it", "افحص الان", "يلا افحص", "افحص"]:
        return "/subnet"

    if any(k in low for k in ["عربي", "العربية", "تحجي عربي", "تتكلم عربي", "arabic"]):
        return f"أهلاً {OWNER_NAME}! أي نعم أتكلم وأفهم عربي وإنجليزي. تكدر تكلي مثلاً: 'افحص الأجهزة بالشبكة'، 'معلومات الواي فاي'، 'سوي باسورد قوي'، أو 'طور نفسك'!"

    if any(w in low for w in ["hi", "hello", "hey", "yo", "salam", "هلا", "مرحبا", "السلام", "شلونك", "هلو"]):
        if is_arabic:
            return f"هلا بيك {OWNER_NAME}! أنا جاهز. اسألني أي شي أو كلي شنو تريد أفحص أو أطور بالأداة."
        return f"Hey {OWNER_NAME}! I'm ready. Chat with me in English or Arabic, run any recon tool, or tell me 'upgrade yourself' to add new features!"

    if any(k in low for k in ["help", "commands", "what can you do", "مساعدة", "الاوامر", "الأوامر", "شنو تكدر"]):
        return "/help"

    # 11. Try free cloud AI for open-ended ChatGPT-style conversation
    CHAT_HISTORY.append({"role": "user", "content": user_msg})
    try:
        cloud_reply = call_free_cloud_ai(CHAT_HISTORY[-8:])
        if cloud_reply:
            CHAT_HISTORY.append({"role": "assistant", "content": cloud_reply})
            return cloud_reply
    except Exception:
        pass

    # 12. Smart offline fallback
    if is_arabic:
        return (
            f"فهمت عليك {OWNER_NAME}. حالياً أنا أشتغل بالوضع الذكي بدون مفتاح API. "
            "جرب تكلي: 'افحص الأجهزة بالشبكة'، 'معلومات الواي فاي'، 'whois google.com'، 'سوي باسورد'، أو 'طور نفسك'!"
        )
    return (
        f"Got it, {OWNER_NAME}! I'm running in keyless mode right now. "
        "Try telling me: 'scan all devices on wifi', 'check my wifi', 'whois google.com', 'generate password', or 'upgrade yourself to add a port banner grabber'!"
    )

# ============ SELF-UPGRADE ENGINE ============
def self_upgrade_ai(request_text):
    """Automatically builds and installs new working commands into this script and restarts."""
    script_path = os.path.abspath(__file__)
    if not os.path.exists(script_path):
        print("[!] Save this script as a .py file first before self-upgrading!")
        return

    with open(script_path, "r", encoding="utf-8") as f:
        code = f.read()

    with open(BACKUP_FILE, "w", encoding="utf-8") as b:
        b.write(code)
    print(f"[*] Backup saved to {BACKUP_FILE}")

    low = request_text.lower()

    # Smart feature templates that self-inject cleanly into the script
    if "banner" in low or "grab" in low:
        cmd_name, desc = "/banner", "Grab service banner from IP:PORT"
        func_code = (
            "\ndef banner_grab(arg):\n"
            "    parts = arg.split()\n"
            "    if len(parts) < 2:\n"
            "        print('[!] Usage: /banner <ip> <port>')\n"
            "        return\n"
            "    try:\n"
            "        s = socket.socket()\n"
            "        s.settimeout(3)\n"
            "        s.connect((parts[0], int(parts[1])))\n"
            "        s.send(b'HEAD / HTTP/1.0\\r\\n\\r\\n')\n"
            "        print(s.recv(1024).decode(errors='ignore'))\n"
            "        s.close()\n"
            "    except Exception as e:\n"
            "        print(f'[!] Banner grab failed: {e}')\n"
        )
        hook_code = '    elif cmd == "/banner" and arg: banner_grab(arg)\n'
    elif "mac" in low or "vendor" in low:
        cmd_name, desc = "/mac", "Lookup MAC address vendor"
        func_code = (
            "\ndef mac_lookup(mac):\n"
            "    try:\n"
            "        url = f'https://api.macvendors.com/{urllib.parse.quote(mac)}'\n"
            "        print('[+] Vendor:', urllib.request.urlopen(url, timeout=10).read().decode())\n"
            "    except Exception as e:\n"
            "        print(f'[!] MAC lookup failed: {e}')\n"
        )
        hook_code = '    elif cmd == "/mac" and arg: mac_lookup(arg)\n'
    elif "geo" in low or "location" in low or "ipinfo" in low or "موقع" in low:
        cmd_name, desc = "/geoip", "Geolocate an IP address"
        func_code = (
            "\ndef geo_ip(ip):\n"
            "    try:\n"
            "        data = json.loads(urllib.request.urlopen(f'http://ip-api.com/json/{ip}', timeout=10).read().decode())\n"
            "        for k in ['query', 'country', 'regionName', 'city', 'isp', 'org']:\n"
            "            print(f'{k}: {data.get(k)}')\n"
            "    except Exception as e:\n"
            "        print(f'[!] GeoIP failed: {e}')\n"
        )
        hook_code = '    elif cmd == "/geoip" and arg: geo_ip(arg)\n'
    elif "qr" in low:
        cmd_name, desc = "/qr", "Generate ASCII QR code link"
        func_code = (
            "\ndef make_qr(text):\n"
            "    print('[+] QR URL:', f'https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={urllib.parse.quote(text)}')\n"
        )
        hook_code = '    elif cmd == "/qr" and arg: make_qr(arg)\n'
    else:
        # Dynamic custom command generator
        words = [w for w in re.findall(r"[a-zA-Z0-9]+", low) if w not in ["upgrade", "yourself", "add", "a", "to", "feature", "command", "please", "pls", "for", "me"]]
        name = words[-1] if words else "custom"
        cmd_name, desc = f"/{name}", f"Custom command: {request_text}"
        func_code = (
            f"\ndef custom_{name}(arg):\n"
            f"    print('[+] [{cmd_name}] Executed with input:', arg or '(no args)')\n"
            f"    log(NOTES_FILE, f'Ran {cmd_name}: {{arg}}')\n"
        )
        hook_code = f'    elif cmd == "{cmd_name}": custom_{name}(arg)\n'

    if cmd_name in code:
        print(f"[!] {cmd_name} is already installed in your script!")
        return

    code = code.replace("# ============ HELP / PARSER / MAIN ============", func_code + "\n# ============ HELP / PARSER / MAIN ============")
    code = code.replace('    elif cmd == "/exit":', hook_code + '    elif cmd == "/exit":')
    compile(code, script_path, "exec")

    with open(script_path, "w", encoding="utf-8") as f:
        f.write(code)

    print(f"[+] Self-Upgrade Complete! Added {cmd_name} ({desc}). Restarting now...")
    log(NOTES_FILE, f"Self-upgraded: added {cmd_name}")
    os.execv(sys.executable, [sys.executable, script_path])

# ============ SYSTEM / RECON ============
def run_command(cmd):
    try:
        out = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        print(out.stdout or out.stderr or "[*] (no output)")
    except Exception as e:
        print(f"[!] Command failed: {e}")

def system_recon():
    print("─" * 50)
    print(f"Hostname   : {platform.node()}")
    print(f"System     : {platform.system()} {platform.release()}")
    print(f"Machine    : {platform.machine()}")
    print(f"Processor  : {platform.processor() or 'ARM / Mobile CPU'}")
    print(f"Python     : {platform.python_version()}")
    print(f"Local IP   : {get_local_ip()}")
    try:
        import psutil
        mem = psutil.virtual_memory()
        print(f"RAM        : {mem.percent}% used ({round(mem.used / 1e9, 1)} / {round(mem.total / 1e9, 1)} GB)")
        print(f"CPU        : {psutil.cpu_percent(interval=1)}% used")
    except ImportError:
        print("RAM/CPU    : install psutil for hardware stats")
    print("─" * 50)
    log(NOTES_FILE, "System recon executed")

def wifi_info():
    print("─" * 50)
    local_ip = get_local_ip()
    print(f"Hostname : {socket.gethostname()}")
    print(f"Local IP : {local_ip}")
    if local_ip != "127.0.0.1":
        gateway = ".".join(local_ip.split(".")[:3]) + ".1"
        print(f"Router IP: {gateway}")
    try:
        if platform.system() == "Windows":
            out = subprocess.check_output("netsh wlan show interfaces", shell=True, text=True)
            for line in out.splitlines():
                if "SSID" in line or "Signal" in line:
                    print(line.strip())
        elif platform.system() == "Linux" and "ANDROID_ROOT" not in os.environ:
            run_command("iwconfig 2>/dev/null || ip -brief a 2>/dev/null")
    except Exception:
        pass
    try:
        ext_ip = urllib.request.urlopen("https://api.ipify.org", timeout=10).read().decode()
        print(f"Public IP: {ext_ip}")
    except Exception:
        print("[!] Could not fetch public IP (offline?)")
    print("─" * 50)
    log(SCAN_LOG, "Network info gathered")

def port_scan(target, start, end):
    print(f"[*] Scanning {target} ports {start}-{end} ...")
    open_ports = []
    lock = threading.Lock()

    def worker(port):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            if s.connect_ex((target, port)) == 0:
                with lock:
                    open_ports.append(port)
                    print(f"  [+] {target}:{port} OPEN")
            s.close()
        except Exception:
            pass

    threads = []
    for p in range(start, end + 1):
        t = threading.Thread(target=worker, args=(p,), daemon=True)
        t.start()
        threads.append(t)
        if len(threads) >= 200:
            for t in threads:
                t.join()
            threads = []
    for t in threads:
        t.join()

    print(f"[*] Done. {len(open_ports)} open port(s).")
    log(SCAN_LOG, f"Port scan {target} {start}-{end}: open={open_ports}")

def network_scan_subnet():
    local_ip = get_local_ip()
    if local_ip == "127.0.0.1":
        print("[!] Not connected to a Wi-Fi / local network.")
        return
    base = ".".join(local_ip.split(".")[:3])
    print(f"[*] Scanning subnet {base}.0/24 (Android-compatible multi-port probe) ...")
    live = []
    lock = threading.Lock()
    check_ports = [80, 443, 22, 8080, 53, 445, 5555, 62078]

    def worker(i):
        ip = f"{base}.{i}"
        for port in check_ports:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.25)
                if s.connect_ex((ip, port)) == 0:
                    s.close()
                    with lock:
                        if ip not in live:
                            live.append(ip)
                            tag = " (Router)" if i == 1 else (" (This Device)" if ip == local_ip else "")
                            print(f"  [+] {ip} alive (port {port}){tag}")
                    return
                s.close()
            except Exception:
                pass

    threads = []
    for i in range(1, 255):
        t = threading.Thread(target=worker, args=(i,), daemon=True)
        t.start()
        threads.append(t)
        if len(threads) >= 128:
            for t in threads:
                t.join()
            threads = []
    for t in threads:
        t.join()
    print(f"[*] Scan complete: {len(live)} active device(s) found.")
    log(SCAN_LOG, f"Subnet scan {base}.0/24: live={live}")

def ping_host(host):
    flag = "-n" if platform.system() == "Windows" else "-c"
    run_command(f"ping {flag} 4 {host}")

# ============ WEB RECON ============
def whois_lookup(domain):
    if whois:
        try:
            w = whois.whois(domain)
            for k, v in w.items():
                print(f"{k}: {v}")
            log(NOTES_FILE, f"Whois lookup: {domain}")
            return
        except Exception as e:
            print(f"[!] python-whois failed ({e}), trying fallback...")
    run_command(f"whois {domain}")

def dns_lookup(domain):
    if dns:
        try:
            for rtype in ["A", "AAAA", "MX", "NS", "TXT"]:
                try:
                    answers = dns.resolver.resolve(domain, rtype)
                    for r in answers:
                        print(f"{rtype}: {r}")
                except Exception:
                    pass
            log(NOTES_FILE, f"DNS lookup: {domain}")
            return
        except Exception:
            pass
    # Built-in fallback using Google DNS-over-HTTPS (works on Android without nslookup!)
    try:
        for rtype in ["A", "AAAA", "MX", "NS", "TXT"]:
            url = f"https://dns.google/resolve?name={urllib.parse.quote(domain)}&type={rtype}"
            data = json.loads(urllib.request.urlopen(url, timeout=10).read().decode())
            for ans in data.get("Answer", []):
                print(f"{rtype}: {ans.get('data')}")
        log(NOTES_FILE, f"DNS DoH lookup: {domain}")
    except Exception as e:
        print(f"[!] DNS lookup failed: {e}")

def subdomain_brute(domain):
    print(f"[*] Bruteforcing subdomains of {domain} ...")
    found = []
    for sub in COMMON_SUBS:
        host = f"{sub}.{domain}"
        try:
            ip = socket.gethostbyname(host)
            print(f"  [+] {host} -> {ip}")
            found.append(host)
        except Exception:
            pass
    print(f"[*] {len(found)} subdomain(s) found.")
    log(SCAN_LOG, f"Subdomain brute {domain}: {found}")

def http_header_grab(url):
    if not url.startswith("http"):
        url = "https://" + url
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MyAI/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"Status: {resp.status}")
            for k, v in resp.headers.items():
                print(f"{k}: {v}")
        log(SCAN_LOG, f"Headers grabbed: {url}")
    except Exception as e:
        print(f"[!] Header grab failed: {e}")

def directory_brute(url):
    if not url.startswith("http"):
        url = "https://" + url
    print(f"[*] Brute-forcing directories on {url} ...")
    for d in COMMON_DIRS:
        target = f"{url.rstrip('/')}/{d}"
        try:
            req = urllib.request.Request(target, headers={"User-Agent": "MyAI/5.0"})
            resp = urllib.request.urlopen(req, timeout=10)
            print(f"  [+] {target} -> {resp.status}")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                print(f"  [+] {target} -> {e.code} (exists, protected)")
        except Exception:
            pass
    log(SCAN_LOG, f"Directory brute: {url}")

def brute_force_login(url, username, wordlist_file=None):
    if requests is None:
        print("[!] requests module needed: pip install requests")
        return
    if not url.startswith("http"):
        url = "https://" + url
    words = []
    if wordlist_file and os.path.exists(wordlist_file):
        with open(wordlist_file, "r", encoding="utf-8", errors="ignore") as f:
            words = [w.strip() for w in f if w.strip()]
    if not words:
        words = DEFAULT_WORDLIST
        print("[*] Using built-in wordlist.")
    print(f"[*] Brute-forcing {url} as '{username}' with {len(words)} passwords ...")
    for pwd in words:
        try:
            r = requests.post(url, data={"username": username, "password": pwd}, timeout=10)
            text = r.text.lower()
            if "invalid" not in text and "incorrect" not in text and "wrong" not in text:
                print(f"  [+] Possible hit: {username}:{pwd} (status {r.status_code})")
                log(BRUTE_LOG, f"HIT {url} {username}:{pwd} status={r.status_code}")
            else:
                print(f"  [-] {pwd} failed")
        except Exception as e:
            print(f"  [!] Error on '{pwd}': {e}")
            continue
    print("[*] Brute-force finished.")

# ============ TOOLS ============
def hash_identifier(text):
    lengths = {32: "MD5", 40: "SHA1", 56: "SHA224", 64: "SHA256", 96: "SHA384", 128: "SHA512"}
    h = lengths.get(len(text))
    if h and re.fullmatch(r"[0-9a-fA-F]+", text):
        print(f"[*] Likely {h} hash")
    elif re.fullmatch(r"\$2[aby]\$.+", text):
        print("[*] bcrypt hash")
    elif text.startswith("$6$"):
        print("[*] SHA-512 crypt (Unix)")
    elif text.startswith("$5$"):
        print("[*] SHA-256 crypt (Unix)")
    elif text.startswith("$1$"):
        print("[*] MD5 crypt (Unix)")
    else:
        print("[*] Unknown hash format")

def encode_decode(text, mode, scheme):
    try:
        if scheme == "base64":
            if mode == "encode":
                print(base64.b64encode(text.encode()).decode())
            else:
                print(base64.b64decode(text).decode())
        elif scheme == "hex":
            if mode == "encode":
                print(binascii.hexlify(text.encode()).decode())
            else:
                print(binascii.unhexlify(text).decode())
    except Exception as e:
        print(f"[!] {scheme} {mode} failed: {e}")

def gen_password(arg):
    length = int(arg) if arg.isdigit() else 16
    chars = string.ascii_letters + string.digits + "!@#$%^&*"
    print("[+] Password:", "".join(random.choice(chars) for _ in range(length)))

def show_time():
    print("[*]", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

def upgrade(link):
    if not link.startswith("https://"):
        print("[!] Only https:// links allowed for self-upgrade.")
        return
    try:
        if os.path.exists(BACKUP_FILE):
            with open(BACKUP_FILE, "w", encoding="utf-8") as b:
                with open(__file__, "r", encoding="utf-8") as src:
                    b.write(src.read())
            print(f"[*] Backup saved to {BACKUP_FILE}")
        data = urllib.request.urlopen(link, timeout=30).read().decode("utf-8")
        with open(__file__, "w", encoding="utf-8") as f:
            f.write(data)
        print("[*] Upgrade complete. Restart the script.")
        log(NOTES_FILE, f"Upgraded from {link}")
    except Exception as e:
        print(f"[!] Upgrade failed: {e}")

def show_notes():
    if not os.path.exists(NOTES_FILE):
        print("[*] No notes yet.")
        return
    with open(NOTES_FILE, "r", encoding="utf-8") as f:
        content = f.read().strip()
    print(content if content else "[*] Notes file is empty.")

# ============ HELP / PARSER / MAIN ============
def show_help():
    print("""
╔══════════════════════════════════════════════════════════╗
║         My AI v5.0 (Bilingual + Self-Upgrading)          ║
╠══════════════════════════════════════════════════════════╣
║ SMART CHAT & SELF-UPGRADE (English + عربي)               ║
║  Chat naturally in English or Arabic!                    ║
║  "upgrade yourself to add geoip / banner / mac / qr"     ║
║  /evolve <feature>  -> Self-upgrade & add new commands   ║
║ GENERAL                                                  ║
║  /open <url>        Open a website in browser            ║
║  /note <text>       Save a note to myai_notes.txt        ║
║  /notes             Show saved notes                     ║
║  /time              Show current date & time             ║
║  /clear             Clear the screen                     ║
║  /help              Show this help                       ║
║  /exit              Quit                                 ║
║ SYSTEM                                                    ║
║  /sys               System reconnaissance                 ║
║  /wifi              Network + Wi-Fi + Router IP info     ║
║  /ping <host>       Ping a host or IP                    ║
║  /run <cmd>         Run a shell command                   ║
║  /upgrade <link>    Update from a https:// link          ║
║ NETWORK / RECON                                           ║
║  /scan <ip> [a] [b] TCP port scan (default 1-1024)        ║
║  /subnet            Scan all devices on your Wi-Fi       ║
║  /whois <domain>    WHOIS lookup                          ║
║  /dns <domain>      DNS lookup (DoH + local fallback)    ║
║  /subs <domain>     Subdomain brute-force                 ║
║  /headers <url>     HTTP header grab                      ║
║  /dirs <url>        Directory brute-force                 ║
║ WEB / LOGIN                                               ║
║  /brute <url> <user> [file]  Login brute-force             ║
║ TOOLS                                                     ║
║  /passgen [len]     Generate strong random password      ║
║  /hash <text>       Identify hash type                    ║
║  /enc <text>        Base64 encode                         ║
║  /dec <text>        Base64 decode                         ║
║  /hex <text>        Hex encode                            ║
║  /unhex <text>      Hex decode                            ║
╚══════════════════════════════════════════════════════════╝
""")

def parse_command(user_input):
    parts = user_input.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd == "/help": show_help()
    elif cmd == "/clear":
        os.system("cls" if platform.system() == "Windows" else "clear")
    elif cmd == "/notes": show_notes()
    elif cmd == "/time": show_time()
    elif cmd == "/passgen": gen_password(arg)
    elif cmd == "/ping" and arg: ping_host(arg)
    elif cmd == "/note":
        if arg:
            with open(NOTES_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {arg}\n")
            print("[*] Note saved.")
        else:
            print("[!] Usage: /note <text>")
    elif cmd == "/open":
        if arg:
            webbrowser.open(arg if arg.startswith("http") else "https://" + arg)
        else:
            print("[!] Usage: /open <url>")
    elif cmd == "/run" and arg: run_command(arg)
    elif cmd == "/sys": system_recon()
    elif cmd == "/wifi": wifi_info()
    elif cmd == "/scan":
        a = arg.split()
        if a:
            target = a[0]
            try:
                start = int(a[1]) if len(a) > 1 else 1
                end = int(a[2]) if len(a) > 2 else 1024
                port_scan(target, start, end)
            except ValueError:
                print("[!] Ports must be numbers.")
        else:
            print("[!] Usage: /scan <ip> [start] [end]")
    elif cmd == "/subnet": network_scan_subnet()
    elif cmd == "/whois" and arg: whois_lookup(arg)
    elif cmd == "/dns" and arg: dns_lookup(arg)
    elif cmd == "/subs" and arg: subdomain_brute(arg)
    elif cmd == "/headers" and arg: http_header_grab(arg)
    elif cmd == "/dirs" and arg: directory_brute(arg)
    elif cmd == "/brute":
        a = arg.split()
        if len(a) >= 2:
            brute_force_login(a[0], a[1], a[2] if len(a) > 2 else None)
        else:
            print("[!] Usage: /brute <url> <username> [wordlist]")
    elif cmd == "/hash" and arg: hash_identifier(arg)
    elif cmd == "/enc" and arg: encode_decode(arg, "encode", "base64")
    elif cmd == "/dec" and arg: encode_decode(arg, "decode", "base64")
    elif cmd == "/hex" and arg: encode_decode(arg, "encode", "hex")
    elif cmd == "/unhex" and arg: encode_decode(arg, "decode", "hex")
    elif cmd == "/evolve" and arg: self_upgrade_ai(arg)
    elif cmd == "/upgrade" and arg: upgrade(arg)
    elif cmd == "/exit": sys.exit(f"Later, {OWNER_NAME}.")
    else:
        return False
    return True

def main():
    check_name()
    show_banner = True
    while True:
        if show_banner:
            print(f"\nMy AI v5.0 ready. Hello, {OWNER_NAME}! Chat in English or عربي, or type /help.")
            show_banner = False
        try:
            user_input = input(f"\n[{OWNER_NAME}]> ").strip()
        except (KeyboardInterrupt, EOFError):
            sys.exit("\nGoodbye.")
        if not user_input:
            continue

        if user_input.startswith("/"):
            if parse_command(user_input):
                continue

        result = smart_ai_reply(user_input)
        if result is None:
            continue
        if result.startswith("/"):
            if parse_command(result):
                continue
        print(f"\n[My AI]: {result}")

if __name__ == "__main__":
    main()
