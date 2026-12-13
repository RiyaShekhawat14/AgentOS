import json
import os
import threading
import time
import urllib.error
import urllib.request

# Groq has an OpenAI-compatible API (https://console.groq.com/docs).
DEFAULT_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "openai/gpt-oss-120b"
# Used once when the main model is busy (rate limit) or Groq has a server problem.
# Groq counts its limits per model, so another free model usually still has room. Set it empty to turn this off.
DEFAULT_FALLBACK_MODEL = "openai/gpt-oss-20b"

# The free plan has a small tokens-per-minute limit, so a few parallel calls at most.
# Runs waiting for a human do not hold a slot, because the limit is on model calls, not on runs.
_model_slots = threading.BoundedSemaphore(max(1, int(os.getenv("MAX_PARALLEL_MODEL_CALLS", "2"))))


MAX_RATE_LIMIT_WAIT = 30  # seconds a run may wait for Groq's per-minute limit

EMPTY_REPLY_REMINDER = ("Your last reply was empty. Reply now with ONE JSON object: a tool call "
                        '{"action": "tool", "thought": "...", "tool": "<name>", "args": {...}} '
                        'or the final answer {"action": "final", "answer": "..."}.')


class LLMError(Exception):
    """The language model could not be reached or gave an unusable answer."""


class GroqLLM:
    """Talks to the Groq API (https://groq.com). Needs GROQ_API_KEY."""

    def __init__(self, api_key: str | None = None, model: str | None = None,
                 base_url: str | None = None, timeout: float = 60):
        self.api_key = api_key or os.getenv("GROQ_API_KEY") or ""
        self.model = model or os.getenv("GROQ_MODEL") or DEFAULT_MODEL
        self.fallback_model = os.getenv("GROQ_FALLBACK_MODEL", DEFAULT_FALLBACK_MODEL).strip()
        self.base_url = (base_url or os.getenv("GROQ_BASE_URL") or DEFAULT_URL).rstrip("/")
        self.timeout = timeout

    def _call(self, path: str, payload: dict | None = None, timeout: float | None = None) -> dict:
        try:
            return self._call_once(path, payload, timeout)
        except LLMError as e:
            # The free plan allows about 8000 tokens a minute, which one run can use up.
            # When Groq says the limit frees up soon, wait for it once instead of failing the run.
            wait = getattr(e, "retry_after", None)
            if wait is None or wait > MAX_RATE_LIMIT_WAIT:
                raise
            time.sleep(wait + 0.5)
            return self._call_once(path, payload, timeout)

    def _call_once(self, path: str, payload: dict | None = None, timeout: float | None = None) -> dict:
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
            full = e.read().decode("utf-8", errors="replace")[:20000]
            detail = full[:300]
            if e.code == 401:
                raise LLMError("Groq rejected the API key (401). Check GROQ_API_KEY.")
            if e.code == 404:
                model = (payload or {}).get("model", self.model)
                raise LLMError(f"Model '{model}' was not found on Groq. Check GROQ_MODEL.")
            if e.code == 429:
                err = LLMError("Groq rate limit reached (free plan). Wait a minute and try again.")
                err.temporary = True  # type: ignore[attr-defined]
                try:
                    err.retry_after = float(e.headers.get("retry-after"))  # type: ignore[attr-defined]
                except (TypeError, ValueError):
                    pass
                raise err
            err = LLMError(f"Groq returned an error ({e.code}): {detail}")
            err.status = e.code  # type: ignore[attr-defined]
            err.detail = full  # type: ignore[attr-defined]
            err.temporary = e.code >= 500  # type: ignore[attr-defined]
            raise err
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            err = LLMError(f"Cannot reach Groq at {self.base_url} ({e}).")
            err.temporary = True  # type: ignore[attr-defined]
            raise err
        except ValueError:
            raise LLMError("Groq sent an answer that could not be read.")

    def chat(self, messages: list[dict]) -> str:
        """Send the conversation and return the model's reply text (JSON mode)."""
        text = self._reply_or_fallback(messages)
        if text is None:
            # A rare empty reply (gpt-oss): ask once more before giving up.
            text = self._reply_or_fallback(messages + [{"role": "user", "content": EMPTY_REPLY_REMINDER}])
        if text is None:
            raise LLMError("The model sent an empty answer.")
        return text

    def _reply_or_fallback(self, messages: list[dict]) -> str | None:
        """Ask the main model; if it is busy or Groq has a server problem, ask the fallback model once."""
        try:
            return self._reply(messages, self.model)
        except LLMError as e:
            if not getattr(e, "temporary", False) or not self.fallback_model or self.fallback_model == self.model:
                raise
            try:
                return self._reply(messages, self.fallback_model)
            except LLMError:
                raise e from None  # the main model's error says more to the user

    def _reply(self, messages: list[dict], model: str) -> str | None:
        """One request. The reply text, or None when the model wrote nothing usable."""
        payload = {"model": model, "messages": messages, "temperature": 0.2,
                   "response_format": {"type": "json_object"}}
        if model.startswith("openai/gpt-oss"):
            # In JSON mode gpt-oss tends to write a final answer at once, even when its own
            # reasoning says to call a tool first. In plain text it follows the protocol.
            payload.pop("response_format")
        with _model_slots:
            try:
                answer = self._call("/chat/completions", payload)
            except LLMError as e:
                action = _native_tool_call(e)
                if action is not None:
                    return action
                # JSON mode fails with a 400 when the model cannot produce valid JSON.
                # Try once more without it: the engine can read JSON out of plain text.
                if (getattr(e, "status", None) != 400 or "response_format" not in payload
                        or "json" not in getattr(e, "detail", "").lower()):
                    raise
                payload.pop("response_format")
                try:
                    answer = self._call("/chat/completions", payload)
                except LLMError as e2:
                    action = _native_tool_call(e2)
                    if action is None:
                        raise
                    return action
        try:
            message = answer["choices"][0]["message"]
            text = message.get("content")
        except (KeyError, IndexError, TypeError, AttributeError):
            message, text = {}, None
        if not isinstance(text, str) or not text.strip():
            # gpt-oss models sometimes write the JSON reply in their reasoning and leave the answer empty.
            text = _last_json_object(message.get("reasoning") if isinstance(message, dict) else None)
        return text if isinstance(text, str) and text.strip() else None

    def status(self) -> dict:
        """Used by the UI to show whether the model is ready."""
        try:
            models = [m.get("id", "") for m in self._call("/models", timeout=10).get("data", [])]
        except LLMError as e:
            return {"ok": False, "model": self.model, "error": str(e)}
        installed = self.model in models
        error = None if installed else f"Model '{self.model}' is not available on Groq. Check GROQ_MODEL."
        return {"ok": installed, "model": self.model, "models": models, "error": error}


