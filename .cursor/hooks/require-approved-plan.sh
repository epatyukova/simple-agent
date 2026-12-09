#!/bin/bash
input=$(cat)
file=$(echo "$input" | jq -r '.tool_input.file_path // .tool_input.path // .file_path // empty')
root="${CLAUDE_PROJECT_DIR:-${CURSOR_PROJECT_DIR:-$PWD}}"
docs="$root/docs"

# 1. The agent may never write the approval stamp itself
if echo "$input" | jq -r '.tool_input | tostring' | grep -qiE 'Status: *approved|Approved-by:'; then
  echo "Blocked: approval stamps must be applied by a person, not the agent." >&2
  exit 2
fi

# 2. Planning docs are always editable
[[ "$file" == "$docs"/* ]] && exit 0

# 3. Everything else needs an approved plan
change=$(cat "$docs/ACTIVE" 2>/dev/null)
plan="$docs/${change:+$change/}plan.md"   # docs/<change>/plan.md, or docs/plan.md if no ACTIVE file

if ! grep -q '^Status: approved' "$plan" 2>/dev/null; then
  echo "Blocked: $plan is not approved. Get it approved before editing code." >&2
  exit 2
fi
exit 0