"""Run a private Ollama server that keeps model files inside PIKO/model/."""
import json
import os
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import config

_process = None


def is_up(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/version", timeout=2):
            return True
    except OSError:
        return False


def find_binary(cfg):
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    for c in (cfg.get("ollama_binary"), config.ROOT / "bin" / "ollama.exe",
              shutil.which("ollama"), local):
        if c and Path(c).is_file():
            return str(c)
    return None


def ensure_running(cfg):
    """Start the server if needed. Raises RuntimeError with a readable message."""
    global _process
    url = cfg["ollama_url"]
    if is_up(url):
        return
    if not cfg["manage_ollama"]:
        raise RuntimeError(f"No Ollama server at {url}. Start it, or enable 'manage Ollama' in Settings.")
    binary = find_binary(cfg)
    if not binary:
        raise RuntimeError("Ollama is not installed. Get it from https://ollama.com/download")
    parts = urllib.parse.urlparse(url)
    if parts.hostname not in ("127.0.0.1", "localhost"):
        raise RuntimeError("PIKO can only start a server on 127.0.0.1. Fix the address in Settings.")
    models = config.model_path(cfg)
    models.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, OLLAMA_MODELS=str(models),
               OLLAMA_HOST=f"{parts.hostname}:{parts.port or 11434}")
    _process = subprocess.Popen([binary, "serve"], env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(60):
        if is_up(url):
            return
        if _process.poll() is not None:
            break
        time.sleep(0.5)
    raise RuntimeError("PIKO's Ollama server did not start. Is the port already in use?")


def pull(cfg, progress=print):
    """Download the model into model_dir."""
    ensure_running(cfg)
    body = json.dumps({"model": cfg["local_model"], "stream": True}).encode()
    req = urllib.request.Request(cfg["ollama_url"].rstrip("/") + "/api/pull", body,
                                 {"Content-Type": "application/json"})
    last, ok = "", False
    with urllib.request.urlopen(req, timeout=600) as r:
        for line in r:
            item = json.loads(line)
            if item.get("error"):
                raise RuntimeError(item["error"])
            msg = item.get("status", "")
            if item.get("total"):
                msg += f" {100 * item.get('completed', 0) // item['total']}%"
            if msg != last:
                progress(msg)
                last = msg
            ok = ok or item.get("status") == "success"
    if not ok:
        raise RuntimeError("Download stopped before finishing. Run it again to resume.")


def stop():
    """Stop only the server PIKO started, including its model runner."""
    global _process
    if _process and _process.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(_process.pid), "/T", "/F"],
                           capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            _process.terminate()
    _process = None
