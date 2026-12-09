#!/usr/bin/env python3
"""Compare the local model's executed results with independent Pagila queries."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

import psycopg
from dotenv import dotenv_values

from simple_agent.agent import Agent, Turn
from simple_agent.cli import render
from simple_agent.contracts import QueryResult
from simple_agent.db import DISPLAY_ROWS, Pagila
from simple_agent.ollama import DEFAULT_MODEL, Ollama

CATEGORY_TOTALS = """
    SELECT c.name, sum(p.amount)
    FROM public.category c
    JOIN public.film_category fc ON fc.category_id = c.category_id
    JOIN public.inventory i ON i.film_id = fc.film_id
    JOIN public.rental r ON r.inventory_id = i.inventory_id
    JOIN public.payment p ON p.rental_id = r.rental_id
    WHERE p.payment_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00'
      AND p.payment_date < TIMESTAMPTZ '2026-01-01 00:00:00+00'
    {filter}
    GROUP BY c.category_id, c.name
    ORDER BY sum(p.amount) DESC, c.name
"""


@dataclass(frozen=True)
class Case:
    prompt: str
    kind: Literal["result", "reply", "clarify"]
    reference: str = ""


SESSIONS = (
    (
        Case(
            "Which film categories earned the most rental revenue in 2025?",
            "result",
            CATEGORY_TOTALS.format(filter=""),
        ),
        Case("What about store 2?", "result", CATEGORY_TOTALS.format(filter="AND i.store_id = 2")),
    ),
    (
        Case(
            "List the film titles in the Action category, alphabetically (titles only).",
            "result",
            """
            SELECT title FROM public.film
            WHERE film_id IN (
                SELECT film_id FROM public.film_category
                WHERE category_id = (SELECT category_id FROM public.category WHERE name = 'Action')
            )
            ORDER BY title
            """,
        ),
    ),
    (
        Case(
            "For 2025, list the IDs and rental counts of the five customers with the most rentals. "
            "Order by rental count descending, breaking ties by customer ID ascending.",
            "result",
            """
            SELECT customer_id, COUNT(*)
            FROM public.rental
            WHERE EXTRACT(YEAR FROM rental_date AT TIME ZONE 'UTC') = 2025
            GROUP BY customer_id ORDER BY COUNT(*) DESC, customer_id LIMIT 5
            """,
        ),
    ),
    (
        Case("Hello!", "reply"),
        Case("Which films did best?", "clarify"),
    ),
)


class CountingRunner:
    def __init__(self, pagila: Pagila) -> None:
        self.pagila = pagila
        self.calls = 0

    def execute(self, sql: str) -> QueryResult:
        self.calls += 1
        return self.pagila.execute(sql)


def main() -> int:
    settings = {**dotenv_values(".env"), **os.environ}
    password = settings.get("PAGILA_READER_PASSWORD")
    if not password:
        print("Set PAGILA_READER_PASSWORD before running the live evaluation.")
        return 2
    try:
        port = int(settings.get("PAGILA_PORT") or "5433")
        ollama_port = int(settings.get("OLLAMA_PORT") or "11434")
        if not (1 <= port <= 65535 and 1 <= ollama_port <= 65535):
            raise ValueError
    except ValueError:
        print("PAGILA_PORT and OLLAMA_PORT must be valid port numbers.")
        return 2
    model = Ollama(settings.get("OLLAMA_MODEL") or DEFAULT_MODEL, ollama_port)
    runner = CountingRunner(Pagila(password, port))
    print(f"Model: {model.model}")
    passed = total = 0
    try:
        with psycopg.connect(
            host="127.0.0.1",
            port=port,
            dbname="pagila",
            user="pagila_reader",
            password=password,
            connect_timeout=3,
        ) as reference:
            for session in SESSIONS:
                agent = Agent(model, runner)
                for case in session:
                    total += 1
                    calls = runner.calls
                    expected = (
                        tuple(reference.execute(case.reference).fetchall())
                        if case.reference
                        else ()
                    )
                    turn = agent.ask(case.prompt)
                    if case.kind == "result":
                        matched = (
                            turn.result is not None
                            and turn.result.rows == expected[:DISPLAY_ROWS]
                            and turn.result.truncated == (len(expected) > DISPLAY_ROWS)
                            and runner.calls > calls
                        )
                    else:
                        matched = turn.kind == case.kind and runner.calls == calls
                    passed += matched
                    print(f"{'PASS' if matched else 'FAIL'}: {case.prompt}", flush=True)
                    if not matched:
                        print(render(Turn(turn.kind, turn.text, turn.sql)), flush=True)
                        if case.reference:
                            actual = turn.result.rows if turn.result else ()
                            print(f"  Reference has {len(expected)} rows; displayed {len(actual)}.")
                            print(f"  Expected first three: {expected[:3]!r}")
                            print(f"  Actual first three:   {actual[:3]!r}", flush=True)
    except psycopg.Error:
        print("The reference queries could not run. Check the local Pagila database.")
        return 2
    print(f"Model evaluation: {passed}/{total} matched.")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
