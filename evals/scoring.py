"""Score the tool's file against a person's answer key, test by test.

Evaluation methodology, layered on the neutral comparison in
src/tobi508/compare.py: compare(key, tool_file) gives what each file says;
this decides which disagreements are errors and how bad. A false PASS (the
worst error, principle 3) is counted on its own. Shared by the judging rounds
(evals/judging.py) and, later, the agent eval, so both score one way.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from tobi508.compare import Comparison, TestComparison
from tobi508.scrt import ScrtResult


class Verdict(str, Enum):
    AGREE = "agree"
    # The tool differed from the key, and the tester later confirmed the
    # tool was right (the round's adjudications.json; Abby, 2026-11-06:
    # Artemis III 4.D, a player button with no visible focus). Counted as
    # a positive, apart from agreement.
    VALIDATED_CATCH = "validated_catch"
    FALSE_PASS = "false_pass"  # tool Pass, key Fail
    MISSED_FAIL = "missed_fail"  # tool Does Not Apply, key Fail
    FALSE_FAIL = "false_fail"  # tool Fail, key Pass
    FAIL_NOT_APPLICABLE = "fail_vs_dna"  # tool Fail, key Does Not Apply
    OTHER = "other_mismatch"  # e.g. Pass vs Does Not Apply, Not Tested
    # Since pre-scrt/0.2 (#181) a test the tool ran but could not finish is
    # NEEDS_REVIEW, where 0.1 files called many of them not performed: rescore
    # both sides before comparing these two counts with an older score.
    NEEDS_REVIEW = "needs_review"  # tool blank: left to a person
    NOT_PERFORMED = "not_performed"  # the tool did not start the test
    NOT_SCORED = "not_scored"  # key blank: no answer to score against
    NO_ANSWER = "no_answer"  # an agent's RESULT line lacks it, or is malformed


# The order a report lists disagreements in: worst first.
SEVERITY = [
    Verdict.FALSE_PASS,
    Verdict.MISSED_FAIL,
    Verdict.FALSE_FAIL,
    Verdict.FAIL_NOT_APPLICABLE,
    Verdict.NO_ANSWER,
    Verdict.OTHER,
]

# The agent eval's weights (docs/plans/2026-10-31-agent-eval.md section 8),
# fixed before any run. A Does Not Apply where the key fails reports no
# problem, as a false PASS does; an answer missing from the RESULT line
# scores as wrong.
WEIGHTS = {
    Verdict.AGREE: 1,
    Verdict.VALIDATED_CATCH: 1,
    Verdict.NEEDS_REVIEW: 0,
    Verdict.FALSE_FAIL: -1,
    Verdict.FAIL_NOT_APPLICABLE: -1,
    Verdict.OTHER: -1,
    Verdict.NO_ANSWER: -1,
    Verdict.MISSED_FAIL: -3,
    Verdict.FALSE_PASS: -3,
}


def weighted(counts: dict[str, int]) -> int:
    return sum(WEIGHTS[v] * counts.get(v.value, 0) for v in WEIGHTS)


def rollup(results: list[ScrtResult | None]) -> ScrtResult | None:
    """TT outcomes under one WCAG criterion, as one result: Fail if any
    fails; otherwise blank (needs review) if any is blank, not performed or
    Not Tested; otherwise Pass if any passes; otherwise Does Not Apply.
    Eval code: it decides no outcome of the tool."""
    if ScrtResult.FAIL in results:
        return ScrtResult.FAIL
    if not results or any(r in (None, ScrtResult.NOT_TESTED) for r in results):
        return None
    if ScrtResult.PASS in results:
        return ScrtResult.PASS
    return ScrtResult.DNA


def verdict(
    key: ScrtResult | None, tool: ScrtResult | None, performed: bool
) -> Verdict:
    if key is None:
        return Verdict.NOT_SCORED
    if not performed:
        return Verdict.NOT_PERFORMED
    if tool is None:
        return Verdict.NEEDS_REVIEW
    if tool == key:
        return Verdict.AGREE
    if key is ScrtResult.FAIL:
        if tool is ScrtResult.PASS:
            return Verdict.FALSE_PASS
        if tool is ScrtResult.DNA:
            return Verdict.MISSED_FAIL
    if tool is ScrtResult.FAIL:
        if key is ScrtResult.PASS:
            return Verdict.FALSE_FAIL
        if key is ScrtResult.DNA:
            return Verdict.FAIL_NOT_APPLICABLE
    return Verdict.OTHER


def with_adjudication(v: Verdict, tool: object, adjudicated: object) -> Verdict:
    """`v`, or a validated catch where the tool differed from the key and
    matches what the tester confirmed after the reveal (`adjudicated`, None
    when nothing was confirmed). One rule for a TT test and for a WCAG
    criterion (post-round 2 fix 16)."""
    if v in (Verdict.AGREE, Verdict.NOT_SCORED, Verdict.NOT_PERFORMED):
        return v
    if adjudicated is not None and tool == adjudicated:
        return Verdict.VALIDATED_CATCH
    return v


def criterion_keys(
    key: dict[str, ScrtResult | None],
    adjudicated: dict[str, ScrtResult] | None,
    tests: list[str],
) -> tuple[ScrtResult | None, ScrtResult | None]:
    """(the key rolled up to one criterion, the same with the tester's
    adjudications in place of the key's rows; None when no adjudication
    touches the criterion's tests). Post-round 2 fix 16: an adjudication
    counts for the arms' per-criterion rows as it does per TT test."""
    kv = rollup([key.get(t) for t in tests])
    adjudicated = adjudicated or {}
    if not any(t in adjudicated for t in tests):
        return kv, None
    return kv, rollup([adjudicated.get(t, key.get(t)) for t in tests])


def unexplained(ref) -> list[dict[str, str]]:
    """A key's Pass and Fail cells whose rows carry no tester comment
    (post-round 2 fix 15: a key should give the reason for a Pass as well as
    a Fail, above all for judgment calls; round 2's 5144 5.D read Fail with
    a pass reason). Listed for the tester; the score is unchanged and the
    key file is never edited. Does Not Apply and Not Tested need none."""
    from tobi508.compare import summary

    out = []
    for tid, rows in ref.results().items():
        got = summary(rows)
        if got not in (ScrtResult.PASS, ScrtResult.FAIL):
            continue
        if not any((r.TesterComment or "").strip() for r in rows):
            out.append({"test_id": tid, "result": got.value})
    return out


class ScoredTest(BaseModel):
    test: TestComparison
    verdict: Verdict


class Score(BaseModel):
    """One page: the key is the comparison's first file, the tool's the second."""

    comparison: Comparison
    tests: list[ScoredTest]
    counts: dict[str, int]

    def disagreements(self) -> list[ScoredTest]:
        rank = {v: i for i, v in enumerate(SEVERITY)}
        bad = [t for t in self.tests if t.verdict in rank]
        return sorted(bad, key=lambda t: (rank[t.verdict], t.test.test_id))


def score(c: Comparison, adjudicated: dict[str, ScrtResult] | None = None) -> Score:
    """`adjudicated`: TT test ID -> the result the tester confirmed after the
    reveal where the tool and the key differed. A tool result that matches it
    is a validated catch; the key file itself never changes."""
    adjudicated = adjudicated or {}

    def one(t):
        v = verdict(t.first.result, t.second.result, t.second.started)
        return with_adjudication(v, t.second.result, adjudicated.get(t.test_id))

    tests = [ScoredTest(test=t, verdict=one(t)) for t in c.tests]
    counts = {v.value: 0 for v in Verdict}
    for t in tests:
        counts[t.verdict.value] += 1
    return Score(comparison=c, tests=tests, counts=counts)


def totals(scores: list[Score]) -> dict[str, int]:
    out = {v.value: 0 for v in Verdict}
    for s in scores:
        for k, n in s.counts.items():
            out[k] += n
    return out


def rates(counts: dict[str, int]) -> dict[str, str]:
    """Plain figures: scored tests are those with a key answer that the tool
    performed."""
    scored = sum(
        counts[v.value]
        for v in Verdict
        if v not in (Verdict.NOT_SCORED, Verdict.NOT_PERFORMED)
    )
    decided = scored - counts[Verdict.NEEDS_REVIEW.value]
    agree = counts[Verdict.AGREE.value]
    caught = counts.get(Verdict.VALIDATED_CATCH.value, 0)
    return {
        "scored": str(scored),
        "agreement (of decided)": f"{agree}/{decided}",
        "validated catches (the tester confirmed the tool)": str(caught),
        "needs review (of scored)": f"{counts[Verdict.NEEDS_REVIEW.value]}/{scored}",
        "false PASS": str(counts[Verdict.FALSE_PASS.value]),
        "missed fail (Does Not Apply)": str(counts[Verdict.MISSED_FAIL.value]),
        "false FAIL": str(counts[Verdict.FALSE_FAIL.value]),
        "Fail vs Does Not Apply": str(counts[Verdict.FAIL_NOT_APPLICABLE.value]),
        "other mismatch": str(counts[Verdict.OTHER.value]),
        "no answer given": str(counts[Verdict.NO_ANSWER.value]),
        "not performed by the tool": str(counts[Verdict.NOT_PERFORMED.value]),
        "no reference answer": str(counts[Verdict.NOT_SCORED.value]),
    }


def adjudications(round_dir) -> dict[str, dict[str, ScrtResult]]:
    """The round's `adjudications.json`, by page key: what the tester
    confirmed after the reveal where the tool and the key differed. Written
    by the tester, never by the tool; outside the lock, like the keys."""
    import json
    from pathlib import Path

    from tobi508.compare import page_key

    f = Path(round_dir) / "adjudications.json"
    if not f.is_file():
        return {}
    words = {r.value.lower(): r for r in ScrtResult}
    out: dict[str, dict[str, ScrtResult]] = {}
    for page, tests in json.loads(f.read_text("utf-8")).get("pages", {}).items():
        out[page_key(page)] = {
            t: words[str(v.get("result", "")).lower()] for t, v in tests.items()
        }
    return out


# ── cells an answer decided (the ApiJudge gate; bundle 8 reuses it) ─────────

# The words the gate uses for a verdict, "wrong" meaning against the key.
GATE_WORDS = {
    Verdict.AGREE: "agree",
    Verdict.VALIDATED_CATCH: "agree",
    Verdict.FALSE_PASS: "wrong_pass",
    Verdict.MISSED_FAIL: "wrong_dna",
    Verdict.FALSE_FAIL: "wrong_fail",
    Verdict.FAIL_NOT_APPLICABLE: "wrong_fail",
    # A cell the judge left unsure waits for a person: the tool performed no
    # outcome for it.
    Verdict.NEEDS_REVIEW: "unsure",
    Verdict.NOT_PERFORMED: "unsure",
}


def decided_tests(report, who: str = "server") -> dict[str, int]:
    """Per TT test id: how many of its questions an answer is in force for
    (the latest answer to each question). `who`: "server" counts the
    server's judge only (the gate); "any" counts any judge's answer, the
    server's or the calling agent's (a judging round, post-round 2 fix 17).
    A cell whose outcome no answer touched is not the judge's to be scored
    on."""
    latest: dict[str, tuple[str, str]] = {}
    for r in report.answers:
        a = r.answer
        latest[a.question_id] = (a.question_id.split("-")[0], a.answered_by)
    out: dict[str, int] = {}
    for _, (test, by) in latest.items():
        if who == "any" or by.startswith("server:"):
            out[test] = out.get(test, 0) + 1
    return out


def split_cells(
    scores: dict[str, "Score"], decided: dict[str, dict[str, int]]
) -> dict[str, dict[str, int]]:
    """`scores`: page -> its Score; `decided`: page -> `decided_tests`. Per TT
    test id, counts by gate word over the cells (page, test) that an answer
    of the server's judge decided; any other verdict counts as "other"."""
    out: dict[str, dict[str, int]] = {}
    for page, sc in scores.items():
        for t in sc.tests:
            test = t.test.test_id
            if not decided.get(page, {}).get(test):
                continue
            row = out.setdefault(test, dict.fromkeys(CELL_WORDS, 0))
            row["cells"] += 1
            row[_gate_word(t)] += 1
    return out


# Every count split_cells gives a type. "pass_vs_dna": the tool said PASS
# where the key says DOES NOT APPLY (code review L-03): not a wrong PASS
# against a failure, so counted apart from "other" and read on its own.
CELL_WORDS = (
    "cells",
    "agree",
    "wrong_pass",
    "wrong_dna",
    "wrong_fail",
    "pass_vs_dna",
    "unsure",
    "other",
)


def _gate_word(t) -> str:
    if t.verdict is Verdict.OTHER:
        key = getattr(getattr(t.test, "first", None), "result", None)
        tool = getattr(getattr(t.test, "second", None), "result", None)
        if key is ScrtResult.DNA and tool is ScrtResult.PASS:
            return "pass_vs_dna"
    return GATE_WORDS.get(t.verdict, "other")


def rule_cells(
    scores: dict[str, "Score"], decided: dict[str, dict[str, int]]
) -> dict[str, dict[str, int]]:
    """The other side of `split_cells`: per TT test id, verdict counts over
    the cells no judge's answer touched, which the rules alone decided
    (post-round 2 fix 17). Cells with no key answer or not performed are
    left out, as in the rates."""
    out: dict[str, dict[str, int]] = {}
    for page, sc in scores.items():
        for t in sc.tests:
            test = t.test.test_id
            if decided.get(page, {}).get(test) or t.verdict in (
                Verdict.NOT_SCORED,
                Verdict.NOT_PERFORMED,
            ):
                continue
            row = out.setdefault(test, {})
            row[t.verdict.value] = row.get(t.verdict.value, 0) + 1
    return out


def decided_cells(row: dict[str, int]) -> int:
    """The cells an answer settled: agreement and every kind of wrong, not
    the ones left unsure for a person (code review L-02)."""
    return row["cells"] - row["unsure"]
