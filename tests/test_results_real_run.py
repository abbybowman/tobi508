"""What a person reads about a real run (#184): one fixture page through the
pipeline with no judge, then the results page's records, the Markdown and the
command's summary. test_resultspage.py builds its reports by hand, so only a
run shows the file names, summaries and question order the checks write."""

from __future__ import annotations

import re

import pytest

from tobi508 import cli, runmarkdown, runview
from tobi508.models import Answer, ChoiceAnswer, Outcome, TestId
from tobi508.pipeline import answer_questions

from .harness import run_shared

TESTS = [TestId(t) for t in ("4.D", "5.B", "5.C", "5.D")]
ADDS = "If the change takes over the page"


@pytest.fixture
async def run(settings, server):
    """Three small checkboxes; ticking one adds a Remove button."""
    url = f"{server.base}/5a/f22-filter-adds-remove-buttons.html"
    return await run_shared(settings, url, TESTS)


def _tests(settings, run_id: str) -> dict[str, runview.Test]:
    d = settings.runs_dir / run_id
    v = runview.view(runview.load(d), d, 24)
    return {t.id: t for g in v.groups for t in g.tests}


async def _answer(settings, run, j: str, choice: str) -> None:
    sent = [
        Answer(
            question_id=q.question_id,
            choice=ChoiceAnswer(choice=choice, reasons="it adds a button"),
            rationale="scripted",
            seen="scripted: the picture was not opened",
        )
        for q in run.report.open_questions
        if q.question_id.startswith("5.D-") and q.question_id.endswith(j)
    ]
    assert sent
    res = await answer_questions(settings, run.run_id, sent)
    assert res.errors == [] and res.rejected == []


async def test_what_a_person_reads(settings, run):
    d = settings.runs_dir / run.run_id
    tests = _tests(settings, run.run_id)

    # 4.D: the page with and without focus, never TOBI's own outline or the
    # judge's enlarged copies.
    places = [p for x in tests["4.D"].places for p in x.first]
    assert [len(p.pictures) for p in places] == [2, 2, 2]
    for p in places:
        assert "Focus is on" in p.pictures[0].caption
        assert "For comparison" in p.pictures[1].caption
    shots = [x.path for p in places for x in p.pictures]
    assert list(d.glob("evidence/shots/4d/*-x?.png"))  # the run does have them
    assert not [x for x in shots if re.search(r"marked|diff|-x\d", x)]

    # 5.D: the two questions once, over all three fields, in the order the
    # spec settles them.
    [asked] = tests["5.D"].places
    assert len(asked.first) == 3
    first, second = (a.question for a in asked.asks)
    assert first == "Does the change take over the page?"
    assert second.startswith(ADDS)

    # The same in Markdown, whose every picture is there.
    text = runmarkdown.write(runview.view(runview.load(d), d, 24), d).read_text("utf-8")
    assert text.count("#### Does the change take over the page?") == 1
    pictures = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)
    assert pictures and all((d / p).is_file() for p in pictures)

    # The command says what to check, not only that something is open.
    shown = re.sub(r"\s+", " ", cli.summary(run, d))
    assert "still open" not in shown
    assert 'When keyboard focus is on "Earth", can you see that it is?' in shown
    assert "Does the change take over the page? And 1 more question." in shown
    assert "Does each label make clear what to enter" in shown


async def test_the_words_for_5d_say_what_the_rules_do(settings, run):
    """A change that only adds something passes, though no text on the page
    says that it will happen: what its question tells a person."""
    await _answer(settings, run, "J1", "not_told")
    await _answer(settings, run, "J2", "content_only")
    report = runview.load(settings.runs_dir / run.run_id)
    [f] = [f for f in report.findings if f.test_id is TestId("5.D")]
    assert f.outcome is Outcome.PASS


async def test_5d_does_not_ask_about_a_warning_that_cannot_matter(settings, run):
    await _answer(settings, run, "J1", "unsure")
    await _answer(settings, run, "J2", "content_only")
    report = runview.load(settings.runs_dir / run.run_id)
    [f] = [f for f in report.findings if f.test_id is TestId("5.D")]
    assert runview.to_settle(report, f) == []  # J1 is unsure, and not needed
