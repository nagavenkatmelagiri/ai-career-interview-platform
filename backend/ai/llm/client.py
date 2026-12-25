"""Ollama client. Framework-independent: configuration is passed in by the caller."""
import json

import httpx

# Ollama silently cuts prompts that do not fit, so ask for more than its default of 4096 tokens.
CONTEXT_TOKENS = 8192
MAX_OUTPUT_TOKENS = 1200


class LLMError(Exception):
    """The LLM could not be reached or returned an unusable response."""


class LLMUnavailable(LLMError):
    """The LLM could not be reached or did not answer in time. Asking again at once will not help."""


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout: float = 120.0, transport=None):
        self.model = model
        # trust_env=False: a proxy set for this computer must never receive resume text.
        self._http = httpx.Client(base_url=base_url, timeout=timeout, transport=transport, trust_env=False)

    def generate(self, prompt: str, *, system: str | None = None, temperature: float = 0.0) -> str:
        return self._chat(prompt, system, {"options": {"temperature": temperature}})

    def generate_json(
        self, prompt: str, *, system: str, schema: dict, temperature: float = 0.0, seed: int = 0
    ) -> dict:
        """Return an object that Ollama was told to shape like `schema`. Callers must still check it."""
        content = self._chat(prompt, system, {
            "format": schema,
            "options": {
                "temperature": temperature, "seed": seed,
                "num_ctx": CONTEXT_TOKENS, "num_predict": MAX_OUTPUT_TOKENS,
            },
        })
        try:
            value = json.loads(content)
        except ValueError as exc:
            raise LLMError("Ollama returned text that is not JSON") from exc
        if not isinstance(value, dict):
            raise LLMError("Ollama returned JSON that is not an object")
        return value

    def _chat(self, prompt: str, system: str | None, settings: dict) -> str:
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": prompt})
        payload = {"model": self.model, "messages": messages, "stream": False, "think": False, **settings}
        try:
            response = self._http.post("/api/chat", json=payload)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMUnavailable(f"Ollama request failed: {exc}") from exc
        try:
            content = response.json()["message"]["content"].strip()
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise LLMError(f"Ollama returned an unexpected response: {exc}") from exc
        if not content:
            raise LLMError("Ollama returned an empty response")
        return content
