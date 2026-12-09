#!/bin/sh
set -eu

event=${1:-unknown}
payload=$(cat)
root=${CURSOR_PROJECT_DIR:-${CLAUDE_PROJECT_DIR:-$PWD}}

deny() {
    printf '{"permission":"deny","user_message":%s,"agent_message":%s}\n' \
      "$(printf '%s' "$1" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')" \
      "$(printf '%s' "$1" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
    exit 0
}

if [ "$event" = "preToolUse" ] || [ "$event" = "beforeShellExecution" ]; then
    if printf '%s' "$payload" | grep -qiE 'Status: *Approved|Approved-by:|Approved-at:'; then
        deny "Approval headers are human-owned and cannot be created by an agent."
    fi
    role=${WORKFLOW_ROLE:-}
    if [ "$role" = "code-author" ] && printf '%s' "$payload" | grep -qE '(^|[^[:alnum:]_])(tests/|tests|pytest|ruff format|git (add|mv|rm).*(tests/))'; then
        deny "The code-author role cannot modify or commit the protected test tree."
    fi
fi

if [ "$event" = "afterFileEdit" ]; then
    file=$(printf '%s' "$payload" | python3 -c 'import json,sys; p=json.load(sys.stdin); print(p.get("file_path", p.get("tool_input", {}).get("file_path", "")))')
    case "$file" in
        */docs/*/intent.md|*/docs/intent.md) python3 "$root/scripts/workflow/coordinator.py" check-approval intent.md || true ;;
        */docs/*/spec.md|*/docs/spec.md) python3 "$root/scripts/workflow/coordinator.py" check-approval spec.md || true ;;
        */docs/*/plan.md|*/docs/plan.md)
            if python3 "$root/scripts/workflow/coordinator.py" check-approval plan.md; then
                python3 "$root/scripts/workflow/coordinator.py" start-branch || true
            fi
            ;;
    esac
fi

printf '{"permission":"allow"}\n'
