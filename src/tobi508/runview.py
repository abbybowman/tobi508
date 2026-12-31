"""What to show a person about one run, apart from how it looks (#184).

`view` turns a run's report into plain records: which tests come first, the
words for each result, the places to check, their pictures, and the questions
left to settle. resultspage.py draws them as HTML and runmarkdown.py as
Markdown; another look (a hosted service's) can draw the same records.

Every string is on one line, without control characters (person.printable),
but still text from tested pages: whoever draws it must escape it. Pictures
are only files that exist inside the run's own folder. No outcome is decided
here.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from tobi508 import catalog
from tobi508.explain import (
    BRIEF_PLACES,
    QUIET,
    place_text,
    summary_text,
    tool_coverage,
)
from tobi508.models import (
    Finding,
    Instance,
    OpenQuestion,
    Outcome,
    Report,
    TestId,
    unsure_by_server,
)
from tobi508.person import command, for_person, printable
from tobi508.resources.runs import SCHEME
from tobi508.runlog import expires_at

# Pictures that may be shown. Not SVG, which can hold script.
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif"}
# Each result's words, in the order a person reads them.
GROUPS = (
    (Outcome.FAIL, "Failed"),
    (Outcome.NEEDS_REVIEW, "Needs a person"),
    (Outcome.PASS, "Passed"),
    (Outcome.DNA, "Does not apply"),
    (Outcome.NOT_TESTED, "Not tested"),
)
QUESTIONS_LABEL = "Questions to settle, as written for a model ({n})"
# What 4.D's pictures show, by the end of their file names.
CAPTIONS = {
    "-on": "With keyboard focus",
    "-on-marked": "With keyboard focus, element outlined",
    "-off": "After focus moved on",
    "-diff": "What changed",
}


@dataclass
class Picture:
    path: str  # relative to the run's folder
    caption: str


@dataclass
class Place:
    text: str
    pictures: list[Picture] = field(default_factory=list)


@dataclass
class PlaceList:
    title: str
    first: list[Place]
    more: list[Place]  # the rest, when there are many


@dataclass
class Question:
    text: str
    rubric: str
    unsure: str  # why the judge model was unsure; empty when nobody answered
    pictures: list[Picture] = field(default_factory=list)


@dataclass
class Test:
    id: str
    name: str  # with its WCAG criteria and test ID
    short_name: str
    condition: str
    summary: str
    partly: str
    places: list[PlaceList]  # those that failed, then those to check
    quiet: list[Place]  # passed or did not apply
    questions: list[Question]
    coverage: str  # what TOBI does for this test
    links: list[tuple[str, str]]  # W3C topic, address

    @property
    def quiet_label(self) -> str:
        n = len(self.quiet)
        return f"{n} place{'s' if n != 1 else ''} that passed or did not apply"


@dataclass
class Group:
    outcome: Outcome
    word: str
    tests: list[Test]


@dataclass
class RunView:
    run_id: str
    address: str
    link: str | None  # the address, when it is a web address
    facts: list[tuple[str, str]]
    errors: list[str]
    again: list[str]  # options that would finish more tests
    groups: list[Group]

    def in_order(self) -> list[tuple[Test, Group]]:
        """Every test in Trusted Tester order, as SCRT lists them."""
        order = {t.value: n for n, t in enumerate(TestId)}
        found = [(t, g) for g in self.groups for t in g.tests]
        return sorted(found, key=lambda x: order[x[0].id])


def _sentence(text: str) -> str:
    text = for_person(text)
    return text[:1].upper() + text[1:]


def when(t: datetime) -> str:
    return t.astimezone().strftime("%Y-%m-%d %H:%M")


def address(r: Report) -> str:
    return printable(r.final_url or r.target)


def load(run_dir: Path) -> Report | str:
    """The run's report, or why there is none to show."""
    path = run_dir / "report.json"
    if not path.is_file():
        return "Still running, or stopped before it finished"
    try:
        return Report.model_validate_json(path.read_text("utf-8"))
    except (OSError, ValueError):
        return "Its report cannot be read by this version of TOBI"


