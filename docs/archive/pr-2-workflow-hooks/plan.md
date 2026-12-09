# Implementation plan: Approval-driven agent workflow hooks

Status: Draft for review. This plan covers the workflow controls described in [the specification](spec.md).

## Order of work

1. **Define the state and artifact contracts.** Add a small, dependency-free coordinator under `scripts/workflow/` with typed state/transition validation, RFC 3339 timestamps, change-ID validation, approval-header validation, and atomic state writes. Add the change-folder convention and document how a human applies approval stamps.
2. **Implement approval and handoff hooks.** Replace the empty `.cursor/hooks.json` with project hook registrations for pre-tool/shell gates, post-edit auditing, and stop/after-shell observation as supported by the client. Add scripts that read hook JSON from stdin, return an explicit allow/deny decision, and invoke the coordinator only for validated human-approved transitions. Handoffs should be durable files or coordinator commands that the main agent consumes to spawn the next subagent; hooks must not claim that a subagent was created when they only emitted a request.
3. **Implement branch and role setup.** On plan approval, verify the approved source commit is clean, create `feat/<change-id>` from the latest default branch, record the branch SHA, and issue a test-author handoff containing the first plan item. Add role-scoped state with `test-author` and `code-author` capabilities.
4. **Implement test baseline and immutability.** Add test-author checks for focused tests and linting, a dedicated test commit command, and a manifest containing hashes of protected test paths. Add code-author pre-tool/shell guards plus pre-commit and CI checks that reject any test-tree change after the baseline. Include tests for writes, renames, deletes, formatter commands, and staged commits.
5. **Implement verification and alignment gates.** Add commands that run `make verify` and the plan-specific checks, capture exit status and evidence, detect WIP commits, and compare changed files against plan items. Require an explicit approved plan update when implementation deviates. Add a merge-request preflight that blocks creation until all gates pass.
6. **Implement post-merge archival.** Add a CI job or provider-neutral entry point accepting merge-request number, merge date, and merge SHA. Validate the merged target, copy the exact planning artifacts into `docs/archive/pr-<number>-<change-id>/`, update `docs/archive/README.md`, retire active copies, and make reruns idempotent. Do not archive on a local branch merge that is not confirmed as a merged request.
7. **Document operations and wire repository checks.** Update `AGENTS.md` with the workflow commands and failure recovery, add Makefile targets for workflow validation and preflight, and extend `make integrity` to validate state transitions, approval provenance, manifests, and archive structure.
8. **Add security gates.** Run the dependency-free staged secret scanner from pre-commit. Add PR workflows for Gitleaks, `pip-audit` against the locked environment, GitHub dependency review with high-severity failure, and CodeQL for Python. Keep local scans fast and make CI the authoritative full-history/dependency scan.

## Verification

- Unit-test every legal and illegal state transition and approval-header mutation.
- Run hook contract tests with representative JSON payloads for shell, tool, edit, and stop events.
- Test the secret scanner with clean content, known token formats, private keys, staged-only changes, and binary files.
- Run the PR security jobs and confirm a synthetic secret, high-severity dependency change, and CodeQL finding fail the appropriate checks.
- Exercise the full happy path in a temporary Git repository: approvals → branch → test commit → code subagent gate → verification → alignment → merge-request preflight → archive.
- Attempt code-role edits to `tests/` via edit, shell, move, delete, formatter, and commit paths; all must be blocked or fail the commit/CI gate.
- Run `uv lock --check`, `uv sync --locked --all-groups`, `make lint`, `make test`, `make verify`, and the relevant integrity checks after implementation.

## Decisions and trade-offs

- Use hooks for enforcement and audit, but keep orchestration in a coordinator because hooks cannot reliably spawn a subagent or prove that one was created.
- Keep a committed test baseline and hash manifest because role prompts alone are not a security boundary.
- Archive from the merged-request pipeline rather than a local post-merge hook so the archive corresponds to the authoritative merge commit.
- Keep approval metadata human-owned even though the coordinator consumes it; this prevents the automation from approving its own work.
