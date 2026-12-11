
import io
import json
import urllib.error

import pytest

from backend.engine import llm as llm_module
from backend.engine.llm import LLMError, GroqLLM


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def reply(monkeypatch, body=None, error=None, seen=None):
    def fake_urlopen(request, timeout=None):
        if seen is not None:
            seen.append((
                request.full_url,
                json.loads(request.data) if request.data else None,
                request.headers
            ))
        if error:
            raise error
        return Response(json.dumps(body).encode())

    monkeypatch.setattr(
        llm_module.urllib.request,
        "urlopen",
        fake_urlopen
    )


def http_error(code, body=b"{}"):
    return urllib.error.HTTPError(
        "u", code, "err", {}, io.BytesIO(body)
    )


def test_defaults_and_env(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("GROQ_BASE_URL", raising=False)

    g = GroqLLM()

    assert (g.base_url, g.model, g.api_key) == (
        "https://api.groq.com/openai/v1",
        "openai/gpt-oss-120b",
        ""
    )

    monkeypatch.setenv("GROQ_API_KEY", "k1")
    monkeypatch.setenv("GROQ_MODEL", "other-model")
    monkeypatch.setenv("GROQ_BASE_URL", "http://box:1234/v1/")

    g = GroqLLM()

    assert (g.base_url, g.model, g.api_key) == (
        "http://box:1234/v1",
        "other-model",
        "k1"
    )


def test_chat_sends_json_mode_and_returns_text(monkeypatch):
    seen = []

    reply(
        monkeypatch,
        {"choices": [{"message": {"content": '{"action": "final"}'}}]},
        seen=seen
    )

    assert GroqLLM(
        "key", "m", "http://x:1/v1"
    ).chat([{"role": "user", "content": "hi"}]) == '{"action": "final"}'

    url, body, headers = seen[0]

    assert url == "http://x:1/v1/chat/completions"
    assert body["model"] == "m"
    assert body["response_format"] == {"type": "json_object"}
    assert headers["Authorization"] == "Bearer key"


def test_chat_errors_are_readable(monkeypatch):
    with pytest.raises(LLMError, match="GROQ_API_KEY is not set"):
        GroqLLM("", "m").chat([])

    reply(monkeypatch, error=urllib.error.URLError("refused"))

    with pytest.raises(LLMError, match="Cannot reach Groq"):
        GroqLLM("k", "m").chat([])

    reply(monkeypatch, error=http_error(401))

    with pytest.raises(LLMError, match="rejected the API key"):
        GroqLLM("k", "m").chat([])

    reply(monkeypatch, error=http_error(404))

    with pytest.raises(LLMError, match="Model 'm' was not found"):
        GroqLLM("k", "m").chat([])

    reply(monkeypatch, error=http_error(429))

    with pytest.raises(LLMError, match="rate limit"):
        GroqLLM("k", "m").chat([])

    reply(
        monkeypatch,
        {"choices": [{"message": {"content": "  "}}]}
    )

    with pytest.raises(LLMError, match="empty"):
        GroqLLM("k", "m").chat([])

    reply(monkeypatch, {"unexpected": True})

    with pytest.raises(LLMError, match="empty"):
        GroqLLM("k", "m").chat([])


def test_chat_retries_without_json_mode_when_json_fails(monkeypatch):
    sent = []

    def fake_urlopen(request, timeout=None):
        body = json.loads(request.data)
        sent.append(body)

        if "response_format" in body:
            raise http_error(
                400,
                b'{"error":{"code":"json_validate_failed"}}'
            )

        return Response(
            json.dumps({
                "choices": [
                    {"message": {"content": "plain text answer"}}
                ]
            }).encode()
        )

    monkeypatch.setattr(
        llm_module.urllib.request,
        "urlopen",
        fake_urlopen
    )

    assert GroqLLM("k", "m").chat(
        [{"role": "user", "content": "hi"}]
    ) == "plain text answer"

    assert len(sent) == 2
    assert "response_format" not in sent[1]


def test_status(monkeypatch):
    reply(
        monkeypatch,
        {
            "data": [
                {"id": "openai/gpt-oss-120b"},
                {"id": "openai/gpt-oss-20b"}
            ]
        }
    )

    ok = GroqLLM("k", "openai/gpt-oss-120b").status()

    assert ok["ok"] is True
    assert ok["error"] is None
    assert "openai/gpt-oss-20b" in ok["models"]

    missing = GroqLLM("k", "mistral").status()

    assert missing["ok"] is False
    assert "GROQ_MODEL" in missing["error"]

    reply(monkeypatch, error=urllib.error.URLError("refused"))

    down = GroqLLM("k", "m").status()

    assert down["ok"] is False
    assert "Cannot reach Groq" in down["error"]

    nokey = GroqLLM("", "m").status()

    assert nokey["ok"] is False
    assert "GROQ_API_KEY" in nokey["error"]
