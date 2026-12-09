import os
from decimal import Decimal

import psycopg
import pytest
from dotenv import dotenv_values

from simple_agent.contracts import QueryError
from simple_agent.db import DISPLAY_ROWS, Pagila
from simple_agent.schema import TABLES

pytestmark = pytest.mark.acceptance


@pytest.fixture(scope="module")
def reader() -> tuple[str, int]:
    if os.environ.get("PAGILA_ACCEPTANCE") != "1":
        pytest.skip("Set PAGILA_ACCEPTANCE=1 to run against seeded PostgreSQL.")
    settings = {**dotenv_values(".env"), **os.environ}
    password = settings.get("PAGILA_READER_PASSWORD")
    if not password:
        pytest.fail("Set PAGILA_READER_PASSWORD for acceptance tests.")
    return password, int(settings.get("PAGILA_PORT") or "5433")


def test_seed_and_exact_reader_grants(reader: tuple[str, int]) -> None:
    password, port = reader
    with psycopg.connect(
        host="127.0.0.1",
        port=port,
        user="pagila_reader",
        password=password,
        dbname="pagila",
        connect_timeout=3,
    ) as connection:
        assert connection.execute("SHOW transaction_read_only").fetchone() == ("on",)
        assert connection.execute("SELECT COUNT(*) FROM public.film").fetchone() == (1000,)
        assert connection.execute("SELECT COUNT(*) FROM public.payment").fetchone() == (51061,)
        grants = connection.execute(
            "SELECT table_name FROM information_schema.role_table_grants "
            "WHERE grantee = current_user AND table_schema = 'public' AND privilege_type = 'SELECT'"
        )
        assert {name for (name,) in grants} == TABLES
        with pytest.raises(psycopg.errors.InsufficientPrivilege), connection.transaction():
            connection.execute("SELECT * FROM public.actor")
        with pytest.raises(psycopg.errors.InsufficientPrivilege), connection.transaction():
            connection.execute("SELECT * FROM public.payment_p2025_01")
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction), connection.transaction():
            connection.execute("UPDATE public.film SET title = 'not allowed' WHERE false")
        connection.rollback()
        assert connection.execute("SELECT COUNT(*) FROM public.film").fetchone() == (1000,)
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege), connection.transaction():
            connection.execute("SET TRANSACTION READ WRITE")
            connection.execute("UPDATE public.film SET title = 'not allowed' WHERE false")


def test_result_metadata_empty_exact_cap_and_truncation(reader: tuple[str, int]) -> None:
    runner = Pagila(*reader)
    empty = runner.execute("SELECT title, film_id FROM film WHERE false")
    assert empty.columns == ("title", "film_id")
    assert empty.rows == ()
    assert not empty.truncated
    exact = runner.execute(f"SELECT film_id FROM film ORDER BY film_id DESC LIMIT {DISPLAY_ROWS}")
    limited = runner.execute("SELECT film_id FROM film ORDER BY film_id DESC")
    assert len(exact.rows) == DISPLAY_ROWS and not exact.truncated
    assert len(limited.rows) == DISPLAY_ROWS and limited.truncated
    assert limited.rows == exact.rows
    assert [row[0] for row in limited.rows] == list(range(1000, 900, -1))


def test_read_only_cte_joins_aggregation_and_window_rank(reader: tuple[str, int]) -> None:
    ranked = Pagila(*reader).execute(
        """
        WITH totals AS (
            SELECT c.name, SUM(p.amount) AS revenue
            FROM payment p
            JOIN rental r USING (rental_id)
            JOIN inventory i USING (inventory_id)
            JOIN film_category fc USING (film_id)
            JOIN category c USING (category_id)
            WHERE p.payment_date >= DATE '2025-01-01' AND p.payment_date < DATE '2026-01-01'
              AND i.store_id = 2
            GROUP BY c.name
        )
        SELECT name, revenue, RANK() OVER (ORDER BY revenue DESC) AS position
        FROM totals ORDER BY position, name LIMIT 3
        """
    )
    assert ranked.columns == ("name", "revenue", "position")
    assert ranked.rows == (
        ("Sports", Decimal("2099.30"), 1),
        ("Action", Decimal("2095.44"), 2),
        ("Children", Decimal("2025.30"), 3),
    )


def test_timeout_and_resolution_error_recover(reader: tuple[str, int]) -> None:
    short_timeout = Pagila(*reader, timeout_ms=100)
    with pytest.raises(QueryError, match="timed out") as timed_out:
        short_timeout.execute("SELECT count(*) FROM rental a CROSS JOIN rental b CROSS JOIN film c")
    assert timed_out.value.kind == "timeout"
    assert timed_out.value.executed
    runner = Pagila(*reader)
    with pytest.raises(QueryError, match="could not resolve a column") as unresolved:
        runner.execute("SELECT nonexistent FROM film")
    assert unresolved.value.kind == "repairable"
    assert "nonexistent" not in str(unresolved.value)
    assert short_timeout.execute("SELECT 1 AS ok").rows == ((1,),)
