#!/usr/bin/env python3
"""Detect common accidentally committed secrets without external dependencies."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

PATTERNS = (
    (
        "private key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    ),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{20,}\b")),
    (
        "generic secret assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|secret|password|token|private[_-]?key)\b\s*[:=]\s*['\"](?!''|\"\")[^'\"]{12,}['\"]"
        ),
    ),
)
IGNORED_SUFFIXES = {".lock", ".pyc", ".png", ".jpg", ".jpeg", ".gif", ".pdf"}


def files_to_scan(staged: bool) -> list[Path]:
    if staged:
        output = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
            check=True,
            capture_output=True,
        ).stdout
        return [Path(item) for item in output.decode().split("\0") if item]
    return [
        path
        for path in Path(".").rglob("*")
        if path.is_file() and ".git" not in path.parts
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--staged", action="store_true")
    args = parser.parse_args()
    findings: list[str] = []
    for path in files_to_scan(args.staged):
        if path.suffix.lower() in IGNORED_SUFFIXES or not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, pattern in PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                findings.append(f"{path}:{line}: possible {label}")
    if findings:
        print("Potential secrets detected:", file=sys.stderr)
        print("\n".join(findings), file=sys.stderr)
        print(
            "Remove the secret or add a narrowly-scoped, reviewed false-positive rule.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
