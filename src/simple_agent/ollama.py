from __future__ import annotations

import json
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .contracts import Action, Message, ModelError

DEFAULT_MODEL = "qwen2.5-coder:3b"
ACTIONS = ("query", "clarify", "reply")
INVALID_RESPONSE = "Ollama returned an invalid action. Try rephrasing your question."
MAX_ACTION_LENGTH = 6000
MAX_RESPONSE_BYTES = 65536


def parse_action(raw: object) -> Action:
    if not isinstance(raw, str):
        raise ModelError(INVALID_RESPONSE)
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        raise ModelError(INVALID_RESPONSE) from None
    if not isinstance(data, dict) or data.keys() != {"action", "content"}:
        raise ModelError(INVALID_RESPONSE)
    kind, content = data["action"], data["content"]
    if not isinstance(content, str) or not 0 < len(content.strip()) <= MAX_ACTION_LENGTH:
        raise ModelError(INVALID_RESPONSE)
    if kind == "reply" or kind == "clarify" or kind == "query":
        return Action(kind, content.strip())
    raise ModelError(INVALID_RESPONSE)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        return


class Ollama:
    def __init__(
        self, model: str = DEFAULT_MODEL, port: int = 11434, *, timeout: float = 120
    ) -> None:
        self.model = model
        self.url = f"http://127.0.0.1:{port}/api/chat"
        self.timeout = timeout
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def respond(self, messages: list[Message]) -> Action:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1400},
            "format": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ACTIONS},
                    "content": {"type": "string"},
                },
                "required": ["action", "content"],
                "additionalProperties": False,
            },
        }
        request = Request(
            self.url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            if exc.code == 404:
                raise ModelError(
                    "The Ollama model is not installed. Run `ollama pull` with the configured tag."
                ) from None
            raise ModelError("Ollama could not complete this turn. Try again.") from None
        except (URLError, OSError, HTTPException):
            raise ModelError(
                "Ollama is unavailable or timed out. Check that it is running."
            ) from None

        if len(body) > MAX_RESPONSE_BYTES:
            raise ModelError(INVALID_RESPONSE)
        try:
            data = json.loads(body)
            content = data["message"]["content"]
        except (ValueError, KeyError, TypeError, RecursionError):
            raise ModelError(INVALID_RESPONSE) from None
        return parse_action(content)
