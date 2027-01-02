"""What to show a person about one run, apart from how it looks (#184).

`view` turns a run's report into plain records: which tests come first, the
words for each result, the places to check with the question to settle for
each (ask.py), and their pictures. resultspage.py draws them as HTML and
runmarkdown.py as Markdown; another look (a hosted service's) can draw the same
records.

Every string is on one line, without control characters (person.printable),
but still text from tested pages: whoever draws it must escape it. Pictures
are only files that exist inside the run's own folder. No outcome is decided
here.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from tobi508 import ask, catalog
from tobi508.explain import (
    BRIEF_PLACES,
    QUIET,
    place_text,
    summary_text,
    tool_coverage,
)
from tobi508.models import (
    REVIEW_HEAD,
    Answer,
    Finding,
    Instance,
    OpenQuestion,
    Outcome,
    Report,
    TestId,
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
# What a picture shows, by its file's name. The first that fits is used.
CAPTIONS = (
    (re.compile(r"4d/.*-on$"), "Focus is on this element"),
    (re.compile(r"4d/.*-on-marked$"), "Focus is on this element, which TOBI outlined"),
    (re.compile(r"4d/.*-off$"), "For comparison, focus is on the next element"),
    (re.compile(r"4d/.*-before$"), "Before focus got here"),
    (re.compile(r"4d/.*-diff$"), "What differs between those two"),
    (re.compile(r"4f-order"), "The order of keyboard focus, numbered by TOBI"),
    (re.compile(r"5a-l-\d+$"), "The field, with keyboard focus"),
    (re.compile(r"4a-page$"), "The page"),
    (re.compile(r"-before$"), "Before"),
    (re.compile(r"-after$"), "After"),
)
CHECK = "What to check"
# The start of a summary that only says the test is not finished, which the
# result and the list of what to check say.
_WAITING = re.compile(
    r"^This test is not finished yet: \d+ questions? about it (?:is|are) still open\."
    f"|^{re.escape(REVIEW_HEAD)}"
)
# The judge's enlarged copy of a small picture (t4d.judge_copy).
_ENLARGED = re.compile(r"-x\d+(?=\.png$)")
UNFINISHED = (
    "This run is not finished: an LLM is still answering its questions, or it "
    "stopped before it finished. Some results below may still change."
)
_BELOW = " (Each place below says what was found there.)"


@dataclass
class Picture:
    path: str  # relative to the run's folder
    caption: str


@dataclass
class Place:
    text: str  # empty for a question about the page as a whole
    pictures: list[Picture] = field(default_factory=list)
    facts: list[tuple[str, str]] = field(default_factory=list)  # what TOBI recorded
    unsure: list[str] = field(default_factory=list)  # why the LLM was unsure


@dataclass
class PlaceList:
    """Places with the same thing to say about them, and the questions a
    person settles for each (none for places that failed)."""

    title: str
    asks: tuple[ask.Ask, ...]
    first: list[Place]
    more: list[Place]  # the rest, when there are many


@dataclass
class Test:
    id: str
    name: str  # with its WCAG criteria and test ID
    short_name: str
    condition: str
    summary: str  # empty when the result and the places say it all
    places: list[PlaceList]  # those that failed, then those to check
    quiet: list[Place]  # passed or did not apply
    coverage: str  # what TOBI does for this test
    links: list[tuple[str, str]]  # W3C topic, address

    @property
    def quiet_label(self) -> str:
        n = len(self.quiet)
        other = "other " if self.places else ""
        return f"{n} {other}place{'s' if n != 1 else ''} passed or did not apply"


@dataclass
class Group:
    outcome: Outcome
    word: str
    tests: list[Test]


@dataclass
class RunView:
    disclaimer: str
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


def finished(run_dir: Path) -> bool:
    """False while the server's judge still answers: the report is written
    before it and again after. A run with no step log is taken as finished."""
    try:
        steps = (run_dir / "steps.jsonl").read_text("utf-8")
    except OSError:
        return True
    return '"step":"run_end"' in steps


def _pictures(run_dir: Path, refs: Iterable[str], name: str = "") -> list[Picture]:
    """The pictures among evidence paths (relative to the run, or run://
    links to this same run), once each, in order. `name` is the element when
    they go with 4.D's question: then without the picture of what differs,
    which also marks the next element's ring."""
    root = run_dir.resolve()
    paths: dict[str, None] = {}
    for ref in refs:
        path = ref.removeprefix(f"{SCHEME}{run_dir.name}/")
        if "://" in path or Path(path).suffix.lower() not in IMAGES:
            continue
        # A person sees the picture itself, not the judge's enlarged copy.
        original = _ENLARGED.sub("", path)
        path = original if (root / original).is_file() else path
        target = (root / path).resolve()
        if target.is_relative_to(root) and target.is_file():
            paths[path] = None
    names = {str(Path(p).with_suffix("")) for p in paths}
    # The same picture with TOBI's own outline on it, and the page before
    # focus came: for the LLM, which sees no page around them.
    extra = {n + "-marked" for n in names} | {
        n.removesuffix("-off") + "-before" for n in names if n.endswith("-off")
    }
    if name:
        extra |= {n for n in names if n.endswith("-diff")}
    kept = [p for p in paths if str(Path(p).with_suffix("")) not in extra]
    out = []
    for n, path in enumerate(kept, 1):
        stem = str(Path(path).with_suffix(""))
        caption = next((c for p, c in CAPTIONS if p.search(stem)), "Screenshot")
        if name:
            caption = caption.replace("on this element", f"on {name}")
        if len(kept) > 1:
            caption = f"{n} of {len(kept)}. {caption}"
        out.append(Picture(path, caption))
    return out


