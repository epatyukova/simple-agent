# Specification: Approval-driven agent workflow hooks

This specification defines the workflow controls. The repository's application behavior remains specified in [the project specification](../spec.md).

## Workflow states

The coordinator stores one state record per change under `.agent/workflow/<change>/state.json`. State transitions are monotonic except for an explicit human rejection or reset:

`intent-draft → intent-approved → spec-approved → plan-approved → branch-created → tests-generated → tests-committed → code-generated → code-verified → code-committed → alignment-verified → merge-request-opened → merged → archived`

Each transition records the change ID, current branch, source commit, actor role, timestamp, and evidence (commit SHA, check result, or merge-request ID). The state file is operational metadata, not an approval source of truth.

## Approval contract

Each planning artifact has a machine-readable header:

```text
Status: Draft | Approved | Rejected
Approved-by: <human identity>       # required only for Approved
Approved-at: <RFC 3339 timestamp>   # required only for Approved
```

The approval hook may validate an existing human stamp and advance state. It must reject changes that add or alter `Approved-by` or `Approved-at` from an agent context; approval must be made through a documented human action. The coordinator must require the artifacts to be committed before advancing to the next stage.

Approval triggers are:

- `intent.md` becomes human-approved: enqueue spec generation.
- `spec.md` and its referenced architecture become human-approved: enqueue plan generation.
- `plan.md` becomes human-approved: create the implementation branch and enqueue the first plan item for the test-generation subagent.

If an artifact is edited after approval, the state returns to the relevant draft state and downstream handoffs are invalidated.

## Required execution sequence

1. Validate approved intent, spec, architecture, and plan; require a clean source branch and record the approved commit.
2. Create `feat/<change-id>` from the latest default branch. Do not reuse a branch with unrelated commits.
3. Spawn the test-generation subagent with role `test-author`, the first plan item, and write scope limited to tests and test-support fixtures. Run linting and the focused test command.
4. Commit tests as a dedicated commit with a recorded test-tree manifest and test commit SHA.
5. Spawn a fresh code-generation subagent with role `code-author`, the approved artifacts, plan item, and immutable test manifest.
6. Generate code. The code role may not write, delete, rename, or format files under `tests/`, test configuration, or the recorded test-support paths.
7. Run `make verify` plus the plan item's required checks. Record output and commit SHA candidates.
8. Commit implementation separately from the test commit. A pre-commit guard rejects any change to the protected test paths.
9. Run a plan-alignment check that maps every plan item to changed files and verification evidence; unresolved deviations require a plan update and renewed human approval.
10. Open a merge request only when the branch is clean, verification passed, alignment passed, no WIP commits remain, and the test manifest is unchanged.

## Protection requirements

- `beforeShellExecution`/`preToolUse` gates block code-role commands that target protected test paths, including direct writes, moves, deletes, formatters, and commits containing test changes.
- `afterFileEdit` is audit-only and records violations; it is not the sole protection because it runs after a write.
- `.githooks/pre-commit` is the final local backstop and compares the staged test tree with the test commit manifest.
- CI repeats the manifest, verification, and plan-alignment checks so local hooks cannot be bypassed.
- The pre-commit hook scans staged content for common secret formats and blocks the commit on findings.
- Pull requests run repository secret scanning, dependency vulnerability auditing, dependency-change review, and CodeQL analysis. High-severity dependency findings fail the PR gate.
- Hooks fail closed when role, change ID, baseline commit, or state cannot be determined.

## Merge and archival

The merge pipeline must verify the merge request is merged into the default branch, then archive the exact approved `intent.md`, `spec.md`, and `plan.md` under `docs/archive/pr-<number>-<change-id>/`, update `docs/archive/README.md`, retire the active copies, and clear `docs/ACTIVE` only if it still names this change. Archival is idempotent and must preserve the merge commit SHA and merge date.

## Acceptance criteria

- No downstream handoff occurs without the required human approval and committed artifact.
- Plan approval creates a new branch and a test-author handoff for the first plan item.
- The code-author cannot change the test tree through supported agent tools or commit a changed test tree.
- Tests and code are separate commits, and verification evidence is recorded before the merge request is opened.
- Any implementation/plan mismatch blocks the merge request.
- A merged request produces the required immutable archive and archive index entry.
