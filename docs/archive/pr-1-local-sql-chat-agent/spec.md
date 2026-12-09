# Specification: Local SQL chat agent
(from intent.md id=30952F3E-94A5-4C82-A847-51BF693A637F)
Author: EP
Status: approved
date=2026-12-09 time=10:45:56 id=088FA65F-1E64-4396-A69B-3DB6D14E31B3

This specifies the user-visible behavior and acceptance checks for the [project intent](intent.md). The [architecture](architecture.md) describes how to deliver it.

## Requirements

1. **R1 — Terminal conversation.** Accept successive natural-language turns until the user exits. Handle ordinary chat without querying the database. Keep enough history in memory to resolve follow-ups like “What about store 2?”; a new session starts fresh.
2. **R2 — Reproducible sample data.** Set up a local PostgreSQL database from a pinned [Pagila release](https://github.com/devrimgunduz/pagila/releases/tag/pagila-v4.1.2). The queryable tables must support film categories, stores, customers, rentals, and payments. Document setup from an empty database.
3. **R3 — Local text-to-SQL.** Use Ollama with `qwen2.5-coder:3b` by default. Support filtering, multi-table joins, aggregation, sorting, and rankings across the exposed tables. Treat the sample’s historical records as historical; don’t silently substitute the latest date in the data for today. Ask for clarification when ambiguity would materially change the answer.
4. **R4 — Verifiable results.** Show the executed SQL and the returned column names and rows. Indicate explicitly when no rows match or when the output was truncated. An error is not an empty result, and neither may be replaced with plausible-looking data.
5. **R5 — Read-only execution.** Only run a single validated read-only query over the approved dataset. Reject writes and references outside the approved SQL subset. Use a reader login, a read-only transaction, a statement timeout, and a display cap of 100 rows.
6. **R6 — Clear recovery.** Explain missing model, unavailable database, rejected statement, and timeout without rendering credentials or raw connection details. Allow at most one regenerated query for an eligible syntax or name-resolution error. A failed turn leaves the user able to ask another question.

## Acceptance checks

- Start with a clean database, verify seeded rows through the reader login, and confirm the reader cannot mutate the data or read a non-granted table (R2, R5).
- Compare results from a fixed set of plain-language prompts against independently written SQL on the same seed. Cover a join, a grouped total, a ranked result, a historical date filter, and a follow-up that changes a filter. Compare rows or values, not SQL text (R1, R3, R4).
- Verify that ordinary chat and an ambiguous question do not trigger a database query, and that empty and truncated results are distinguishable (R1, R3, R4).
- Verify rejection of unsupported statements and database timeout handling. After a model or query error, verify the next chat turn still works (R5, R6).

## Concerns to verify

- A 3B model can produce valid SQL with the wrong join, metric, or date range. Syntax checks do not establish answer correctness; report live model results against the reference queries separately from pass/fail execution controls.
- Pagila is historical sample data. In this project, “rental revenue” means recorded `payment.amount`; questions about another interpretation need clarification. Tests use explicit dates within the pinned dataset.
