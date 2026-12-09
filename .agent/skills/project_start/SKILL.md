---
name: project-start
description: Use when the user wants to start, scope, plan, or bootstrap a software project, feature, repo, or prototype, or turn a rough idea into a buildable plan.
---

# Project Start

Draft each artifact in full and invite corrections. Get human approval after **intent**, **spec and architecture**, and **plan**, in that order, before tests or code. Keep status in draft until approved; approval stamps are human-owned.

Keep artifacts under `docs/` (or `docs/<change>/` if the repo uses change folders). State the source of truth for each artifact; default to the repo. Link any external record by ID instead of duplicating it. If the record is authoritative, sync the Markdown copy via MCP or link back to its commit SHA from the record.

## Workflow
1. **Orient.** Check the repo, existing planning docs and `AGENTS.md`, project metadata and lockfile, and build/test commands. For greenfield work, ask about the preferred stack or propose one.
2. **Intent — `intent.md`.** Let the user describe the problem in their own words, then ask a few questions at a time: who is affected, what better looks like and how to measure it, what's out of scope, and what constraints apply (privacy, auth, performance, deadlines, existing systems, policies). Once concrete, draft in the user's terms using [the intent template](references/intent_template.md). Record open questions.
3. **Spec — `spec.md` + `architecture.md`.** Use [the spec template](references/spec_template.md) for functional and non-functional requirements, design (components, data, interfaces), and answers to intent questions or items carried forward. Apply relevant brand, security, compliance, and UX guidance. Review **Concerns** first: resolve risks, ambiguities, and conflicting constraints or assign an owner. For UI work, suggest a mock or screenshot as the acceptance reference.
4. **Plan — `plan.md`.** Inspect the codebase without edits (use plan mode if available), then draft with [the plan template](references/plan_template.md). Name the files, work order, risks and likely regressions, rejected alternatives, and exact checks with measurable pass criteria per task. Make it implementable without the chat, then get explicit approval.
5. **Set up repository files and verification.** Before application code, create a root `.gitignore` if missing, or extend the existing one without replacing its rules. Ignore stack-specific local dependencies, caches, build and test output, and local secret files such as `.env` and `.env.*`. Keep sanitized templates such as `.env.example` and dependency lockfiles trackable. Verify representative paths with `git check-ignore`.

   Provide one build, test, and lint command each; all must exit nonzero on failure. Reuse existing Makefile targets. Create or trim `AGENTS.md` to under a page using [the template](references/agents_md_template.md) if populated: document actual commands and healthy output, dependency/lockfile workflow, key conventions, architecture, verification, and “Things AGENTS get wrong.” Distinguish fast, standard, acceptance, integrity, audit, approval, and mutation checks. Record a correction when the agent repeats a mistake.
6. **Hand off and build.** Summarize the approved artifacts and what's committed or ready to commit together. Implement from `plan.md`. For bug fixes, write a failing test, confirm it fails for the intended reason, then fix the code, not the test. Update the plan in the same commit as any deviation. Run build, test, and lint before reporting done; show the results. Optional: hooks to block test edits during fixes or sync plan and diff, parallel sessions or worktrees for independent work, and fresh-context verification.

## Python with `uv`

- Define project name, Python requirement, runtime dependencies, and dev groups in `pyproject.toml`. Include all Makefile tools (Ruff, mypy, pytest/pytest-cov, and configured architecture, hygiene, security, approval, or mutation tooling).
- Configure source layout, Ruff, mypy, pytest options and the `acceptance` marker, coverage, and any configured `lint-imports`, `deptry`, `vulture`, or `mutmut` settings in `pyproject.toml`.
- Generate or deliberately refresh `uv.lock` with `uv lock`; never edit it by hand. Verify with `uv lock --check`, then run `uv sync --locked --all-groups` or the repo's bootstrap target. Confirm Makefile commands resolve in the locked environment; `--locked --no-sync` checks must not install or change dependencies.

## Scale to the work

Aim for a page per artifact or less. A prototype can combine intent, spec, and plan in one file with separate reviews. For regulated or shared codebases, keep the full chain, name policy owners for concerns, and get tech-lead sign-off on higher-risk plans. Ask which level fits if unclear.
