# Architecture: Local SQL chat agent

Design for the first version. See the [specification](spec.md) for behavior and the [plan](plan.md) for work order.

## Components and boundaries

- **Terminal app — `src/simple_agent/cli.py`.** Reads turns and renders replies, executed SQL, and result rows. It receives data and status from the agent; it does not execute SQL.
- **Conversation — `src/simple_agent/agent.py`.** Keeps a bounded recent-turn history and routes validated actions to chat, clarification, or query execution. Credentials and raw result rows are not sent to Ollama.
- **Local model adapter — `src/simple_agent/ollama.py`.** Requests a structured action from Ollama’s loopback chat API, validates its JSON, and translates transport or model failures into user-facing errors. The model and query interfaces are in `src/simple_agent/contracts.py`.
- **Schema guide — `src/simple_agent/schema.py`.** Defines the relations, columns, join paths, and metric meanings that the model sees. The initial relation allowlist is `film`, `film_category`, `category`, `inventory`, `rental`, `customer`, `store`, and `payment`. Use the same relation list for SQL validation and test that it agrees with the database grants. Expose partitioned `payment` through its parent table; no need to expose individual partitions.
- **Query boundary — `src/simple_agent/db.py`.** Takes model SQL as untrusted input. Uses `pglast` to require one `SELECT` and checks nested statements, scoped CTE references, schema/table names, and function calls. Ordinary read-only CTEs are supported; writes, row locking, `SELECT INTO`, unapproved functions, and non-dataset relations are outside the subset. A rejected statement never reaches PostgreSQL.
- **PostgreSQL — `compose.yaml` and `db/init/`.** PostgreSQL 18 with pgvector, required by the core [Pagila seed](https://github.com/devrimgunduz/pagila/releases/tag/pagila-v4.1.2). Bind the service to loopback. Provision the dataset with a separate owner; the app can connect only as the non-owner reader with explicit table grants. Use a fixed search path and a read-only transaction with a statement timeout on each execution.

## Request flow

1. The terminal passes a user turn to the agent. Ollama returns one structured action: `reply`, `clarify`, or `query`. Validate the JSON before acting.
2. `reply` and `clarify` go directly to the terminal. For `query`, parse and check the SQL before opening a query transaction.
3. Execute accepted SQL through `psycopg`. Fetch up to 101 rows with a server-side cursor to detect truncation without rewriting the model’s ordering; display at most 100. End the transaction on success or error.
4. If PostgreSQL returns an eligible syntax or name-resolution error, send a sanitized description to Ollama once and validate the replacement from scratch. Do not retry policy rejects, timeouts, or missing services.
5. Render the executed SQL alongside rows taken directly from the database response. Carry forward the user’s question and relevant query context for follow-ups. No second model call is needed to paraphrase database results.

## Design choices

- **SQL validation plus database permissions.** Validation controls the expressions and relations the agent offers. PostgreSQL independently limits what the connection can do.
- **Curated schema for a small model.** Include the paths `film → film_category → category`, `rental → inventory → film`, and `payment → rental`, plus the store and customer joins. Don’t expose the entire catalog in the prompt.
- **One local process and two local services.** Docker Compose manages PostgreSQL; Ollama stays on the host. A terminal process can call both over loopback. This version does not require an agent framework, web server, or telemetry service.
