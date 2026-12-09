# Intent: Approval-driven agent workflow hooks

## What and why

Make the repository's intent → specification → plan → tests → code workflow explicit and enforceable. Human approval of each planning artifact should advance the work, while hooks and repository checks prevent an agent from skipping stages, changing protected tests, or committing unverified implementation.

## Constraints

- Approval is human-owned. An agent or hook must never add or forge an approval stamp.
- The workflow must work with the repository's existing `docs/`, `Makefile`, `uv`, and Git hooks.
- Test generation and code generation are separate agent roles.
- The code-generation role must not modify tests.
- Code is generated only on a new feature branch after the plan is approved.
- A merge request is opened only after verification and plan-alignment checks pass.
- After the merge request is merged, the three planning artifacts are archived as a historical snapshot.

## Success looks like

Given approved intent, spec, and plan artifacts, the workflow creates an auditable handoff for each next stage, creates the implementation branch at the correct point, produces a committed test baseline, prevents the code agent from changing tests, verifies and commits implementation, and opens a merge request only when the branch satisfies the plan. A merged change leaves its intent, spec, and plan in the required archive location.

## Out of scope

- Selecting the human approver or replacing code-review policy.
- Implementing a hosted workflow service or a provider-specific merge API in this change.
- Allowing approval by commit message, environment variable, or agent-generated metadata.
