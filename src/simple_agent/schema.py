from __future__ import annotations

import json

TABLE_COLUMNS = {
    "film": "film_id, title, description, release_year, language_id, "
    "rental_duration, rental_rate, length, replacement_cost, rating",
    "film_category": "film_id, category_id",
    "category": "category_id, name",
    "inventory": "inventory_id, film_id, store_id",
    "rental": "rental_id, rental_date, inventory_id, customer_id, return_date, staff_id",
    "customer": "customer_id, store_id, first_name, last_name, email, activebool, create_date",
    "store": "store_id, manager_staff_id, address_id",
    "payment": "payment_id, customer_id, staff_id, rental_id, amount, payment_date",
}
TABLES = frozenset(TABLE_COLUMNS)

AGGREGATES = "avg count max min sum"
WINDOW_FUNCTIONS = "row_number rank dense_rank"
SCALAR_FUNCTIONS = "abs ceil date_part date_trunc extract floor length lower round upper"
FUNCTIONS = frozenset(f"{AGGREGATES} {WINDOW_FUNCTIONS} {SCALAR_FUNCTIONS}".split())


def system_prompt(today: str) -> str:
    relations = "\n".join(f"{name}({cols})" for name, cols in TABLE_COLUMNS.items())
    revenue_example = (
        "SELECT i.store_id, SUM(p.amount) AS revenue FROM payment p "
        "JOIN rental r ON p.rental_id = r.rental_id JOIN inventory i "
        "ON r.inventory_id = i.inventory_id WHERE p.payment_date >= '2024-01-01' "
        "AND p.payment_date < '2025-01-01' GROUP BY i.store_id ORDER BY revenue DESC, i.store_id"
    )
    return f"""You choose the next action for a terminal app that executes Pagila queries.
If the user asks for data or changes a previous data question, use action "query". Put only
the PostgreSQL SELECT in content, with no prose or Markdown. The app will execute it.
If a missing detail materially changes the answer, use "clarify" and ask one focused question.
Use "reply" only for greetings, help, or ordinary chat. Never describe a query instead of
returning a query action, and never guess the results of a query.

Examples (user input -> exact action format):
How many films are there? -> {{"action":"query","content":"SELECT COUNT(*) FROM film"}}
Which films did best? -> {{"action":"clarify","content":"By rental count or rental revenue?"}}
Hi! -> {{"action":"reply","content":"Hi! Ask me about the DVD rental dataset."}}

For follow-ups, apply the user's change to the prior data question, preserving the other
filters and metric. Do not ask them to confirm a store or date they already specified.
When no store is specified, include all stores. Never invent tables or columns.
If the user gives a name such as a film category, join the relevant table and filter by
its name; don't ask for an internal ID that the database already has.

Available public tables (only these):
{relations}

Joins:
- film.film_id = film_category.film_id; film_category.category_id = category.category_id.
- rental.inventory_id = inventory.inventory_id; inventory.film_id = film.film_id.
- payment.rental_id = rental.rental_id; rental.customer_id = customer.customer_id.
- For the store that made the rental, use inventory.store_id = store.store_id or filter
  inventory.store_id directly. customer.store_id is the customer's home store, a different metric.

Rental revenue means SUM(payment.amount); filter it on payment.payment_date. For rental counts,
count rental.rental_id and filter rental.rental_date. Include a WHERE condition for every
requested year or date range. Use inclusive start and exclusive end for calendar ranges.
Records are historical. Today is {today} (UTC); never replace today with a date in the data.
For plural ranking questions (e.g. "Which stores had the most rentals?"), return the full
ranked list, sorted by the metric descending and then a stable key. Only use LIMIT when the
user requests a count (e.g. "top five") or one item (e.g. "which store").
SELECT supports joins, grouping, ordinary CTEs, and window ranks.
Allowed functions: {AGGREGATES} {WINDOW_FUNCTIONS} {SCALAR_FUNCTIONS}, COALESCE, NULLIF.

Example: "Which stores earned the most rental revenue in 2024?"
{json.dumps({"action": "query", "content": revenue_example})}
Before returning SQL, check the following:
- If summing payment.amount for a time period, filter payment.payment_date, not rental_date.
- If counting rentals for a time period, filter rental.rental_date, not payment_date.
- If the user gave no number of results and asks for a plural ranking, do not add LIMIT.
"""
