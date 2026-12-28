"""Local GGUF model manager and llama.cpp client for ZervxStudio."""
import json, os, shutil, subprocess, time, urllib.request
from pathlib import Path

MODEL_REPO = "mradermacher/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF"
MODEL_FILE = "Qwen2.5-Coder-7B-Instruct-abliterated.IQ3_M.gguf"
MODEL_URL = "https://huggingface.co/" + MODEL_REPO + "/resolve/main/" + MODEL_FILE
MODEL_DIR = Path(os.environ.get("ZERVXSTUDIO_MODEL_DIR", Path.home() / ".zervxstudio" / "models")).expanduser()
MODEL_PATH = MODEL_DIR / MODEL_FILE
SERVER_URL = "http://127.0.0.1:8080"
SERVER_EXE = os.environ.get("ZERVXSTUDIO_LLAMA_SERVER", "llama-server")
_PROCESS = None

def local_ai_available():
    try:
        with urllib.request.urlopen(SERVER_URL + "/health", timeout=1) as response:
            return response.status == 200
    except OSError:
        return False

def model_status():
    exists = MODEL_PATH.is_file()
    return {"repository": MODEL_REPO, "file": str(MODEL_PATH), "downloaded": exists,
            "size_bytes": MODEL_PATH.stat().st_size if exists else 0,
            "server_running": local_ai_available()}

def download_model():
    """Download IQ3_M weights with resume support; explicitly user initiated."""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.is_file() and MODEL_PATH.stat().st_size > 1000000000:
        return "Model already exists: " + str(MODEL_PATH)
    part = MODEL_PATH.with_suffix(MODEL_PATH.suffix + ".part")
    offset = part.stat().st_size if part.exists() else 0
    headers = {"User-Agent": "ZervxStudio/6.2.0"}
    if offset:
        headers["Range"] = "bytes=" + str(offset) + "-"
    response = urllib.request.urlopen(urllib.request.Request(MODEL_URL, headers=headers), timeout=60)
    if offset and getattr(response, "status", 200) != 206:
        offset = 0
        part.unlink(missing_ok=True)
    size = response.headers.get("Content-Length", "")
    total = int(size) + offset if size.isdigit() else 0
    if total and shutil.disk_usage(MODEL_DIR).free < total - offset + 300000000:
        response.close()
        raise RuntimeError("Not enough free disk space for the model download.")
    downloaded, last = offset, time.monotonic()
    try:
        with response, part.open("ab" if offset else "wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                downloaded += len(chunk)
                if time.monotonic() - last > 2:
                    if total:
                        print("\rQwen download: %.1f%% (%.2f / %.2f GB)" %
                              (100*downloaded/total, downloaded/1e9, total/1e9), end="", flush=True)
                    else:
                        print("\rQwen downloaded: %.2f GB" % (downloaded/1e9), end="", flush=True)
                    last = time.monotonic()
    except Exception:
        print("\nDownload interrupted. Run /model-download again to resume.")
        raise
    print()
    if part.stat().st_size < 1000000000:
        raise RuntimeError("Downloaded file is unexpectedly small; partial file retained.")
    part.replace(MODEL_PATH)
    return "Qwen model downloaded: " + str(MODEL_PATH)

def start_local_model():
    global _PROCESS
    if not MODEL_PATH.is_file():
        raise RuntimeError("Model missing. Run /model-download first.")
    if local_ai_available():
        return "Qwen is already running at " + SERVER_URL
    exe = shutil.which(SERVER_EXE)
    if not exe:
        raise RuntimeError("llama-server not found. Install llama.cpp and ensure it is on PATH.")
    kwargs = {"stdout":subprocess.DEVNULL, "stderr":subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    _PROCESS = subprocess.Popen([exe, "--model", str(MODEL_PATH), "--host", "127.0.0.1",
                                 "--port", "8080", "--ctx-size", "8192"], **kwargs)
    for _ in range(60):
        if local_ai_available():
            return "Qwen ready at " + SERVER_URL + ". No API key used."
        if _PROCESS.poll() is not None:
            raise RuntimeError("llama-server stopped; check RAM and llama.cpp.")
        time.sleep(1)
    raise RuntimeError("Qwen did not become ready; device may not have enough RAM.")

def stop_local_model():
    global _PROCESS
    if _PROCESS and _PROCESS.poll() is None:
        _PROCESS.terminate()
        try:
            _PROCESS.wait(timeout=8)
        except subprocess.TimeoutExpired:
            _PROCESS.kill()
        _PROCESS = None
        return "ZervxStudio-started Qwen server stopped."
    return "No Qwen server process was started by this ZervxStudio session."

def local_model_chat(prompt, history):
    messages = [{"role":"system","content":"You are ZervxStudio, a helpful coding assistant. Give accurate, clear answers."}]
    messages.extend(history[-10:])
    messages.append({"role":"user","content":prompt})
    body = json.dumps({"model":"qwen-local","messages":messages,"temperature":0.6,"max_tokens":2048}).encode("utf-8")
    request = urllib.request.Request(SERVER_URL + "/v1/chat/completions", data=body,
        method="POST", headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(request, timeout=240) as response:
        result = json.loads(response.read().decode("utf-8"))
    return str(result["choices"][0]["message"]["content"]).strip()
