## What this changes

<!-- 1-3 sentences: what changed and why. -->

Closes #

## TT tests it changes

<!-- e.g. "4.D (spec 1.14.0 to 1.15.0)", or "None". -->

## How it was checked

<!-- Name the tests and commands you ran and what they showed. Say what you
assumed but could not check (for example, Windows with installed Chrome).
For a change to an outcome: each moved result, before and after. -->

## Before requesting review

- [ ] `uv run pytest` and `uv run ruff check . && uv run ruff format --check .` pass
- [ ] Outcomes are decided only in `specs/rules/`; a spec change has a new version and `uv run python -m tobi508.rules lock`
- [ ] Nothing turns NEEDS REVIEW into an outcome, or removes a confirmed FAIL, without the maintainer's yes
- [ ] A changed security control is recorded in `docs/security-controls.md`
- [ ] No wording claims a page is certified, compliant or conformant

## Notes for the reviewer

<!-- Anything unusual, known limits, follow-ups. Optional. -->
