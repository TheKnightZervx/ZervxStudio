"""OpenAI-compatible chat engine with controlled local tool calling."""
import json
import urllib.error
import urllib.request


class AIError(Exception):
    """Readable provider or agent error."""


class AIClient:
    def __init__(self, base_url, model, api_key, timeout=60):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def _request(self, messages, tools):
        payload = {"model": self.model, "messages": messages, "temperature": 0.7}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        request = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + self.api_key,
                     "User-Agent": "ZervxStudio-Python"},
            method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            if exc.code in (401, 403):
                raise AIError("API key rejected. Check ZERVX_API_KEY.") from exc
            if exc.code == 429:
                raise AIError("Provider rate limit reached. Try later.") from exc
            raise AIError("Provider error (" + str(exc.code) + "): " + detail) from exc
        except urllib.error.URLError as exc:
            raise AIError("Cannot reach provider. Check internet and API URL.") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise AIError("Provider returned invalid JSON.") from exc

    def reply(self, history, toolkit=None):
        if not self.base_url.startswith(("https://", "http://")):
            raise AIError("API URL must start with http:// or https://.")
        if not self.model or not self.api_key:
            raise AIError("Configure a model and API key first.")
        system = {"role": "system", "content": (
            "You are ZervxStudio, a capable and honest AI assistant. "
            "Reply in the user's language, including Arabic. Use local tools when helpful. "
            "Explain actions and never claim success unless a tool confirms it. "
            "Ask when an action is ambiguous. Never request or expose secrets."
        )}
        messages = [system] + list(history)
        tool_specs = toolkit.describe_tools() if toolkit else []
        for _ in range(6):
            data = self._request(messages, tool_specs)
            try:
                message = data["choices"][0]["message"]
            except (KeyError, IndexError, TypeError) as exc:
                raise AIError("Provider response format was not recognized.") from exc
            calls = message.get("tool_calls") or []
            if not calls:
                content = message.get("content")
                if isinstance(content, list):
                    content = "\n".join(p.get("text", "") for p in content if isinstance(p, dict))
                if not isinstance(content, str) or not content.strip():
                    raise AIError("Provider returned an empty response.")
                return content.strip()
            messages.append(message)
            for call in calls:
                function = call.get("function", {})
                try:
                    arguments = json.loads(function.get("arguments") or "{}")
                    result = toolkit.execute(function.get("name", ""), arguments) if toolkit else {
                        "error": "Tools unavailable."}
                except (TypeError, ValueError):
                    result = {"error": "Tool arguments were invalid JSON."}
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "content": json.dumps(result, ensure_ascii=False)
                })
        raise AIError("Tool-call limit reached. Try a simpler request.")
