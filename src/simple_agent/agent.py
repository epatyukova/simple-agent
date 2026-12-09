from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from .contracts import Action, Message, Model, ModelError, QueryError, QueryResult, QueryRunner
from .schema import system_prompt

MAX_QUESTION_LENGTH = 2000
HISTORY_TURNS = 4
HISTORY_CHARS = 10000


@dataclass(frozen=True)
class Turn:
    kind: Literal["reply", "clarify", "result", "error"]
    text: str = ""
    sql: str | None = None
    result: QueryResult | None = None


def action_message(action: Action) -> Message:
    return {
        "role": "assistant",
        "content": json.dumps({"action": action.action, "content": action.content}),
    }


class Agent:
    def __init__(self, model: Model, runner: QueryRunner) -> None:
        self.model = model
        self.runner = runner
        self.history: deque[tuple[Message, Message]] = deque(maxlen=HISTORY_TURNS)

    def ask(self, question: str) -> Turn:
        if not question.strip() or len(question) > MAX_QUESTION_LENGTH:
            return Turn("error", f"Enter a question of 1–{MAX_QUESTION_LENGTH} characters.")

        user: Message = {"role": "user", "content": question}
        messages = self._messages(user)
        try:
            action = self.model.respond(messages)
            if action.action == "query":
                try:
                    result = self.runner.execute(action.content)
                except QueryError as first:
                    if first.kind != "repairable":
                        return self._query_error(first, action.content)
                    repair: Message = {
                        "role": "user",
                        "content": (
                            f"PostgreSQL rejected the previous query: {first}. "
                            "Fix it once, keeping the original question and filters, or clarify."
                        ),
                    }
                    try:
                        action = self.model.respond([*messages, action_message(action), repair])
                    except ModelError as error:
                        return Turn("error", f"{first} The repair failed: {error}", action.content)
                    if action.action == "reply":
                        return Turn("error", f"{first} No replacement query was returned.")
                    if action.action == "clarify":
                        return self._conversation(user, action)
                    try:
                        result = self.runner.execute(action.content)
                    except QueryError as second:
                        return self._query_error(second, action.content)
                self.history.append((user, action_message(action)))
                return Turn("result", sql=action.content, result=result)
            return self._conversation(user, action)
        except ModelError as error:
            return Turn("error", str(error))

    def _conversation(self, user: Message, action: Action) -> Turn:
        self.history.append((user, action_message(action)))
        return Turn("clarify" if action.action == "clarify" else "reply", action.content)

    def _messages(self, user: Message) -> list[Message]:
        selected: list[tuple[Message, Message]] = []
        remaining = HISTORY_CHARS
        for pair in reversed(self.history):
            remaining -= sum(len(message["content"]) for message in pair)
            if remaining < 0:
                break
            selected.append(pair)
        prompt = system_prompt(datetime.now(UTC).date().isoformat())
        return [
            {"role": "system", "content": prompt},
            *(message for pair in reversed(selected) for message in pair),
            user,
        ]

    @staticmethod
    def _query_error(error: QueryError, sql: str) -> Turn:
        return Turn("error", str(error), sql if error.executed else None)
