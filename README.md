# Local SQL chat agent

Ask questions about the Pagila DVD rental database from your terminal. The agent runs one
validated read-only PostgreSQL query and shows the SQL, column names, and actual rows. Follow-up
questions use recent turns from the current session.

## Setup

You need [uv](https://docs.astral.sh/uv/), Python 3.11, Docker with Compose, and
[Ollama](https://ollama.com/) running locally. From the repository root:

```sh
uv sync --locked --all-groups
cp .env.example .env  # skip if you already have a .env
```

Set `PAGILA_OWNER_PASSWORD` and `PAGILA_READER_PASSWORD` in `.env` to distinct values. You can
generate a value with `openssl rand -hex 16`. The app uses only the reader password.

```sh
docker compose up --build --wait
ollama pull qwen2.5-coder:3b
make run
```

If Ollama is not already running, start the Ollama app or run `ollama serve` in another terminal.
PostgreSQL listens on `127.0.0.1:5433`, and the app calls Ollama on `127.0.0.1:11434`. Set
`PAGILA_PORT` if port 5433 is occupied; set `OLLAMA_PORT` or `OLLAMA_MODEL` to use another local
Ollama port or installed model.

Compose builds PostgreSQL 18 with pgvector, loads the core schema and data from checksum-verified
[Pagila v4.1.2](https://github.com/devrimgunduz/pagila/releases/tag/pagila-v4.1.2), and creates the
restricted reader. The seed's PostgreSQL License is included in the image at
`/opt/pagila/LICENSE.txt`. The health check queries a seeded table as the reader before `--wait`
reports success.

If the initial import fails, inspect `docker compose logs db` and fix the reported error. The
PostgreSQL entrypoint only runs initialization on an empty data directory. To retry with a
**disposable local database**, run `docker compose down -v` (deletes this Compose project's
database volume), then `docker compose up --build --wait`. Use `docker compose down` without `-v`
to stop PostgreSQL while keeping the seeded database.

## Example conversation

Excerpt (the app prints the full SQL and all 16 rows for each of these questions):

```text
You> Which film categories earned the most rental revenue in 2025?
SQL:
SELECT ... WHERE p.payment_date >= '2025-01-01' AND p.payment_date < '2026-01-01' ...
name | revenue
Children | 4185.43
Animation | 4140.60
...
You> What about store 2?
SQL:
SELECT ... WHERE ... AND s.store_id = 2 ...
name | revenue
Sports | 2099.30
Action | 2095.44
...
You> /exit
```

“Which films did best?” needs clarification: the answer can differ by rental count or revenue.

## Verify

```sh
make verify                    # offline checks; DB tests skip unless enabled
PAGILA_ACCEPTANCE=1 make verify # includes deterministic PostgreSQL acceptance tests
make evaluate                  # live model outputs compared with independent SQL
```

Run the last two commands with the database running; `make evaluate` also needs Ollama and the
configured model. It reports each prompt as an exact match or mismatch against reference rows
(including order and truncation where relevant), independently of the deterministic checks.

On 2026-12-09, `qwen2.5-coder:3b` (Ollama ID `f72c60cabf62`) matched all six cases against
PostgreSQL 18.7 and the pinned seed: the two revenue questions above, Action titles in alphabetical
order (first 100 rows plus a truncation notice), five ranked customers by 2025 rental count,
a greeting with no query, and an ambiguous film ranking with no query. This measures the
[fixed evaluation prompts](scripts/evaluate_ollama.py), not general model accuracy.

## Limits

- Results are capped at 100 displayed rows. Empty results, truncated results, and errors are
  reported separately.
- The database is a historical sample. Rental revenue is `payment.amount`; store filters for
  rental activity use the inventory's store, which can differ from a customer's home store.
- The SQL subset supports common joins, aggregates, date filters, window ranks, and non-recursive
  CTEs. It does not expose every table, function, or SQL feature.
- A query can be valid but answer a different question. Check the displayed SQL before relying on
  a result. Chat history is in memory only, and database result rows are not sent back to Ollama.
