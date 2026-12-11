import json
import os
import threading
import urllib.error
import urllib.request

# Groq has an OpenAI-compatible API (https://console.groq.com/docs).
DEFAULT_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "llama-3.3-70b-versatile"

# The free plan has a small tokens-per-minute limit, so a few parallel calls at most.
# Runs waiting for a human do not hold a slot, because the limit is on model calls, not on runs.
_model_slots = threading.BoundedSemaphore(max(1, int(os.getenv("MAX_PARALLEL_MODEL_CALLS", "2"))))


class LLMError(Exception):
    """The language model could not be reached or gave an unusable answer."""


class GroqLLM:
    """Talks to the Groq API (https://groq.com). Needs GROQ_API_KEY."""

    def __init__(self, api_key: str | None = None, model: str | None = None,
                 base_url: str | None = None, timeout: float = 60):
        self.api_key = api_key or os.getenv("GROQ_API_KEY") or ""
        self.model = model or os.getenv("GROQ_MODEL") or DEFAULT_MODEL
        self.base_url = (base_url or os.getenv("GROQ_BASE_URL") or DEFAULT_URL).rstrip("/")
        self.timeout = timeout

    def _call(self, path: str, payload: dict | None = None, timeout: float | None = None) -> dict:
        if not self.api_key:
            raise LLMError("GROQ_API_KEY is not set. Create a free key at https://console.groq.com/keys "
                           "and put it in your settings.")
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(self.base_url + path, data=data, headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            # Groq sits behind Cloudflare, which can block Python's default user agent.
            "User-Agent": "AgentOS/1.0",
        })
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:300]
            if e.code == 401:
                raise LLMError("Groq rejected the API key (401). Check GROQ_API_KEY.")
            if e.code == 404:
                raise LLMError(f"Model '{self.model}' was not found on Groq. Check GROQ_MODEL.")
            if e.code == 429:
                raise LLMError("Groq rate limit reached (free plan). Wait a minute and try again.")
            err = LLMError(f"Groq returned an error ({e.code}): {detail}")
            err.status = e.code  # type: ignore[attr-defined]
            err.detail = detail  # type: ignore[attr-defined]
            raise err
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise LLMError(f"Cannot reach Groq at {self.base_url} ({e}).")
        except ValueError:
            raise LLMError("Groq sent an answer that could not be read.")

    def chat(self, messages: list[dict]) -> str:
        """Send the conversation and return the model's reply text (JSON mode)."""
        payload = {"model": self.model, "messages": messages, "temperature": 0.2,
                   "response_format": {"type": "json_object"}}
        with _model_slots:
            try:
                answer = self._call("/chat/completions", payload)
            except LLMError as e:
                # JSON mode fails with a 400 when the model cannot produce valid JSON.
                # Try once more without it: the engine can read JSON out of plain text.
                if getattr(e, "status", None) != 400 or "json" not in getattr(e, "detail", "").lower():
                    raise
                payload.pop("response_format")
                answer = self._call("/chat/completions", payload)
        try:
            text = answer["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            text = None
        if not isinstance(text, str) or not text.strip():
            raise LLMError("The model sent an empty answer.")
        return text

    def status(self) -> dict:
        """Used by the UI to show whether the model is ready."""
        try:
            models = [m.get("id", "") for m in self._call("/models", timeout=10).get("data", [])]
        except LLMError as e:
            return {"ok": False, "model": self.model, "error": str(e)}
        installed = self.model in models
        error = None if installed else f"Model '{self.model}' is not available on Groq. Check GROQ_MODEL."
        return {"ok": installed, "model": self.model, "models": models, "error": error}


def get_llm() -> GroqLLM:
    return GroqLLM()