def _waiting(r: Report, f: Finding) -> list[tuple[OpenQuestion, str]]:
    """What is still to be judged: questions nobody answered, and those an LLM
    (the server's judge or a calling agent) was unsure about, with its reasons."""
    waiting = [(q, "") for q in r.open_questions if q.test_id == f.test_id]
    latest = {a.question.question_id: a for a in r.answers}
    for a in latest.values():
        choice = a.answer.choice
        if choice and choice.choice == "unsure" and a.question.test_id == f.test_id:
            waiting.append((a.question, choice.reasons or a.answer.rationale))
    answers = _in_force(r)
    return [
        (q, why)
        for q, why in waiting
        if len(ask.settled_by_another(q, answers)) <= len(q.also_instances)
    ]


def _in_force(r: Report) -> dict[str, Answer]:
    return {a.question.question_id: a.answer for a in r.answers}


def to_settle(r: Report, f: Finding) -> list[str]:
    """The test's questions for a person, each once, the first to settle
    first."""
    by_place: dict[str, list[OpenQuestion]] = {}
    for q, _ in _waiting(r, f):
        for i in (q.instance, *q.also_instances):
            by_place.setdefault(i, []).append(q)
    found = (
        ask.named(a, qs[0]).question for qs in by_place.values() for a in ask.asks(qs)
    )
    return list(dict.fromkeys(found))


def _about(q: OpenQuestion, i: Instance) -> int | None:
    """Which of the question's places this is (0 for its first), or None. An
    instance's description starts with its id; a form's fields are "f1.1",
    "f1.2"."""
    found = re.match(r"(\S+) \[", i.description or "")
    ids = [q.instance, *q.also_instances]
    if not found:
        return None
    if found[1] in ids:
        return ids.index(found[1])
    form, _, n = found[1].rpartition(".")
    return int(n) - 1 if form in ids and n.isdecimal() else None


