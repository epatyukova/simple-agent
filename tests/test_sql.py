import psycopg
import pytest

from simple_agent.contracts import QueryError
from simple_agent.db import Pagila, validate_sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT f.title, c.name FROM public.film AS f JOIN film_category fc USING (film_id) "
        "JOIN category c USING (category_id) ORDER BY 1",
        "SELECT customer_id, sum(amount) total FROM payment "
        "WHERE payment_date >= DATE '2025-01-01' GROUP BY customer_id ORDER BY total DESC",
        "SELECT date_trunc('month', rental_date), count(*) FROM rental "
        "WHERE rental_date BETWEEN CURRENT_DATE - INTERVAL '1 year' AND CURRENT_DATE "
        "GROUP BY 1",
        "SELECT pg_catalog.round(AVG(amount), 2), extract(year FROM payment_date) FROM payment "
        "GROUP BY 2",
        "SELECT rank() OVER (PARTITION BY customer_id ORDER BY amount DESC) FROM payment",
        "WITH totals AS (SELECT sum(amount) AS r FROM payment), "
        "next AS (SELECT r FROM totals) SELECT r FROM next",
        "WITH x AS (SELECT film_id FROM film) SELECT * FROM "
        "(WITH x AS (SELECT * FROM x) SELECT * FROM x) t",
        "SELECT COALESCE(NULLIF(title, ''), 'untitled') FROM film WHERE rating IS NOT NULL",
        "SELECT film_id FROM film WHERE film_id IN (1, 2) UNION SELECT film_id FROM inventory",
        "SELECT title FROM film WHERE title ILIKE 'a%' AND length::int > 30",
        "SELECT title FROM film WHERE EXISTS (SELECT 1 FROM inventory i "
        "WHERE i.film_id = film.film_id); -- a trailing comment",
    ],
)
def test_supported_selects(sql: str) -> None:
    validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "SELECT",
        "SELECT 1\0; SELECT 2",
        "SELECT 1; SELECT 2",
        "UPDATE film SET title = 'changed'",
        "SELECT * INTO TEMPORARY target FROM film",
        "SELECT * FROM film FOR UPDATE",
        "SELECT * FROM (SELECT * FROM film FOR SHARE) f",
        "SELECT * FROM actor",
        "SELECT * FROM public.payment_p2025_01",
        "SELECT * FROM pg_catalog.pg_class",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM pagila.public.film",
        "SELECT * FROM pg_temp.film",
        "SELECT pg_sleep(1)",
        "SELECT * FROM unnest(ARRAY[1])",
        "SELECT public.round(1)",
        "SELECT 1::public.year",
        "SELECT 'pg_class'::regclass",
        "SELECT 1 OPERATOR(public.+) 2",
        "SELECT CURRENT_USER",
        "SELECT 1 ORDER BY 1 USING OPERATOR(public.<)",
        "SELECT 1 WHERE EXISTS (SELECT 1 FROM actor)",
        "SELECT 1" + " " * 6000,
        "WITH x AS (DELETE FROM rental RETURNING rental_id) SELECT * FROM x",
        "WITH RECURSIVE x AS (SELECT * FROM x) SELECT * FROM x",
        "WITH x AS (SELECT * FROM later), later AS (SELECT * FROM film) SELECT * FROM x",
        "WITH x AS (SELECT * FROM x) SELECT * FROM x",
        "WITH x AS (SELECT * FROM film), x AS (SELECT * FROM rental) SELECT * FROM x",
        "WITH x AS (SELECT * FROM film) SELECT * FROM public.x",
        "SELECT * FROM (WITH x AS (SELECT * FROM film) SELECT * FROM x) s JOIN x ON true",
        "SELECT 1 UNION SELECT 1 FROM actor",
        "SELECT rank() OVER (ORDER BY (SELECT 1 FROM actor)) FROM film",
    ],
)
def test_rejected_statements_do_not_connect(sql: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected_connection(**kwargs: object) -> None:
        pytest.fail("A rejected statement must not connect")

    monkeypatch.setattr(psycopg, "connect", unexpected_connection)
    with pytest.raises(QueryError, match="Query rejected") as caught:
        Pagila("unused").execute(sql)
    assert caught.value.kind == "rejected"


def test_unavailable_database_hides_connection_details(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(**kwargs: object) -> None:
        raise psycopg.OperationalError("raw connection details")

    monkeypatch.setattr(psycopg, "connect", unavailable)
    with pytest.raises(QueryError) as caught:
        Pagila("unused").execute("SELECT 1")
    assert caught.value.kind == "unavailable"
    assert "raw connection details" not in str(caught.value)
    assert not caught.value.executed
