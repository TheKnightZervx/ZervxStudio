"""OpenAI-compatible chat API adapter for ZervxStudio."""
import json
import urllib.error
import urllib.request


class AIError(Exception):
    """A readable error returned to the chat interface."""


class AIClient:
    """Small provider adapter for APIs using the chat-completions format."""

    def __init__(self, base_url, model, api_key, timeout=45):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def reply(self, messages):
        if not self.base_url.startswith(("https://", "http://")):
            raise AIError("The API URL must start with http:// or https://.")
        if not self.model or not self.api_key:
            raise AIError("Add a model name and API key in Settings.")
        url = self.base_url + "/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": (
                    "You are ZervxStudio, a helpful, capable AI assistant. "
                    "Reply in the language the user uses. Be clear, useful, and honest."
                )}
            ] + messages,
            "temperature": 0.7
        }
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.api_key,
                "User-Agent": "ZervxStudio-Mobile"
            },
            method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                detail = ""
            if exc.code in (401, 403):
                raise AIError("The API key was rejected. Check it in Settings.") from exc
            if exc.code == 429:
                raise AIError("The provider rate limit was reached. Try again later.") from exc
            raise AIError("Provider error (" + str(exc.code) + "): " + detail) from exc
        except urllib.error.URLError as exc:
            raise AIError("Can't reach the provider. Check your internet connection and API URL.") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise AIError("The provider returned an unreadable response.") from exc

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIError("The provider response format wasn't recognized.") from exc
        if isinstance(content, list):
            content = "\n".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        if not isinstance(content, str) or not content.strip():
            raise AIError("The provider returned an empty response.")
        return content.strip()