def _pictures(
    run_dir: Path, refs: Iterable[str], skip: Iterable[str] = ()
) -> list[Picture]:
    """The pictures among evidence paths (relative to the run, or run://
    links to this same run), once each, in order."""
    root = run_dir.resolve()
    paths: dict[str, None] = {}
    for ref in refs:
        path = ref.removeprefix(f"{SCHEME}{run_dir.name}/")
        if "://" in path or Path(path).suffix.lower() not in IMAGES:
            continue
        target = (root / path).resolve()
        if path not in skip and target.is_relative_to(root) and target.is_file():
            paths[path] = None
    out = []
    for n, path in enumerate(paths, 1):
        stem = Path(path).stem
        end = max((e for e in CAPTIONS if stem.endswith(e)), key=len, default="")
        caption = CAPTIONS.get(end, "Screenshot")
        if len(paths) > 1:
            caption = f"{n} of {len(paths)}: {caption}"
        out.append(Picture(path, caption))
    return out


def _questions(r: Report, f: Finding, run_dir: Path) -> list[Question]:
    """What is still to be judged: questions nobody answered, and those the
    judge model was unsure about, with its reasons."""
    waiting: list[tuple[OpenQuestion, str]] = [
        (q, "") for q in r.open_questions if q.test_id == f.test_id
    ]
    unsure = set(unsure_by_server(r))
    for a in r.answers:
        if a.question.question_id in unsure and a.question.test_id == f.test_id:
            chosen = a.answer.choice.reasons if a.answer.choice else ""
            waiting.append((a.question, chosen or a.answer.rationale))
    refs = [ref for i in f.instances for ref in i.evidence_refs]
    shown = {p.path for p in _pictures(run_dir, refs)}
    return [
        Question(
            printable(q.question),
            printable(q.rubric),
            printable(why),
            _pictures(run_dir, q.evidence_paths, shown),
        )
        for q, why in waiting
    ]


def _test(r: Report, f: Finding, run_dir: Path) -> Test:
    tid = f.test_id.value

    def places(found: list[Instance]) -> list[Place]:
        return [
            Place(_sentence(place_text(i)), _pictures(run_dir, i.evidence_refs))
            for i in found
        ]

    def listed(title: str, found: list[Instance]) -> list[PlaceList]:
        first, more = places(found[:BRIEF_PLACES]), places(found[BRIEF_PLACES:])
        return [PlaceList(title, first, more)] if found else []

    # In a test that passed, a place with no result of its own passed too.
    settled = f.outcome in QUIET
    loud = [i for i in f.instances if not settled and i.outcome not in QUIET]
    quiet = [i for i in f.instances if settled or i.outcome in QUIET]
    # A failed test can also have places still to check, which did not fail.
    # A place with no result of its own has the test's.
    failed = [i for i in loud if (i.outcome or f.outcome) is Outcome.FAIL]
    check = [i for i in loud if (i.outcome or f.outcome) is not Outcome.FAIL]
    return Test(
        id=tid,
        name=catalog.display_name(tid),
        short_name=catalog.plain_name(tid),
        condition=printable(catalog.tests()[tid]["condition"]),
        summary=for_person(summary_text(f)),
        partly=for_person(f.partly_checked) + "." if f.partly_checked else "",
        places=listed("Where it failed", failed) + listed("What to check", check),
        quiet=places(quiet),
        questions=_questions(r, f, run_dir),
        coverage=printable(tool_coverage(tid)),
        links=[
            (Path(urlsplit(url).path).stem.replace("-", " "), url)
            for url in catalog.understanding_urls(tid)
        ],
    )


def view(r: Report, run_dir: Path, ttl_hours: float) -> RunView:
    where = address(r)
    until = when(expires_at(run_dir, ttl_hours))
    browser = f"{r.versions.browser_channel} {r.versions.browser or ''}".strip()
    others = ", ".join(printable(p.url) for p in r.other_pages)
    return RunView(
        run_id=run_dir.name,
        address=where,
        link=where if urlsplit(where).scheme in ("http", "https") else None,
        facts=[
            ("Page", where),
            ("Tested", when(r.started_at)),
            ("Compared with", others or "No other pages"),
            ("Browser", browser),
            ("Run", run_dir.name),
            ("Kept until", f"{until}; a later run deletes it"),
        ],
        errors=[for_person(e) for e in r.errors],
        again=[c for c in (command(c) for c in r.follow_up_calls) if c],
        groups=[
            Group(o, word, tests)
            for o, word in GROUPS
            if (tests := [_test(r, f, run_dir) for f in r.findings if f.outcome is o])
        ],
    )
