## Summary

<!-- What changed and why, in a few sentences. -->

Closes #

## TT tests affected

<!-- Every test whose spec, check, fixtures or evidence changed, e.g.
- 4.D: spec 1.14.0 → 1.15.0; fixtures f19, f20 added
- 9.C: no spec change; fixture `renamed` now covers the footer
- None -->

## How it was tested

<!-- The commands you ran and what they showed, e.g.
- `uv run pytest tests/test_fixtures_4d.py`: 32 passed
- Judge eval for 4.D J1: 9 of 9 agree
- Rerun on rounds 1–3: 2 cells moved (old → new, rows, key)
- Not verified: headed Chrome on Windows -->

## Checklist

- [ ] Spec changed → new version, `uv run python -m tobi508.rules lock`
- [ ] Open question, rubric or its input changed → judge eval run
- [ ] An outcome can move → rerun on the three rounds' frozen pages, moved cells listed
- [ ] README "Known wrong outcomes" and docs/KNOWN-LIMITS.md updated
- [ ] Security control changed → docs/SECURITY-CONTROLS.md updated
- [ ] Turns NEEDS REVIEW into an outcome, or removes a FAIL a key confirms → a maintainer approved it
