# Intent: Local SQL chat agent

## What and why

Build a terminal agent that lets a user ask natural-language questions about a realistic relational database without writing SQL themselves. The agent should run the resulting query and show the SQL and actual rows, so the user can check how it arrived at the result.

## Constraints

- Run inference locally in Ollama with a model of about 3B parameters.
- Use a local PostgreSQL copy of the Pagila DVD-rental sample. Its related tables support questions that need joins, totals, rankings, and date filters.
- Keep the chat terminal-based, single-user, and read-only. Support follow-up questions within the current session.
- Ask for clarification when different interpretations would materially change the answer. Don’t present invented rows when a query fails or returns nothing.

## What success looks like

A user can ask “Which film categories earned the most rental revenue in 2025?” and then “What about store 2?” without restating the original question. Both turns show the SQL and matching database results.

A web UI, hosted inference, persistent chat history, and database writes are outside this version.

See the [requirements](spec.md), [architecture](architecture.md), and [implementation plan](plan.md).
