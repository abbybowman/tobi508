"""SCRT and pre-SCRT files: reading, writing from a report, and comparing.

The SCRT sample was made by SCRT itself (tests/fixtures/scrt/make_sample.py);
what it holds is asserted here, never written into the file.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tobi508 import catalog, scrt
from tobi508.checks import REGISTRY, t5a, t5b
from tobi508.compare import Change, change, compare, summary
from tobi508.config import REPO_ROOT
from tobi508.labels import LabelsPass
from tobi508.models import (
    NOT_CERTIFIED_DISCLAIMER,
    Answer,
    ChoiceAnswer,
    DecidedBy,
    Finding,
    Instance,
    OpenQuestion,
    Outcome,
    RecordedAnswer,
    Report,
    TestId,
    TestTime,
    Versions,
)
from tobi508.scrt import NotAReport
from tobi508.scrt import ScrtResult as R

from .conftest import FIXTURES

SAMPLE = FIXTURES / "scrt" / "sample-scrt.json"
SHOT = FIXTURES / "scrt" / "shot.png"


def test_template_rows_are_the_catalog_tests_in_order():
    ids = [r.TestID for r in scrt.template_rows()]
    assert ids == catalog.active_ids()  # 61; SCRT writes "7. D", " 1.A"
    one = scrt.template_rows()[0]
    assert one.DisabilityImpact[:2] == ["Without Vision", "With Limited Vision"]
    # One group's name has commas of its own: it stays one entry.
    whole = "With Limited Language, Cognitive, and Learning Abilities"
    assert whole in one.DisabilityImpact
    names = {n for r in scrt.template_rows() for n in r.DisabilityImpact}
    assert not names & {"Cognitive", "and Learning Abilities"}
    assert scrt.impacts("Without Vision, With Limited Vision") == [
        "Without Vision",
        "With Limited Vision",
    ]
    assert all(r.TestResult is None for r in scrt.template_rows())


def test_scrt_sample_reads_as_a_persons_results():
    doc = scrt.parse(SAMPLE.read_text())
    assert doc.origin == "scrt" and doc.certified is False
    assert doc.Product.P_Name == "Sample product"
    assert (doc.Tester.T_fstnm, doc.Tester.T_lstnm) == ("Sam", "Tester")
    assert doc.Tester.T_ID is None  # " " in the file
    assert doc.Tester.T_eval == "Trusted Tester"
    assert len(doc.Criteria) == 62  # 61 tests + one child issue
    # SCRT names one tester: the one contributor. No T_ID: not stated.
    [tester] = doc.Contributors
    assert (tester.C_Type, tester.C_Name, tester.C_ID) == ("Person", "Sam Tester", None)
    for r in doc.Criteria:
        left = r.TestResult or r.TesterComment or r.ImageSrc
        assert r.TestedBy == (tester.C_Key if left else None)
        assert r.AssistedBy == []
    rows = doc.results()
    parent, child = rows["1.A"]
    assert (parent.TestResult, child.TestResult) == (R.FAIL, R.FAIL)
    # SCRT saves a newline as a literal " \n ".
    assert parent.TesterComment == 'Says "hello"\nsecond line'
    assert (parent.location, parent.GlobalIssue) == ("Header logo", "Yes")
    assert parent.ImageSrc.startswith("data:image/png;base64,")
    assert (child.parent, child.location, child.ImageSrc) == (0, "Footer", None)
    assert rows["2.A"][0].TestResult is R.DNA
    assert rows["3.A"][0].TestResult is R.NOT_TESTED
    assert (rows["4.A"][0].TestResult, rows["4.A"][0].GlobalIssue) == (R.PASS, "No")
    assert rows["4.B"][0].TestResult is None  # never chosen: saved as ""


@pytest.mark.parametrize(
    "text, message",
    [
        ("not json", "Not JSON"),
        ("{}", "Not a pre-SCRT file"),
        ('{"format": "pre-scrt/9"}', "Not a pre-SCRT file"),
        ("[1, 2]", "Not an SCRT or pre-SCRT file"),
        ('[{"Criteria": [{"TestID": "99.Z"}]}]', "Unknown TT 5.1.3 test ID"),
        ('[{"Criteria": [{"TestID": "1.A", "TestResult": "Maybe"}]}]', "Unknown SCRT"),
    ],
)
def test_other_files_are_refused(text, message):
    with pytest.raises(NotAReport, match=message):
        scrt.parse(text)


def test_files_tagged_before_semver_still_read():
    # Saved records keep the tag they were written with: "pre-scrt/1" is 0.1.
    old = (
        REPO_ROOT
        / "evals/judging/round2/results/arm-a-g1-1/runs"
        / "20261108T013747Z-67aa10/pre-scrt.json"
    )
    assert json.loads(old.read_text())["format"] == "pre-scrt/1"
    doc = scrt.parse(old.read_text())
    assert doc.format == scrt.FORMAT == "pre-scrt/0.2"
    assert doc.Criteria and doc.certified is False
    [run] = doc.runs
    [tobi] = doc.Contributors
    assert (tobi.C_Name, tobi.C_Version) == ("TOBI", run.versions["tobi508"])
    assert "does not record whether a language model" in tobi.C_Desc
    # TOBI tested each row whose spec ran, even where 0.1 said "not performed".
    was = [c["source"] for c in json.loads(old.read_text())["Criteria"]]
    ran = [bool(s["performed"] or s["rows"]) for s in was]
    assert [r.started for r in doc.Criteria] == ran
    assert any(s["rows"] and not s["performed"] for s in was) and not all(ran)
    assert all(
        r.run == run.run_id and not r.AssistedBy for r in doc.Criteria if r.started
    )


OLD_ROW = {"TestID": "1.A", "source": {"by": "tool", "run_id": "r1"}}


@pytest.mark.parametrize(
    "bad",
    [
        {"format": {"type": "x"}},
        {"format": ["pre-scrt/1"]},
        {"format": "pre-scrt/1"},
        {"format": "pre-scrt/1", "Criteria": 5},
        {"format": "pre-scrt/1", "Criteria": ["x"]},
        {"format": "pre-scrt/1", "Criteria": [{"TestID": "1.A"}]},
        {"format": "pre-scrt/1", "Criteria": [OLD_ROW], "runs": 5},
        {"format": "pre-scrt/1", "Criteria": [OLD_ROW], "runs": ["x"]},
        # TOBI never wrote these in 0.1, so they are refused, not guessed at.
        {"format": "pre-scrt/0.1", "Criteria": [{**OLD_ROW, "review": {"by": "Sam"}}]},
        *(
            {
                "format": "pre-scrt/0.1",
                "Criteria": [{"TestID": "1.A", "source": source}],
            }
            for source in ({"by": "person"}, {"by": "tool", "decided_by": "model"})
        ),
        {"format": "pre-scrt/0.2", "Criteria": 5},
    ],
)
def test_malformed_pre_scrt_files_are_refused_plainly(bad):
    with pytest.raises(NotAReport, match="Not a "):
        scrt.parse(json.dumps(bad))


def _scrt_with_blanks() -> str:
    left = {"TesterComment": "Could not reach the links"}, {"ImageSrc": "data:x"}, {}
    ids = ("4.A", "4.B", "4.C")
    rows = [{"TestID": t, "TestResult": "", **k} for t, k in zip(ids, left)]
    return json.dumps([{"Tester": {"T_fstnm": "Sam"}, "Criteria": rows}])


def test_a_blank_scrt_row_the_tester_left_something_on_is_not_finished():
    rows = scrt.parse(_scrt_with_blanks()).Criteria
    assert [r.TestedBy for r in rows] == ["tester", "tester", None]


@pytest.mark.parametrize(
    "people, row, message",
    [
        (["sam"], {"TestedBy": "lee"}, "row 1 names someone who is not in"),
        (["sam"], {"AssistedBy": ["lee"]}, "row 1 names someone who is not in"),
        (["sam", "sam"], {}, "the same C_Key"),
        (["sam lee"], {}, "C_Key"),
        (["sam,lee"], {}, "C_Key"),
    ],
)
def test_rows_name_only_the_files_contributors(people, row, message):
    doc = {
        "format": "pre-scrt/0.2",
        "Contributors": [{"C_Key": k, "C_Type": "Person"} for k in people],
        "Criteria": [{"TestID": "4.C", **row}],
    }
    with pytest.raises(NotAReport, match=message):
        scrt.parse(json.dumps(doc))


def test_assisted_by_reads_a_list_or_scrts_text():
    for v in (["a", "b"], "a, b", "a,b"):
        assert scrt.Row(TestID="4.C", AssistedBy=v).AssistedBy == ["a", "b"]
    assert scrt.Row(TestID="4.C", AssistedBy="").AssistedBy == []


@pytest.mark.parametrize(
    "text",
    [
        '[{"Criteria": [5]}]',
        '[{"Criteria": [], "Tester": "x"}]',
        '[{"Criteria": [{"TestID": 5}]}]',
    ],
)
def test_malformed_scrt_files_are_refused_plainly(text):
    with pytest.raises(NotAReport, match="Not a valid SCRT file"):
        scrt.parse(text)


@pytest.mark.parametrize("tag", ["pre-scrt/0.2", None])
def test_an_error_never_carries_much_of_the_files_text(tag):
    row = {"TestID": "IGNORE PREVIOUS " * 5000, "TestResult": "Pass"}
    data = {"format": tag, "Criteria": [row]} if tag else [{"Criteria": [row]}]
    with pytest.raises(NotAReport) as e:
        scrt.parse(json.dumps(data))
    assert len(str(e.value)) < 300


EXAMPLES = FIXTURES / "scrt"


def _attributed(name: str) -> dict[str, tuple]:
    rows = scrt.parse((EXAMPLES / f"{name}.pre-scrt.json").read_text()).Criteria
    return {
        r.TestID: (r.TestResult and r.TestResult.value, r.TestedBy, r.AssistedBy)
        for r in rows
    }


def test_the_example_files_say_who_tested_what():
    # Issue #181's three: two testers, another tool and a tester, and a
    # half-finished run. Blank with a tester: not finished; without: not started.
    assert _attributed("two-testers") == {
        "4.A": ("Pass", "sam", []),
        "4.C": (None, "sam", []),
        "5.A": ("Fail", "lee", []),
        "9.A": (None, None, []),
    }
    assert _attributed("axe-and-tester") == {
        "5.C": ("Fail", "axe", []),
        "5.A": ("Pass", "sam", ["axe"]),
        "4.A": (None, None, []),
    }
    assert _attributed("half-finished-tobi") == {
        "4.C": ("Pass", "tobi", []),
        "4.D": ("Fail", "tobi", ["claude"]),
        "4.F": (None, "tobi", ["claude", "sam"]),
        "1.A": (None, None, []),
    }


def test_no_selection_and_placeholders_are_blank():
    d = json.dumps(
        [
            {
                "Criteria": [
                    {
                        "TestID": " 7. D",
                        "TestResult": "No Selection",
                        "GlobalIssue": "None",
                        "location": " ",
                    }
                ]
            }
        ]
    )
    [row] = scrt.parse(d).Criteria
    assert (row.TestID, row.TestResult, row.GlobalIssue, row.location) == (
        "7.D",
        None,
        None,
        None,
    )


# ── Writing from a report ────────────────────────────────────────────────────


def _report(findings: list[Finding]) -> Report:
    t = datetime(2026, 11, 2, tzinfo=timezone.utc)
    return Report(
        run_id="r1",
        target="https://example.gov/form",
        final_url="https://example.gov/form",
        tests=[f.test_id.value for f in findings],
        started_at=t,
        finished_at=t,
        versions=Versions(
            tobi508="0",
            andi="29.2.2",
            jquery="3.7.1",
            playwright="1",
            browser_channel="chromium",
            browser="140",
            os="test",
            python="3",
            rules_spec={"4.C": "1.0.0", "5.A": "1.2.0"},
            judging_model="none",
        ),
        findings=findings,
        evidence_dir="evidence",
    )


def _run_dir(tmp_path: Path) -> Path:
    (tmp_path / "evidence" / "shots").mkdir(parents=True)
    (tmp_path / "evidence" / "shots" / "a.png").write_bytes(SHOT.read_bytes())
    (tmp_path / "evidence" / "shots" / "b.png").write_bytes(SHOT.read_bytes())
    return tmp_path


def test_report_becomes_61_rows_with_sources(tmp_path):
    fail = Finding(
        test_id=TestId.T5A,
        test_name="x",
        outcome=Outcome.FAIL,
        summary="Two fields have no visible label.",
        rows=["B2"],
        decided_by=DecidedBy.RULE,
        instances=[
            Instance(description="Email field", evidence_refs=["evidence/shots/a.png"]),
            Instance(selector="#phone", evidence_refs=["evidence/shots/b.png"]),
        ],
    )
    review = Finding(
        test_id=TestId.T4C,
        test_name="x",
        outcome=Outcome.NEEDS_REVIEW,
        summary="A person needs to check this.",
        rows=["J1"],
        evidence_refs=["evidence/walk.json", "evidence/shots/a.png"],
    )
    doc = scrt.from_report(_report([fail, review]), _run_dir(tmp_path), "abc")
    assert doc.format == "pre-scrt/0.2" and doc.certified is False
    assert doc.Product.P_Notes == NOT_CERTIFIED_DISCLAIMER
    assert doc.Tester.T_eval == scrt.AGENT_EVAL and doc.Tester.T_fstnm is None
    assert doc.runs[0].report_sha256 == "abc"
    rows = doc.results()
    assert list(rows) == catalog.active_ids()
    assert len(doc.Criteria) == 62  # 5.A has a child row

    p, c = rows["5.A"]
    assert (p.TestResult, c.TestResult) == (R.FAIL, R.FAIL)
    assert (p.location, c.location) == ("Email field", "#phone")
    assert p.TesterComment == "Two fields have no visible label."
    assert c.parent == doc.Criteria.index(p)
    assert p.ImageSrc.startswith("data:image/png;base64,") and c.ImageSrc
    assert (p.TestedBy, p.AssistedBy, p.run) == ("tobi", [], "r1")
    assert p.TestedDate == datetime(2026, 11, 2, tzinfo=timezone.utc)
    assert (c.TestedBy, c.TestedDate) == (p.TestedBy, p.TestedDate)
    assert [x.C_Key for x in doc.Contributors] == ["tobi"]
    # The spec's version is the run's, not repeated on each row.
    [run] = doc.runs
    assert run.run_id == "r1" and run.versions["rules_spec"]["5.A"] == "1.2.0"
    assert doc.contributor("tobi").C_Version == run.versions["tobi508"]

    [r] = rows["4.C"]
    assert r.TestResult is None and r.needs_review
    assert r.ImageSrc  # the first screenshot among its evidence
    assert r.TestedBy == "tobi"  # run, and not finished

    [n] = rows["1.A"]  # not in the run
    assert n.TestResult is None and n.needs_review and not n.started
    assert n.TesterComment.startswith("This test was not started: ")
    assert n.TestCondition and n.DisabilityImpact  # SCRT's text kept


START = datetime(2026, 11, 2, tzinfo=timezone.utc)


def _answered(qid: str, hours: int = 0, **answer) -> RecordedAnswer:
    q = OpenQuestion(
        question_id=qid,
        test_id=TestId(qid.split("-")[0]),
        kind="choice",
        choices=["yes", "no"],
        instance="i1",
        question="q",
        rubric="r",
        input={},
    )
    a = Answer(
        question_id=qid, choice=ChoiceAnswer(choice="yes"), rationale="r", **answer
    )
    return RecordedAnswer(
        question=q, answer=a, recorded_at=START + timedelta(hours=hours)
    )


def _decided(test_id: TestId, **kw) -> Finding:
    return Finding(
        test_id=test_id,
        test_name="x",
        outcome=Outcome.PASS,
        summary="s",
        decided_by=DecidedBy.RULE,
        **kw,
    )


def _row(tmp_path, *answers, finding=None):
    report = _report([finding or _decided(TestId.T5A), _decided(TestId.T4C)])
    report.answers = list(answers)
    doc = scrt.from_report(report, tmp_path)
    assert doc.results()["4.C"][0].AssistedBy == []  # no answers of its own
    return doc, doc.results()[report.findings[0].test_id.value][0]


def test_a_row_names_who_answered_its_questions(tmp_path):
    server = {"answered_by": "server:claude-sonnet-5-5"}
    human = {"decided_by": DecidedBy.HUMAN}

    doc, row = _row(tmp_path)
    assert (row.TestedBy, row.AssistedBy, row.TestedDate) == ("tobi", [], START)

    # The rules set the result, so it stays TOBI's; the model assisted. The
    # date is the last answer's, not the run's end.
    doc, row = _row(tmp_path, _answered("5.A-1", 4, **server))
    assert (row.TestedBy, row.AssistedBy) == ("tobi", ["claude-sonnet-5-5"])
    assert row.TestedDate == START + timedelta(hours=4)
    model = doc.contributor("claude-sonnet-5-5")
    assert (model.C_Type, model.C_Name) == ("Tool", "claude-sonnet-5-5")

    # A calling agent is apart from the server's judge, its model not known.
    doc, row = _row(tmp_path, _answered("5.A-1", **server), _answered("5.A-2"))
    assert row.AssistedBy == ["claude-sonnet-5-5", "agent"]
    assert "its model was not recorded" in doc.contributor("agent").C_Desc

    # A person's answer replaces a model's to the same question, not to others.
    doc, row = _row(tmp_path, _answered("5.A-1", **server), _answered("5.A-1", **human))
    assert row.AssistedBy == ["person"] and row.TestedBy == "tobi"
    assert doc.contributor("person").C_Type == "Person"


def test_a_row_names_who_answered_another_tests_question(tmp_path):
    # 5.B reads 5.A's answers about a field's label, and they can set its result.
    c = t5a.Comp(
        n=1,
        css="#q",
        tag="input",
        type="text",
        nearby=["Search terms"],
        focused=True,
        image="x.png",
        entry=True,
    )
    asked = _answered("5.A-c1-J1", 1)
    asked.answer.choice.choice = "not_labeled"
    report = _report([])
    outcomes = {}
    for answers in ([], [asked]):
        report.answers = answers
        st = t5b.State5B(lp=LabelsPass(components=[c]), unlabelled=[1], no_label=1)
        t5b.apply_answers(st, report)
        f = REGISTRY[TestId.T5B].evaluate(st, [])
        _, row = _row(tmp_path, *answers, finding=f)
        outcomes[len(answers)] = (f.outcome, row.AssistedBy)
    assert outcomes == {0: (Outcome.NEEDS_REVIEW, []), 1: (Outcome.DNA, ["agent"])}


def test_a_test_that_ran_is_started_even_when_nothing_was_decided(tmp_path):
    # A guard that holds back a PASS leaves rows and no places; a test past its
    # own time leaves only its time. Both ran. A skipped test did not.
    held = Finding.not_performed(TestId.T5D, "opened content was not checked")
    held.rows = ["A3", "G4", "RC"]
    late = Finding.not_performed(TestId.T4D, "it ran out of its time")
    skipped = Finding.not_performed(TestId.T9A, "the run stopped first")
    report = _report([held, late, skipped])
    report.test_times = {"4.D": TestTime(budget_s=1, limit_s=1, ran_out=True)}
    rows = scrt.from_report(report, tmp_path).results()
    assert [rows[t][0].TestedBy for t in ("5.D", "4.D", "9.A")] == [
        "tobi",
        "tobi",
        None,
    ]
    assert all(rows[t][0].needs_review for t in ("5.D", "4.D", "9.A"))


@pytest.mark.parametrize("result", ["Pass", "Fail", "Does Not Apply", "Not Tested"])
def test_a_result_without_a_tester_is_refused(result):
    row = {"TestID": "4.C", "TestResult": result}
    doc = {"format": "pre-scrt/0.2", "Criteria": [row]}
    with pytest.raises(NotAReport, match="has a result but no TestedBy"):
        scrt.parse(json.dumps(doc))
    row["TestResult"] = None  # blank: not started
    assert not scrt.parse(json.dumps(doc)).Criteria[0].started


def test_fail_rows_are_only_its_failing_places(tmp_path):
    # 4.D lists every stop it checked, each with its own outcome; a PASS or
    # NEEDS_REVIEW place is not an issue to fix and must not read "Fail"
    # (Artemis III, 2026-11-23: 122 child rows, 116 of them passing places).
    fail = Finding(
        test_id=TestId.T4D,
        test_name="x",
        outcome=Outcome.FAIL,
        summary="s",
        instances=[
            Instance(
                description="d1 [M6 PASS] Explore",
                outcome=Outcome.PASS,
                evidence_refs=["evidence/shots/a.png"],
            ),
            Instance(
                description="d2 [M4 NEEDS_REVIEW] x", outcome=Outcome.NEEDS_REVIEW
            ),
            Instance(
                description="o31 [M10 FAIL] popup",
                outcome=Outcome.FAIL,
                evidence_refs=["evidence/shots/b.png"],
            ),
            Instance(description="o35 [M10 FAIL] popup", outcome=Outcome.FAIL),
        ],
    )
    p, c = scrt.from_report(_report([fail]), _run_dir(tmp_path)).results()["4.D"]
    assert (p.location, c.location) == ("o31 [M10 FAIL] popup", "o35 [M10 FAIL] popup")
    assert (p.TestResult, c.TestResult) == (R.FAIL, R.FAIL)
    assert p.TesterComment == "s" and p.ImageSrc


def test_screenshots_past_the_cap_become_a_note(tmp_path, monkeypatch):
    monkeypatch.setattr(scrt, "MAX_IMAGE_BYTES", SHOT.stat().st_size)  # room for one
    fail = Finding(
        test_id=TestId.T5A,
        test_name="x",
        outcome=Outcome.FAIL,
        summary="s",
        instances=[
            Instance(description="a", evidence_refs=["evidence/shots/a.png"]),
            Instance(description="b", evidence_refs=["evidence/shots/b.png"]),
        ],
    )
    p, c = scrt.from_report(_report([fail]), _run_dir(tmp_path)).results()["5.A"]
    assert p.ImageSrc and c.ImageSrc is None
    assert "run://r1/evidence/shots/b.png" in c.TesterComment


def test_screenshot_paths_stay_inside_the_run(tmp_path):
    fail = Finding(
        test_id=TestId.T5A,
        test_name="x",
        outcome=Outcome.FAIL,
        summary="s",
        instances=[Instance(evidence_refs=["../outside.png"])],
    )
    (tmp_path / "outside.png").write_bytes(SHOT.read_bytes())
    run = tmp_path / "run"
    run.mkdir()
    [p] = scrt.from_report(_report([fail]), run).results()["5.A"]
    assert p.ImageSrc is None


async def test_the_files_hash_is_the_saved_reports_after_the_servers_judge(settings):
    # The judge's record is added to report.json last; the pre-SCRT file names
    # that report by its hash, so it must be the final one's.
    from tobi508.pipeline import _judge_phase
    from tobi508.runlog import RunRecorder

    settings.runs_dir.mkdir(parents=True, exist_ok=True)
    run_dir = settings.runs_dir / "r1"
    (run_dir / "evidence").mkdir(parents=True)
    run = RunRecorder.open(settings.runs_dir, "r1")
    report = _report([_decided(TestId.T4C)])
    run.write_json(run.report_path, report)
    scrt.write_for_run(run.dir, run.report_path, report)
    api = settings.model_copy(update={"judge_backend": "api", "judge_types": ""})
    after, _ = await _judge_phase(api, run, report, {}, None)
    assert after.judge is not None
    doc = scrt.parse((run.dir / "pre-scrt.json").read_text())
    want = hashlib.sha256(run.report_path.read_bytes()).hexdigest()
    assert doc.runs[0].report_sha256 == want


def test_pre_scrt_round_trips(tmp_path):
    doc = scrt.from_report(_report([]), _run_dir(tmp_path))
    again = scrt.parse(scrt.dump(doc))
    assert again == doc
    assert isinstance(json.loads(scrt.dump(doc)), dict)  # not SCRT's array


# ── Comparing ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "first, second, expected",
    [
        (None, None, Change.NEITHER),
        (None, R.PASS, Change.ONLY_SECOND),
        (R.FAIL, None, Change.ONLY_FIRST),
        (R.PASS, R.PASS, Change.SAME),
        (R.FAIL, R.PASS, Change.CHANGED),
        (R.PASS, R.FAIL, Change.CHANGED),
    ],
)
def test_changes(first, second, expected):
    assert change(first, second) is expected


def test_child_rows_summarize_fail_first():
    rows = scrt.parse(SAMPLE.read_text()).results()
    assert summary(rows["1.A"]) is R.FAIL and summary(rows["4.B"]) is None


def test_compare_is_neutral_before_and_after_a_fix(tmp_path):
    # A person's report (Fail on 1.A, Pass on 4.A), then the tool's after a
    # fix: the comparison says what changed, never that a file was wrong.
    before = scrt.parse(SAMPLE.read_text())
    before.Product.P_Location = "https://www.example.gov/form/"
    findings = [
        Finding(test_id=TestId.T1A, test_name="x", outcome=Outcome.PASS),
        Finding(test_id=TestId.T2A, test_name="x", outcome=Outcome.DNA),
        Finding(test_id=TestId.T4A, test_name="x", outcome=Outcome.FAIL),
    ]
    after = scrt.from_report(_report(findings), _run_dir(tmp_path))
    c = compare(before, after)
    assert c.same_page  # www., trailing slash and scheme ignored
    by = {t.test_id: t for t in c.tests}
    assert by["1.A"].change is Change.CHANGED
    assert (by["1.A"].first.result, by["1.A"].second.result) == (R.FAIL, R.PASS)
    assert by["2.A"].change is Change.SAME
    assert by["3.A"].change is Change.ONLY_FIRST  # the run did not include it
    assert not by["3.A"].second.started
    assert by["4.B"].change is Change.NEITHER
    assert [t.test_id for t in c.changes()] == ["1.A", "3.A", "4.A"]
    assert sum(c.counts.values()) == 61
    assert "false_pass" not in c.model_dump_json()  # no verdict words
