# Implementation plan: Local SQL chat agent
from spec.md id=088FA65F-1E64-4396-A69B-3DB6D14E31B3
Author: EP
Status: approved
date=2026-12-09 time=10:46:45 id=C8BBE194-0561-46AD-94BA-6C459CEE0317

Status: Draft for review. Review the [intent](intent.md), [specification](spec.md), and [architecture](architecture.md) before starting implementation. Requirement IDs below refer to the specification.

## Order of work

1. **Seed PostgreSQL (R2, R5).** Add `compose.yaml`, `db/init/`, and `.env.example`. Use PostgreSQL 18 with pgvector. Pin [Pagila v4.1.2](https://github.com/devrimgunduz/pagila/releases/tag/pagila-v4.1.2) to commit `6ea53f812254c91a602f61c0ef62beca3fa676b1`, preserve its upstream license, and import the core schema before the data. Stop on import errors. Provision the restricted reader after import; verify that this login can read seeded tables. Document how to retry a failed initial import, since initialization scripts only run on a fresh PostgreSQL data directory.
2. **Build the terminal and Ollama loop (R1, R3, R6).** Add `pyproject.toml` and `src/simple_agent/{cli,agent,schema}.py`. Define and validate the structured Ollama actions, supply the curated Pagila schema, and keep bounded in-session history. Test the chat and clarification paths with a stub model first.
3. **Implement read-only execution (R4–R6).** Add `src/simple_agent/db.py` using `pglast` and `psycopg`. Check generated SQL, execute accepted queries with the reader login, bound query time and returned rows, and surface actionable errors. Connect the result renderer and add the single-repair path.
4. **Verify and document (R1–R6).** Add offline tests under `tests/`, integration tests against seeded PostgreSQL, and a repeatable Ollama evaluation using reference queries. Update `README.md` with setup, a sample conversation, evaluation commands, and known limitations.

## Proof

- **Offline:** test action routing, follow-up context, invalid Ollama responses, rejected SQL, and the repair limit. Check that rejected queries never call the database.
- **PostgreSQL:** verify a fresh import, grants and read-only behavior, empty results, the 100-row cap, timeout, and rollback after errors.
- **End to end:** compare model-driven results with independent SQL on the same seed. Include category revenue for 2025 and then filter by store 2 in a follow-up. Record the model tag, prompts, and correctness for each case. Report model accuracy separately from deterministic test results.

## Implementation risks

- The PostgreSQL image must include pgvector, even though vector search is out of scope. Verify schema and data import together before evaluating the model.
- The SQL allowlist is intentionally narrower than PostgreSQL. Verify the supported joins, aggregates, date filters, and read-only CTEs with both accepted and rejected cases before depending on model-generated queries.
- Python 3.11 and Docker Compose were present, and Ollama responded during planning. The default 3B model was not installed, and Docker daemon access could not be verified. Check both at implementation time.

Workflow reference: [Claude Academy’s AI-native SDLC playbook](https://academy.claude.com/courses/ai-native-sdlc-playbook).
