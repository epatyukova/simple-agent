import io
import json
from http.client import HTTPMessage
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest

from simple_agent.contracts import Action, ModelError
from simple_agent.ollama import DEFAULT_MODEL, Ollama, parse_action


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "```json\n{}\n```",
        "[]",
        '{"action":"write","content":"DROP TABLE film"}',
        '{"action":"query","content":null}',
        '{"action":"query","content":" \\t "}',
        '{"action":"query","content":"SELECT 1","extra":0}',
    ],
)
def test_invalid_action_is_rejected(raw: object) -> None:
    with pytest.raises(ModelError, match="invalid action"):
        parse_action(raw)


def test_ollama_structured_request(monkeypatch: pytest.MonkeyPatch) -> None:
    model = Ollama()

    def open_request(request: Request, *, timeout: float) -> io.BytesIO:
        assert request.full_url == "http://127.0.0.1:11434/api/chat"
        assert timeout > 0
        assert isinstance(request.data, bytes)
        body = json.loads(request.data)
        assert body["model"] == DEFAULT_MODEL
        assert body["stream"] is False
        assert body["format"]["required"] == ["action", "content"]
        assert body["messages"] == [{"role": "user", "content": "Hello"}]
        action = '{"action":"reply","content":" Hello! "}'
        return io.BytesIO(json.dumps({"message": {"content": action}}).encode())

    monkeypatch.setattr(model.opener, "open", open_request)
    assert model.respond([{"role": "user", "content": "Hello"}]) == Action("reply", "Hello!")


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (HTTPError("", 404, "raw detail", HTTPMessage(), None), "not installed"),
        (HTTPError("", 500, "raw detail", HTTPMessage(), None), "could not complete"),
        (URLError("raw detail"), "unavailable"),
    ],
)
def test_http_errors_are_sanitized(
    failure: OSError, message: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = Ollama()

    def open_request(request: Request, *, timeout: float) -> io.BytesIO:
        raise failure

    monkeypatch.setattr(model.opener, "open", open_request)
    with pytest.raises(ModelError, match=message) as caught:
        model.respond([])
    assert "raw detail" not in str(caught.value)
