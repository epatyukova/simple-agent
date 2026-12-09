# Simple Agent

## Commands
- Bootstrap dependencies and hooks: `make bootstrap` (healthy output: `uv sync` completes and the local hooks path is configured)
- Build: `uv sync --locked --all-groups` (this is an interpreted Python application; there is no separate compile step)
- Test: `make test`
- Lint: `make lint`
- Run: `make run`
- Standard verification: `make verify`
- Fast local checks: `make check-fast`
- Acceptance tests: `make acceptance`
- Integrity checks: `make integrity`
- Security/dependency audit: `make audit`
- Mutation testing: `make mutation`

The project uses `uv` and requires both `pyproject.toml` and `uv.lock`. When dependencies or tool configuration change, update `pyproject.toml`, run `uv lock`, then run `uv sync --locked --all-groups`. Never hand-edit `uv.lock`; use `uv lock --check` to verify it is current. The Makefile's `--locked --no-sync` commands intentionally run only against the already-synchronized locked environment.

## Conventions
- Python 3.11, `src/` layout, `uv` for dependency management, Ruff for formatting/linting, mypy for typing, and pytest for tests.
- Keep runtime dependencies in the project dependency list and tooling in a development dependency group. Register pytest markers such as `acceptance` in `pyproject.toml`.
- Keep application code under `src/simple_agent/`, tests under `tests/`, and repository checks under `scripts/`.
- `make format` may modify Python files; `make lint` is check-only. `make check-fast` is suitable for pre-commit, while `make verify` includes the full standard test, architecture, and hygiene suite.
- `make audit`, `make integrity`, `make approvals`, and `make mutation` are additional checks and are not included in `make verify` unless the workflow explicitly requires them.

## Branching
- Keep the default branch stable. Once the repository has an initial commit, start each independent change on a short-lived branch from the latest default branch. The initial repository bootstrap can go directly on the default branch.
- Use a descriptive, lowercase branch name with hyphens and a prefix such as `feat/`, `fix/`, `docs/`, or `chore/` (for example, `docs/branching-rules`).
- Stay on the current branch for follow-up work on the same change. Before switching branches, check `git status` and preserve unrelated uncommitted changes; use a separate worktree if needed.
- When submitting work for review, target the default branch unless the change depends on an unmerged branch. Run the relevant checks before requesting review, and do not force-push shared branches.

## Planning and decision history
- For changes that need planning, keep `intent.md` (why, scope, and success criteria), `spec.md` (requirements and acceptance criteria), and `plan.md` (implementation and verification) together in `docs/<change>/`. The initial project uses `docs/intent.md`, `docs/spec.md`, and `docs/plan.md`. Keep the docs current through review and record significant decisions, their rationale, alternatives considered, and trade-offs.
- After the implementation PR merges, open a docs-only follow-up from the default branch to archive the final merged versions together in `docs/archive/pr-<number>-<change>/`. Retire only that change’s active copies and clear `docs/ACTIVE` only if it still points to that change. Fix links affected by the move and keep `docs/architecture.md` as the current architecture reference.
- Add an entry to `docs/archive/README.md` with the change title, merge date, PR link, merge commit SHA, and a link to the archived docs. Treat each archive as a historical snapshot; record later decisions in a new change and link back to the decisions they supersede.

## Architecture
- `src/simple_agent/` contains the application; `tests/` contains offline and integration tests; `scripts/` contains repository integrity/security checks; `docs/` contains planning docs, decision history, and architecture notes.
- Keep the terminal, model integration, schema guidance, and database/query boundary separated as described in `docs/architecture.md`. Database execution remains read-only and model output is untrusted.
- Keep project metadata and tool configuration in `pyproject.toml`; keep resolved dependency versions in `uv.lock`.

## Verifying your work
Before reporting a task complete, run `uv lock --check`, `uv sync --locked --all-groups`, `make lint`, and `make test`; run `make verify` and the relevant acceptance/integrity/audit checks when the change affects them. Paste the command output or summarize any environment-only limitation precisely.
If a test fails, fix the code, not the test.

## Things AGENTS get wrong
- Do not run `uv run --no-sync` before `pyproject.toml`, `uv.lock`, and the synchronized environment exist.
- Do not bypass `--locked` or regenerate `uv.lock` as an incidental side effect of a check.
- For intent.md, spec.md, and plan.md see templates in .agents/skills/project_start/references/ Do not forget to include the header with the author, status, datetime, and record id.
