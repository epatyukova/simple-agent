#!/usr/bin/env python3
"""Small, dependency-free workflow coordinator for agent hooks and CI."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

STATES = [
    "intent-draft",
    "intent-approved",
    "spec-approved",
    "plan-approved",
    "branch-created",
    "tests-generated",
    "tests-committed",
    "code-generated",
    "code-verified",
    "code-committed",
    "alignment-verified",
    "merge-request-opened",
    "merged",
    "archived",
]
APPROVAL_RE = re.compile(r"^Status: Approved\s*$", re.MULTILINE)
APPROVER_RE = re.compile(r"^Approved-by:\s*(\S.+)$", re.MULTILINE)
APPROVED_AT_RE = re.compile(r"^Approved-at:\s*(\S.+)$", re.MULTILINE)


def root() -> Path:
    return Path(os.environ.get("WORKFLOW_ROOT", Path.cwd())).resolve()


def change_id() -> str:
    value = os.environ.get("WORKFLOW_CHANGE_ID")
    if value:
        return value
    active = root() / "docs" / "ACTIVE"
    if active.exists():
        value = active.read_text(encoding="utf-8").strip()
        if value:
            return value
    return "workflow-hooks"


def state_path() -> Path:
    return root() / ".agent" / "workflow" / change_id() / "state.json"


def load_state() -> dict[str, Any]:
    path = state_path()
    if not path.exists():
        return {"change_id": change_id(), "state": "intent-draft", "history": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(state: dict[str, Any]) -> None:
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def transition(next_state: str, evidence: dict[str, Any] | None = None) -> None:
    if next_state not in STATES:
        raise SystemExit(f"unknown workflow state: {next_state}")
    state = load_state()
    current = state["state"]
    if STATES.index(next_state) < STATES.index(current):
        raise SystemExit(f"cannot move backward from {current} to {next_state}")
    if STATES.index(next_state) > STATES.index(current) + 1:
        raise SystemExit(f"cannot skip workflow state {current} -> {next_state}")
    if next_state == current:
        return
    event = {
        "state": next_state,
        "at": datetime.now(UTC).isoformat(),
        "evidence": evidence or {},
    }
    state.update({"state": next_state, "updated_at": event["at"]})
    state.setdefault("history", []).append(event)
    save_state(state)


def docs_dir() -> Path:
    candidate = root() / "docs" / change_id()
    return candidate if candidate.exists() else root() / "docs"


def validate_approval(name: str) -> None:
    path = docs_dir() / name
    if not path.exists():
        raise SystemExit(f"missing planning artifact: {path}")
    content = path.read_text(encoding="utf-8")
    if not APPROVAL_RE.search(content):
        raise SystemExit(f"{path} is not human-approved")
    if not APPROVER_RE.search(content) or not APPROVED_AT_RE.search(content):
        raise SystemExit(f"{path} has an incomplete approval header")


def manifest() -> dict[str, str]:
    result: dict[str, str] = {}
    tests = root() / "tests"
    if not tests.exists():
        return result
    for path in sorted(p for p in tests.rglob("*") if p.is_file()):
        result[str(path.relative_to(root()))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def protected_tests_unchanged() -> None:
    state = load_state()
    expected = state.get("test_manifest")
    if expected is None:
        if not state_path().exists():
            return
        raise SystemExit("test baseline manifest is missing")
    actual = manifest()
    if actual != expected:
        raise SystemExit("protected test tree changed after the test baseline")


def changed_files(base: str = "HEAD") -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        cwd=root(),
        check=True,
        text=True,
        capture_output=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def preflight() -> None:
    state = load_state()
    if state["state"] != "alignment-verified":
        raise SystemExit("merge-request preflight requires alignment-verified state")
    protected_tests_unchanged()
    if any(
        line.startswith("WIP")
        for line in subprocess.run(
            ["git", "log", "--format=%s", "origin/HEAD..HEAD"],
            cwd=root(),
            check=True,
            text=True,
            capture_output=True,
        ).stdout.splitlines()
    ):
        raise SystemExit("WIP commits are not allowed")
    if subprocess.run(["git", "diff", "--quiet"], check=False, cwd=root()).returncode != 0:
        raise SystemExit("working tree must be clean")


def handoff(role: str, item: str) -> None:
    if role not in {"test-author", "code-author"}:
        raise SystemExit(f"unsupported workflow role: {role}")
    state = load_state()
    path = state_path().parent / "handoff.json"
    payload = {
        "change_id": change_id(),
        "role": role,
        "item": item,
        "state": state["state"],
        "created_at": datetime.now(UTC).isoformat(),
        "protected_test_manifest": state.get("test_manifest"),
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(path)


def start_branch() -> None:
    state = load_state()
    if state["state"] != "plan-approved":
        raise SystemExit("branch creation requires plan-approved state")
    if subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=root(),
        check=True,
        text=True,
        capture_output=True,
    ).stdout:
        raise SystemExit("source tree must be clean before creating the implementation branch")
    branch = f"feat/{change_id()}"
    subprocess.run(["git", "switch", "-c", branch], cwd=root(), check=True)
    state["branch"] = branch
    save_state(state)
    transition("branch-created", {"branch": branch})
    handoff("test-author", "first item in the approved plan")


def archive(pr: str, merge_sha: str, merge_date: str) -> None:
    source = docs_dir()
    destination = root() / "docs" / "archive" / f"pr-{pr}-{change_id()}"
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("intent.md", "spec.md", "plan.md"):
        source_file = source / name
        if not source_file.exists() and not (destination / name).exists():
            raise SystemExit(f"cannot archive missing artifact: {source_file}")
        target = destination / name
        if (
            source_file.exists()
            and target.exists()
            and target.read_bytes() != source_file.read_bytes()
        ):
            raise SystemExit(f"archive conflict: {target}")
        if source_file.exists():
            if target.exists():
                source_file.unlink()
            else:
                shutil.move(str(source_file), str(target))
    index = root() / "docs" / "archive" / "README.md"
    index.parent.mkdir(parents=True, exist_ok=True)
    entry = f"- {change_id()}: merged {merge_date}, PR #{pr}, merge {merge_sha}; [archive](pr-{pr}-{change_id()}/)\n"
    existing = index.read_text(encoding="utf-8") if index.exists() else "# Planning archive\n\n"
    if entry not in existing:
        index.write_text(existing.rstrip() + "\n" + entry, encoding="utf-8")
    state = load_state()
    if state["state"] != "archived":
        state["state"] = "merged"
        state["updated_at"] = datetime.now(UTC).isoformat()
        state.setdefault("history", []).append(
            {
                "state": "merged",
                "at": state["updated_at"],
                "evidence": {"pr": pr, "merge_sha": merge_sha, "merge_date": merge_date},
            }
        )
        save_state(state)
        transition("archived", {"pr": pr, "merge_sha": merge_sha, "merge_date": merge_date})


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check-approval")
    check.add_argument("artifact", choices=("intent.md", "spec.md", "plan.md"))
    sub.add_parser("manifest")
    sub.add_parser("check-tests")
    sub.add_parser("preflight")
    sub.add_parser("start-branch")
    ho = sub.add_parser("handoff")
    ho.add_argument("role", choices=("test-author", "code-author"))
    ho.add_argument("item")
    tr = sub.add_parser("transition")
    tr.add_argument("state", choices=STATES)
    ar = sub.add_parser("archive")
    ar.add_argument("--pr", required=True)
    ar.add_argument("--merge-sha", required=True)
    ar.add_argument("--merge-date", required=True)
    args = parser.parse_args()
    if args.command == "check-approval":
        if args.artifact == "spec.md":
            validate_approval("intent.md")
        if args.artifact == "plan.md":
            validate_approval("intent.md")
            validate_approval("spec.md")
        validate_approval(args.artifact)
        mapping = {
            "intent.md": "intent-approved",
            "spec.md": "spec-approved",
            "plan.md": "plan-approved",
        }
        transition(mapping[args.artifact], {"artifact": args.artifact})
    elif args.command == "manifest":
        state = load_state()
        state["test_manifest"] = manifest()
        save_state(state)
        print(json.dumps(state["test_manifest"], indent=2, sort_keys=True))
    elif args.command == "check-tests":
        protected_tests_unchanged()
    elif args.command == "preflight":
        preflight()
    elif args.command == "start-branch":
        start_branch()
    elif args.command == "handoff":
        handoff(args.role, args.item)
    elif args.command == "transition":
        transition(args.state)
    else:
        archive(args.pr, args.merge_sha, args.merge_date)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        print(f"workflow error: {error}", file=sys.stderr)
        raise SystemExit(2)
