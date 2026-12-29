"""Chat backends: local Ollama, Groq, Gemini. Standard library only."""
import json
import urllib.error
import urllib.request

from . import config, ollama_server

CLOUD_URLS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
}


class LLMError(Exception):
    pass


def post_json(url, body, headers=None, timeout=600):
    req = urllib.request.Request(url, json.dumps(body).encode(), {
        "Content-Type": "application/json", "User-Agent": "PIKO/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:400]
        raise LLMError(f"HTTP {exc.code}: {detail}") from None
    except (OSError, ValueError) as exc:
        raise LLMError(f"Could not reach the model: {exc}") from None


def parse_args(raw):
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


class Ollama:
    name = "local"

    def __init__(self, cfg):
        self.cfg = cfg

    def chat(self, messages, tools=None):
        try:
            ollama_server.ensure_running(self.cfg)
        except RuntimeError as exc:
            raise LLMError(str(exc)) from None
        body = {"model": self.cfg["local_model"], "messages": messages, "stream": False,
                "think": bool(self.cfg["thinking"]), "keep_alive": self.cfg["keep_alive"],
                "options": {"num_ctx": int(self.cfg["context_size"]),
                            "temperature": float(self.cfg["temperature"])}}
        if tools:
            body["tools"] = tools
        msg = post_json(self.cfg["ollama_url"].rstrip("/") + "/api/chat", body).get("message", {})
        calls = [{"id": str(i), "name": c["function"]["name"],
                  "args": parse_args(c["function"].get("arguments"))}
                 for i, c in enumerate(msg.get("tool_calls") or [])]
        raw = {"role": "assistant", "content": msg.get("content", "")}
        if msg.get("tool_calls"):
            raw["tool_calls"] = msg["tool_calls"]
        return (msg.get("content") or "").strip(), calls, raw

    def tool_result(self, call, text):
        return {"role": "tool", "tool_name": call["name"], "content": text}

    def see(self, prompt, png_b64):
        return self.chat([{"role": "user", "content": prompt, "images": [png_b64]}])[0]


class Cloud:
    """Groq and Gemini both speak the OpenAI chat format."""

    def __init__(self, cfg, name):
        self.cfg, self.name = cfg, name

    def chat(self, messages, tools=None):
        key = config.api_key(self.cfg, self.name)
        if not key:
            raise LLMError(f"No {self.name} API key. Add it in Settings > Cloud keys.")
        body = {"model": self.cfg[f"{self.name}_model"], "messages": messages,
                "temperature": float(self.cfg["temperature"])}
        if tools:
            body["tools"] = tools
        data = post_json(CLOUD_URLS[self.name], body, {"Authorization": f"Bearer {key}"}, 120)
        try:
            msg = data["choices"][0]["message"]
        except (KeyError, IndexError):
            raise LLMError(f"Unexpected reply: {str(data)[:300]}") from None
        raw = {"role": "assistant", "content": msg.get("content") or ""}
        calls = []
        if msg.get("tool_calls"):
            # sent back unchanged: Gemini attaches signatures it needs to see again
            raw["tool_calls"] = msg["tool_calls"]
            for i, c in enumerate(msg["tool_calls"]):
                calls.append({"id": c.get("id") or str(i), "name": c["function"]["name"],
                              "args": parse_args(c["function"].get("arguments"))})
        return (msg.get("content") or "").strip(), calls, raw

    def tool_result(self, call, text):
        return {"role": "tool", "tool_call_id": call["id"], "content": text}

    def see(self, prompt, png_b64):
        return self.chat([{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{png_b64}"}}]}])[0]


def make(cfg, provider=None):
    provider = provider or cfg["provider"]
    return Ollama(cfg) if provider == "local" else Cloud(cfg, provider)
