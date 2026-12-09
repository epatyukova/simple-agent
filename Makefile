.PHONY: check-fast bootstrap format lint type test acceptance architecture hygiene audit security integrity verify approvals mutation workflow-validate workflow-preflight run evaluate

bootstrap:
	uv sync --locked --all-groups
	git config --local core.hooksPath .githooks

format:
	uv run --locked --no-sync ruff format src tests scripts

lint:
	uv run --locked --no-sync ruff format --check .
	uv run --locked --no-sync ruff check .

type:
	uv run --locked --no-sync mypy src tests scripts/evaluate_ollama.py

test:
	uv run --locked --no-sync pytest --cov --cov-report=term-missing

check-fast:
	uv run --locked --no-sync ruff format --check src tests scripts
	uv run --locked --no-sync ruff check src tests scripts
	uv run --locked --no-sync mypy src tests scripts/evaluate_ollama.py
	uv run --locked --no-sync pytest -q -m "not acceptance"

acceptance:
	uv run --locked --no-sync pytest -m acceptance

architecture:
	uv run --locked --no-sync lint-imports --no-cache

hygiene:
	uv run --locked --no-sync deptry .
	uv run --locked --no-sync vulture
	uv run --locked --no-sync python scripts/check_secrets.py

audit:
	uv run --locked --no-sync pip-audit --skip-editable

security:
	python3 scripts/check_secrets.py
	uv run --locked --no-sync pip-audit --skip-editable

integrity:
	uv lock --check
	python3 scripts/check_secrets.py
	python3 scripts/workflow/coordinator.py check-tests

verify: lint type test acceptance architecture hygiene

approvals:
	uv run --locked --no-sync python scripts/check_approvals.py

mutation:
	uv run --locked --no-sync mutmut run
	uv run --locked --no-sync python scripts/check_mutation_results.py

workflow-validate:
	python3 scripts/workflow/coordinator.py check-tests

workflow-preflight:
	python3 scripts/workflow/coordinator.py preflight

run:
	uv run --locked --no-sync python -m simple_agent

evaluate:
	uv run --locked --no-sync python scripts/evaluate_ollama.py

