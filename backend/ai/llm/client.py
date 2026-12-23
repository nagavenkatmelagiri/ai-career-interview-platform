"""Ollama client. Framework-independent: configuration is passed in by the caller."""
import httpx


class LLMError(Exception):
    """The LLM could not be reached or returned an unusable response."""


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout: float = 120.0, transport=None):
        self.model = model
        self._http = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)

    def generate(self, prompt: str, *, system: str | None = None, temperature: float = 0.0) -> str:
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {"temperature": temperature},
        }
        try:
            response = self._http.post("/api/chat", json=payload)
            response.raise_for_status()
            content = response.json()["message"]["content"].strip()
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise LLMError(f"Ollama request failed: {exc}") from exc
        if not content:
            raise LLMError("Ollama returned an empty response")
        return content
