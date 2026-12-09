from __future__ import annotations

import os
from collections.abc import Callable

from dotenv import dotenv_values

from .agent import Agent, Turn
from .db import Pagila
from .ollama import DEFAULT_MODEL, Ollama


def _visible(text: str, *, multiline: bool = False) -> str:
    return "".join(
        char if char.isprintable() or (multiline and char == "\n") else ascii(char)[1:-1]
        for char in text
    )


def _cell(value: object) -> str:
    if value is None:
        return "NULL"
    text = _visible(str(value)).replace("|", r"\|")
    return '""' if text == "" else text


def render(turn: Turn) -> str:
    lines: list[str] = []
    if turn.sql is not None:
        label = "Attempted SQL" if turn.kind == "error" else "SQL"
        lines.extend((f"{label}:", _visible(turn.sql, multiline=True)))
    if turn.result is not None:
        result = turn.result
        lines.append(" | ".join(_cell(column) for column in result.columns))
        lines.extend(" | ".join(_cell(cell) for cell in row) for row in result.rows)
        if not result.rows:
            lines.append("No rows matched.")
        elif result.truncated:
            lines.append(f"Showing the first {len(result.rows)} rows (output truncated).")
        else:
            total = len(result.rows)
            lines.append(f"{total} {'row' if total == 1 else 'rows'}.")
    if turn.text:
        prefix = {"clarify": "Clarification: ", "error": "Error: "}.get(turn.kind, "")
        lines.append(prefix + _visible(turn.text, multiline=True))
    return "\n".join(lines)


def chat(
    agent: Agent, read: Callable[[str], str] = input, write: Callable[[str], None] = print
) -> None:
    write("Pagila SQL chat. Type /exit to quit.")
    while True:
        try:
            question = read("You> ").strip()
            if question.lower() in {"/exit", "/quit"}:
                break
            if question:
                write(render(agent.ask(question)))
        except EOFError:
            break
        except KeyboardInterrupt:
            break
    write("Goodbye.")


def _port(value: str, name: str) -> int:
    try:
        number = int(value)
    except ValueError:
        number = 0
    if not 1 <= number <= 65535:
        raise ValueError(f"{name} must be a port number from 1 to 65535.")
    return number


def main() -> int:
    settings = {**dotenv_values(".env"), **os.environ}
    try:
        model_port = _port(settings.get("OLLAMA_PORT") or "11434", "OLLAMA_PORT")
        db_port = _port(settings.get("PAGILA_PORT") or "5433", "PAGILA_PORT")
    except ValueError as error:
        print(f"Error: {error}")
        return 2
    model = Ollama(settings.get("OLLAMA_MODEL") or DEFAULT_MODEL, model_port)
    chat(Agent(model, Pagila(settings.get("PAGILA_READER_PASSWORD"), db_port)))
    return 0