def _native_tool_call(error: LLMError) -> str | None:
    """Use what the model wrote when Groq refused its answer with a 400.

    gpt-oss models are trained to call functions, and sometimes do so instead of writing the
    JSON reply (tool_use_failed). Turn that call into the engine's own tool action; the guard
    still checks the tool name. Other refused text (output_parse_failed) is handed back as it
    is, so the engine can ask the model again for the right format."""
    if getattr(error, "status", None) != 400:
        return None
    try:
        generated = json.loads(getattr(error, "detail", "") or "{}").get("error", {}).get("failed_generation")
    except (ValueError, AttributeError):
        return None
    if not isinstance(generated, str) or not generated.strip():
        return None
    try:
        call = json.loads(generated)
    except ValueError:
        return generated.strip()
    if not isinstance(call, dict) or not isinstance(call.get("name"), str):
        return generated.strip()
    args = call.get("arguments")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {}
    if not isinstance(args, dict):
        args = {}
    if isinstance(args.get("args"), dict) and ("action" in args or "tool" in args):
        args = args["args"]  # the model wrapped its whole JSON reply in the call
    return json.dumps({"action": "tool", "thought": "", "tool": call["name"], "args": args})


def _last_json_object(text) -> str | None:
    """The reply hidden in the model's reasoning: its first tool call if it planned one (the next
    step), otherwise the last JSON object that looks like a reply (has 'action' or 'plan')."""
    if not isinstance(text, str):
        return None
    decoder, found = json.JSONDecoder(), []
    for i, ch in enumerate(text):
        if ch != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text, i)
        except ValueError:
            continue
        if isinstance(value, dict) and ("action" in value or "plan" in value):
            found.append(value)
    tools = [v for v in found if v.get("action") == "tool"]
    pick = tools[0] if tools else (found[-1] if found else None)
    return json.dumps(pick) if pick is not None else None


def get_llm() -> GroqLLM:
    return GroqLLM()