def _check(
    r: Report, f: Finding, run_dir: Path, left: list[Instance]
) -> dict[tuple[ask.Ask, ...], list[Place]]:
    """What a person has to settle: each place with its question, so that the
    two are read together, and places with the same question under one."""
    asked = _waiting(r, f)
    answers = _in_force(r)
    settled = {q.question_id: ask.settled_by_another(q, answers) for q, _ in asked}
    out: dict[tuple[ask.Ask, ...], list[Place]] = {}
    places: dict[str, list[Place]] = {q.question_id: [] for q, _ in asked}
    for i in left:
        mine = [
            (q, n)
            for q, _ in asked
            if (n := _about(q, i)) is not None and n not in settled[q.question_id]
        ]
        text = place_text(i)
        p = Place(
            _sentence(ask.without_the_question(text) if mine else text),
            _pictures(
                run_dir,
                i.evidence_refs + [x for q, n in mine for x in ask.pictures(q, n)],
                next((x for q, _ in mine if (x := ask.element(q))), ""),
            ),
            list(dict.fromkeys(x for q, n in mine for x in ask.facts(q, n))),
        )
        out.setdefault(ask.asks(q for q, _ in mine), []).append(p)
        for q, _ in mine:
            places[q.question_id].append(p)
    for q, why in asked:
        about = places[q.question_id]
        if not about:  # the page as a whole
            about = [Place("", _pictures(run_dir, q.evidence_paths), ask.facts(q))]
            out.setdefault((ask.ask(q),), []).extend(about)
        for p in about:
            p.unsure += [printable(why)] if why else []
        # A question about one element can name it.
        key = (ask.ask(q),)
        if ask.element(q) and len(about) == 1 and out.get(key) == about:
            out[(ask.named(key[0], q),)] = out.pop(key)
    return out


def _summary(f: Finding, listed: bool) -> str:
    """The summary without what the result and the lists under it say."""
    text = summary_text(f).replace(_BELOW, "")
    for i in f.instances:  # summary_text leaves out only the first places
        if i.plain and f.outcome not in QUIET:
            text = text.replace(i.plain, "", 1)
    text = re.sub(r" {2,}", " ", text).strip()
    if listed:
        text = ask.without_open(_WAITING.sub("", text)).strip()
    return for_person(text)


def _test(r: Report, f: Finding, run_dir: Path) -> Test:
    tid = f.test_id.value

    def places(found: list[Instance]) -> list[Place]:
        return [
            Place(_sentence(place_text(i)), _pictures(run_dir, i.evidence_refs))
            for i in found
        ]

    def listed(title: str, asks: tuple, found: list[Place]) -> list[PlaceList]:
        first, more = found[:BRIEF_PLACES], found[BRIEF_PLACES:]
        return [PlaceList(title, asks, first, more)] if found else []

    # In a test that passed, a place with no result of its own passed too.
    settled = f.outcome in QUIET
    loud = [i for i in f.instances if not settled and i.outcome not in QUIET]
    quiet = [i for i in f.instances if settled or i.outcome in QUIET]
    # A failed test can also have places still to check, which did not fail.
    # A place with no result of its own has the test's.
    failed = [i for i in loud if (i.outcome or f.outcome) is Outcome.FAIL]
    check = [i for i in loud if (i.outcome or f.outcome) is not Outcome.FAIL]
    lists = listed("Where it failed", (), places(failed))
    for asks, found in _check(r, f, run_dir, check).items():
        lists += listed(CHECK, asks, found)
    return Test(
        id=tid,
        name=catalog.display_name(tid),
        short_name=catalog.plain_name(tid),
        condition=printable(catalog.tests()[tid]["condition"]),
        summary=_summary(f, any(x.title == CHECK for x in lists)),
        places=lists,
        quiet=places(quiet),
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
        disclaimer=r.disclaimer,
        run_id=run_dir.name,
        address=where,
        link=where if urlsplit(where).scheme in ("http", "https") else None,
        facts=[
            ("Tested", when(r.started_at)),
            *([("Compared with", others)] if others else []),
            ("Browser", browser),
            ("Run", run_dir.name),
            ("Kept until", f"{until}; a later run deletes it"),
        ],
        errors=([] if finished(run_dir) else [UNFINISHED])
        + [for_person(e) for e in r.errors],
        again=[c for c in (command(c) for c in r.follow_up_calls) if c],
        groups=[
            Group(o, word, tests)
            for o, word in GROUPS
            if (tests := [_test(r, f, run_dir) for f in r.findings if f.outcome is o])
        ],
    )
