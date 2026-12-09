from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, TypedDict

ActionKind = Literal["reply", "clarify", "query"]
FailureKind = Literal["rejected", "unavailable", "timeout", "repairable", "execution"]


@dataclass(frozen=True)
class Action:
    action: ActionKind
    content: str


class Message(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


class ModelError(Exception):
    """A model failure with a safe, user-facing message."""


class QueryError(Exception):
    def __init__(self, kind: FailureKind, message: str, *, executed: bool = False) -> None:
        super().__init__(message)
        self.kind = kind
        self.executed = executed


@dataclass(frozen=True)
class QueryResult:
    columns: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]
    truncated: bool = False


class Model(Protocol):
    def respond(self, messages: list[Message]) -> Action: ...


class QueryRunner(Protocol):
    def execute(self, sql: str) -> QueryResult: ...
