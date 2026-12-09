#!/usr/bin/env python3
"""Validate that a pull request follows the repository pull request template."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

REQUIRED_HEADINGS = ("Summary", "Change type", "Testing", "Checklist")
CHECKLIST_ITEMS = (
    "I have added or updated tests where needed.",
    "I have run the relevant checks and reported their results above.",
    "I have checked the change for secrets and sensitive data.",
    "I have updated documentation when behavior or workflow changed.",
)
HEADING_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
CHECKBOX_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s+(.+?)\s*$", re.MULTILINE)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def body_from_event(path: Path) -> str:
    try:
        event = json.loads(path.read_text(encoding="utf-8"))
        return event["pull_request"]["body"] or ""
    except (KeyError, TypeError, json.JSONDecodeError, OSError) as error:
        raise ValueError(f"could not read pull request body from {path}: {error}") from error


def section(body: str, heading: str) -> str:
    headings = list(HEADING_RE.finditer(body))
    for index, match in enumerate(headings):
        if match.group(1).casefold() == heading.casefold():
            end = headings[index + 1].start() if index + 1 < len(headings) else len(body)
            return body[match.end() : end]
    return ""


def meaningful_text(value: str) -> str:
    return re.sub(r"\s+", " ", HTML_COMMENT_RE.sub("", value)).strip()


def validate(body: str) -> list[str]:
    errors: list[str] = []
    headings = {match.group(1).casefold() for match in HEADING_RE.finditer(body)}
    for heading in REQUIRED_HEADINGS:
        if heading.casefold() not in headings:
            errors.append(f"missing required heading: ## {heading}")

    summary = meaningful_text(section(body, "Summary"))
    if not summary:
        errors.append("Summary must describe the change")

    testing = meaningful_text(section(body, "Testing"))
    if not testing:
        errors.append(
            "Testing must list the checks that were run or explain why they could not run"
        )

    change_types = CHECKBOX_RE.findall(section(body, "Change type"))
    if not any(marker.lower() == "x" for marker, _ in change_types):
        errors.append("select at least one Change type")

    checklist = section(body, "Checklist")
    for item in CHECKLIST_ITEMS:
        match = re.search(rf"^\s*-\s*\[([ xX])\]\s+{re.escape(item)}\s*$", checklist, re.MULTILINE)
        if match is None:
            errors.append(f"missing checklist item: {item}")
        elif match.group(1).lower() != "x":
            errors.append(f"checklist item is not complete: {item}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--body-file", type=Path)
    source.add_argument("--event-file", type=Path)
    args = parser.parse_args()

    try:
        if args.body_file:
            body = args.body_file.read_text(encoding="utf-8")
        else:
            event_path = os.environ.get("GITHUB_EVENT_PATH")
            event_file = args.event_file or (Path(event_path) if event_path else None)
            if event_file is None:
                raise ValueError("provide --body-file, --event-file, or GITHUB_EVENT_PATH")
            body = body_from_event(event_file)
    except (OSError, ValueError) as error:
        print(f"PR template validation failed: {error}", file=sys.stderr)
        return 1

    errors = validate(body)
    if errors:
        print("PR body does not follow .github/PULL_REQUEST_TEMPLATE.md:", file=sys.stderr)
        print("\n".join(f"- {error}" for error in errors), file=sys.stderr)
        return 1
    print("PR body matches the repository template.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
