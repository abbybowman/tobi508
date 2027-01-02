# specs: the rules specs and their source

- `sources/`: the Trusted Tester 5.1.3 PDF, the authority, and its Markdown and `tt.json` copies. Code reads the TT text through `catalog.py`, never retyped.
- `rules/`: one spec per Trusted Tester test, `<id>-<short-name>.md`. A spec is the only place an outcome is decided (CONTRIBUTING.md, principle 2). CODEOWNERS requires a maintainer's review of every change in this folder.

## A spec states the rule, not its history

Write what the rule is and, where it helps a reader, why, with the evidence: a TT page, an ACT rule or Baseline case, a fixture, a judging-round page, a research note's numbered item. Leave out who decided it and when, which version changed it, and the issue, pull request, plan, step, fix or review item behind it: git history and the pull request hold those. A version number belongs only in the front matter.

## Versions

- Each spec's `spec_version` is recorded in every report: 0.y.z is a draft that gives no outcome, 1.0.0 is approved and built, then MINOR for a change that can move an outcome and PATCH for wording only (`rules/_template.md`).
- One version is one text. After any change, take a number `main` has not used and run `uv run python -m tobi508.rules lock` (`rules/versions.lock`; checked by `tests/test_spec_versions.py` locally and by `scripts/check_spec_versions.py` in CI against `main`).
- The words a person reads for a test's questions (`src/tobi508/ask.py`) belong to its spec's version. Changing them takes a new number (PATCH), and after any new number, read them against the spec before you run the same command: `rules/asks.lock` records the version they were checked against, and the same checks hold it.

## Outcomes

- A test the tool cannot perform, or has no implemented spec for, is NEEDS REVIEW with the note "This test could not be performed" and the reason (`Finding.not_performed`).
- A NEEDS REVIEW test the tool checked in part (it found places or asked questions) keeps that note, as TT p. 5 asks for any test not completed, and also gets `Finding.partly_checked` ("Partly checked: 3 place(s) still need a person"), set once in `pipeline._evaluate`. Results and explanations show that instead of the bare note. In the pre-SCRT file, any test TOBI ran and could not finish is a blank row tested by TOBI. Bookkeeping only: no spec row changes.
- NOT TESTED only where the test's TT text names it (PDF p. 6). 3.A is the one test that does (flashing found); its WCAG 2.3.1 assessment is a note in the summary, recorded with NOT TESTED, never an outcome.
- Answers to open questions are recorded, never turned into outcomes outside the spec.
- The shared guards that move a PASS or DOES NOT APPLY to NEEDS REVIEW are defined in `rules/_template.md`; a spec lists the ones it uses in its front matter (`guards:`).

## Questions a careful tester settles by looking

Principle 8 lets an opinion lead to PASS when the spec marks its question as one a careful tester settles by looking. Those questions today: 2.B J2, 2.C J1, 2.D J1 and J2, 4.E J1, 4.F J1, 5.A J1, 5.B J1, 5.C J1, 5.D J1 and J2, 5.F J1, 5.G J1, 5.H J1 and J2, 9.A J2, 9.C J1, 19.A J1. For these the judge must answer "unsure" whenever the evidence does not settle it, and only those go to a person.

## Writing a spec

- Research first (CONTRIBUTING.md, "Research before drafting"), then draft from `rules/_template.md`, following the steps at the top of `src/tobi508/checks/base.py`. Cite the PDF's printed pages.
- `rules/_browser-checks.md` holds the V-checks of built tests; `rules/<id>-build-tasks.md` exists only while a test is built.
