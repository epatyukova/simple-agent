from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "check_pr_template.py"
SPEC = spec_from_file_location("check_pr_template", SCRIPT)
assert SPEC and SPEC.loader
CHECK_PR_TEMPLATE = module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK_PR_TEMPLATE)


VALID_BODY = """\
## Summary

Improve the pull request workflow.

## Change type

- [x] Tests or tooling

## Testing

`make test`

## Checklist

- [x] I have added or updated tests where needed.
- [x] I have run the relevant checks and reported their results above.
- [x] I have checked the change for secrets and sensitive data.
- [x] I have updated documentation when behavior or workflow changed.
"""


def test_valid_body_passes() -> None:
    assert CHECK_PR_TEMPLATE.validate(VALID_BODY) == []


def test_template_requires_content_and_completed_checklist() -> None:
    errors = CHECK_PR_TEMPLATE.validate(
        VALID_BODY.replace(
            "Improve the pull request workflow.", "<!-- describe the change -->"
        ).replace("- [x] I have run the relevant checks", "- [ ] I have run the relevant checks")
    )
    assert "Summary must describe the change" in errors
    assert any(error.startswith("checklist item is not complete") for error in errors)


def test_template_requires_all_sections() -> None:
    errors = CHECK_PR_TEMPLATE.validate(VALID_BODY.replace("## Testing", "## Verification"))
    assert "missing required heading: ## Testing" in errors
    assert any(error.startswith("Testing must list") for error in errors)
