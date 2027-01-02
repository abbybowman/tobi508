"""9.C matches by what components do (t9c_functions.py): what it matches, and
what it asks, on pages whose names cannot give the answer away. Rules before
any answer; no judge runs here."""

import asyncio
import json
import math
import time
from types import SimpleNamespace

import pytest

from tobi508.checks import t9c
from tobi508.checks.base import OUT_OF_BUDGET_MSG
from tobi508.checks.t9c_functions import AndiPage, Comp
from tobi508.models import TestId
from tobi508.pipeline import evidence_name

from .harness import run_shared, run_tests

SKIP = ("Skip to main content", "Skip to main content")

# case -> (tested page, other page,
#          functions that must be matched with the same name,
#          {(name here, name there)} to ask about: same function, other name,
#          {(names here, names there)} left for a person: function not known)
CASES = {
    # The TT's own example (p. 44, Note 1): the arrow goes to another address
    # on each page and does the same thing.
    "tt-page-4-and-5": (
        "d1-page4",
        "d2-page5",
        [],
        {("Go to page 3", "Go to page 4"), ("Go to page 5", "Go to page 6")},
        set(),
    ),
    "next-same-name": (
        "u1-next-story",
        "u2-next-story-same-name",
        ["next page"],
        set(),
        set(),
    ),
    "next-renamed": (
        "u1-next-story",
        "u3-next-story-renamed",
        [],
        {("Next page", "Continue")},
        set(),
    ),
    "skip-and-top-other-ids": (
        "u4-skip-main",
        "u5-skip-content",
        ["jump to the main content", "jump to the top"],
        set(),
        set(),
    ),
    "skip-renamed": (
        "u4-skip-main",
        "u6-skip-renamed",
        [],
        {("Skip to main content", "Open the story")},
        set(),
    ),
    "cards-other-items": (
        "u7-cards",
        "u8-cards-other-items",
        ["open its own item"],
        set(),
        set(),
    ),
    "cards-renamed": (
        "u7-cards",
        "u9-cards-renamed",
        [],
        {("Go to this item", "View")},
        set(),
    ),
    # Each title names its own item: a consistent pattern, nothing to ask.
    "card-titles": (
        "u10-card-titles",
        "u11-card-titles-other-items",
        [],
        set(),
        set(),
    ),
    # A repeated component in the pages' own content.
    "callout-renamed": (
        "u12-callout",
        "u13-callout-renamed",
        [],
        {("Apply now", "Start here")},
        set(),
    ),
    # ... but links in running text are worded for their sentence.
    "links-in-sentences": (
        "g1-body-links",
        "g2-body-links-reworded",
        [],
        set(),
        set(),
    ),
    # Only a click shows what these do.
    "copy-same-name": (
        "u14-copy",
        "u16-copy-same-name",
        [],
        set(),
        set(),
    ),
    "copy-renamed": (
        "u14-copy",
        "u15-copy-renamed",
        [],
        {("Copy link", "Get address")},
        set(),
    ),
    # type="reset" says it: no click needed.
    "reset-renamed": (
        "u22-reset",
        "u23-reset-renamed",
        [],
        {("Clear search text", "Start over")},
        set(),
    ),
    # Clearing an empty field changes nothing: the click needs text in it.
    "reset-and-scripted-clear": (
        "u22-reset",
        "u24-scripted-clear",
        ["clear q"],
        set(),
        set(),
    ),
    # The menu's words also stand in the first page's own content.
    "menu-words-on-page": (
        "u25-menu-words-on-page",
        "u26-menu",
        [],
        {("Topics", "Subjects")},
        set(),
    ),
    "off-screen-until-scrolled": (
        "u27-off-screen",
        "u28-off-screen-other-page",
        [],
        {("Share", "Send")},
        set(),
    ),
    # The bar slides in, and is visible, only once the page is scrolled.
    "bar-on-scroll-renamed": (
        "u29-bar-on-scroll",
        "u30-bar-on-scroll-renamed",
        [],
        {("Share this story", "Pass it on")},
        set(),
    ),
    # What opens is icons: only their accessible names say anything.
    "icon-menu-renamed": (
        "u31-icon-menu",
        "u32-icon-menu-renamed",
        [],
        {("Share", "Spread the word")},
        set(),
    ),
    "card-buttons-other-items": (
        "u33-card-buttons",
        "u34-card-buttons-other-items",
        [],
        set(),
        set(),
    ),
    "card-buttons-renamed": (
        "u33-card-buttons",
        "u35-card-buttons-renamed",
        [],
        {("Download", "Save files")},
        set(),
    ),
    # The two pagers' labels differ; the next page is the next page.
    "next-in-other-block": (
        "u36-pager-label",
        "u37-pager-other-label",
        [],
        {("Next page", "Onward")},
        set(),
    ),
    # The address carries the page shared, so it differs on every page.
    "share-this-page-renamed": (
        "u38-social",
        "u39-social-b",
        [],
        {("Share on Social", "Tell your friends")},
        set(),
    ),
    # One link; a spacing class on its list differs.
    "styled-link-renamed": (
        "u40-styled-link",
        "u41-styled-link-renamed",
        [],
        {("Follow us", "Our Social page")},
        set(),
    ),
    # A card's picture and another list's title: two components.
    "picture-and-title-link": (
        "u42-picture-link",
        "u43-title-link",
        [],
        set(),
        set(),
    ),
    # A script does what the other page's known control does.
    "scripted-next-renamed": (
        "u44-part-3",
        "u45-part-3",
        [],
        {("Next page", "Onward")},
        set(),
    ),
    "scripted-submit-renamed": (
        "u46-submit",
        "u47-scripted-submit",
        [],
        {("Sign up", "Join")},
        set(),
    ),
    "scripted-share-renamed": (
        "u38-social",
        "u48-social-c",
        [],
        {("Share on Social", "Tell your friends")},
        set(),
    ),
    # The other page has nothing left that it could match: not clicked.
    "nothing-left-to-match": (
        "u17-no-effect",
        "u49-nothing-left",
        [],
        set(),
        set(),
    ),
    # Nothing shows what these do: a person decides, whatever the names.
    "no-effect-other-name": (
        "u17-no-effect",
        "u18-no-effect-other-name",
        [],
        set(),
        {("Boost", "Lift")},
    ),
    "no-effect-same-name": (
        "u17-no-effect",
        "u19-no-effect-same-name",
        [],
        set(),
        set(),
    ),
    # Unclear on one page only: it may be the other page's unmatched button.
    "no-effect-and-copy": (
        "u17-no-effect",
        "u14-copy",
        [],
        set(),
        {("Boost", "Copy link")},
    ),
    "copy-and-no-effect": (
        "u14-copy",
        "u17-no-effect",
        [],
        set(),
        {("Copy link", "Boost")},
    ),
    # Known limit: the code gives two addresses and no "next".
    "onward-link-no-clue": (
        "u20-onward-no-clue",
        "u21-onward-no-clue-renamed",
        [],
        set(),
        set(),
    ),
}


# Not clicked: the same control on both pages, or nothing left to match.
NOT_CLICKED = {
    "no-effect-same-name": ("Boost", 2),
    "copy-same-name": ("Copy link", 2),
    "nothing-left-to-match": ("Boost", 1),
}


# For the judge eval (evals/judge_eval.py): the cases that ask, with the
# outcome a right answer gives. J2's pages first: what the clicks showed is
# one job under two names, or two jobs.
EVAL = (
    {
        "files-menu-renamed": ("u50-files", "u51-files-renamed", "FAIL"),
        "menus-of-different-things": ("u50-files", "u52-projects", "PASS"),
        "button-on-each-card-renamed": ("v11-each-file", "v12-each-file-b", "FAIL"),
        "video-button-on-each-card-renamed": (
            "v14-each-video",
            "v15-each-video-b",
            "FAIL",
        ),
        "buttons-on-cards-of-different-things": (
            "v11-each-file",
            "v13-each-person",
            "NEEDS_REVIEW",  # L3r, whatever J2 says
        ),
    }
    | {
        case: (*CASES[case][:2], outcome)
        for outcome, cases in {
            "PASS": ["tt-page-4-and-5"],
            "FAIL": [
                "next-renamed",
                "skip-renamed",
                "cards-renamed",
                "callout-renamed",
                "copy-renamed",
                "reset-renamed",
                "menu-words-on-page",
                "off-screen-until-scrolled",
                "bar-on-scroll-renamed",
                "icon-menu-renamed",
                "card-buttons-renamed",
                "next-in-other-block",
                "share-this-page-renamed",
                "styled-link-renamed",
                "scripted-next-renamed",
                "scripted-submit-renamed",
                "scripted-share-renamed",
            ],
        }.items()
        for case in cases
    }
)


async def read(settings, server, here, there, tests=("9.C",)):
    """(the run's state for 9.C, its report) before any question is answered."""
    res = await run_shared(
        settings,
        f"{server.base}/9x/{here}.html",
        [TestId(t) for t in tests],
        [f"{server.base}/9x/{there}.html"],
    )
    assert res.errors == [], res.errors
    ev = settings.runs_dir / res.run_id / "evidence" / evidence_name(TestId.T9C)
    return t9c.State9C.model_validate_json(ev.read_text()), res.report


def asked(st):
    first = lambda m: tuple(cs[0].andi_name for cs in t9c._sides(st, m))  # noqa: E731
    return {first(m) for m in st.matches if m.names == "differ"}, {
        first(u) for u in st.unclear
    }


@pytest.mark.parametrize("case", sorted(CASES))
async def test_function_first(case, settings, server):
    here, there, same, ask, person = CASES[case]
    st, report = await read(settings, server, here, there)
    assert asked(st) == (ask, person)
    matched = {m.function for m in st.matches if m.names == "same"}
    assert set(same) <= matched, matched
    (f,) = report.findings
    assert f.outcome.value == ("NEEDS_REVIEW" if ask or person else "PASS"), f.rows
    if case in NOT_CLICKED:
        name, n = NOT_CLICKED[case]
        got = [c for p in st.pages for c in p.comps if c.andi_name == name]
        assert len(got) == n and not any(c.result for c in got)


J2_SAME = {"choice": "pairs", "same_pairs": [[1, 1]]}


@pytest.mark.parametrize(
    ("answers", "outcome", "rows"),
    [
        # One control under two names, as a click shows it: then J1.
        ({"J2": J2_SAME, "J1": {"choice": "inconsistent"}}, "FAIL", {"C4"}),
        ({"J2": {"choice": "none"}}, "PASS", set()),
        (
            {"J2": {"choice": "pairs", "maybe_pairs": [[1, 1]]}},
            "NEEDS_REVIEW",
            {"L3"},
        ),
        ({"J2": {"choice": "unsure"}}, "NEEDS_REVIEW", {"L3"}),
        # Not in the lists, or "pairs" with none: no answer.
        (
            {"J2": {"choice": "pairs", "same_pairs": [[1, 7]]}},
            "NEEDS_REVIEW",
            {"L3"},
        ),
        ({"J2": {"choice": "pairs"}}, "NEEDS_REVIEW", {"L3"}),
    ],
)
async def test_what_clicks_showed_is_asked_without_names(
    answers, outcome, rows, settings, server
):
    asked_first: list = []
    got = await run_tests(
        settings,
        f"{server.base}/9x/u50-files.html",
        ["9.C"],
        {"9.C": answers},
        other_pages=[f"{server.base}/9x/u51-files-renamed.html"],
        asked=asked_first,
    )
    (q,) = asked_first
    assert q.question_id.endswith("-J2")
    shown = json.dumps(q.input)
    assert "Deck plan" in shown and "Timetable" in shown
    assert "Downloads" not in shown and "Get the papers" not in shown
    f = got["9.C"]
    assert f.outcome.value == outcome, f.rows
    assert rows <= {r.rpartition(":")[2] for r in f.rows}, f.rows


async def test_what_the_run_opened_before_is_not_clicked_again(settings, server):
    """5.A opens the tested page's menu (reveal.py); 9.C reads what appeared
    there and clicks only the other page's."""
    pages = "u25-menu-words-on-page", "u26-menu"
    alone, _ = await read(settings, server, *pages)
    beside, _ = await read(settings, server, *pages, tests=("5.A", "9.C"))
    shows = lambda st: [  # noqa: E731
        c.result["shows"] for p in st.pages for c in p.comps if c.result
    ]
    assert shows(alone) == shows(beside) and len(shows(alone)) == 2
    assert "kinds" not in next(c.result for c in beside.pages[0].comps if c.result)


def _page(n: int, *names: str) -> AndiPage:
    return AndiPage(
        n=n,
        ran=True,
        url=f"https://x.test/{n}",
        comps=[
            Comp(k=k, css=f"#b{k}", role="button", andi_name=x, act={"build": x})
            for k, x in enumerate(names)
        ],
    )


async def _clicked(monkeypatch, n: int, deadline: float = math.inf):
    """9.C's clicks on two pages of `n` buttons each, none of which does a
    thing, and how many ran at once."""
    now, most = 0, 0

    async def press(*_a, **_k):
        nonlocal now, most
        now += 1
        most = max(most, now)
        await asyncio.sleep(0)
        now -= 1
        return {"kinds": []}

    monkeypatch.setattr(t9c, "press", press)
    st = t9c.State9C(
        pages=[_page(0, *(f"a{i}" for i in range(n))), _page(1, *"bc")],
    )
    ctx = SimpleNamespace(
        cache={},
        pages=[SimpleNamespace(n=1, har_sha=None, new_page=None)],
        new_page=None,
        quiet_ms=0,
        clicks_at_once=3,
    )
    ctx.out_of_time = lambda record: (
        time.monotonic() > deadline and not record.append(OUT_OF_BUDGET_MSG)
    )
    await t9c.click(ctx, st)
    t9c.match(st)
    return st, most


async def test_clicks_run_three_at_once_and_stop_at_twenty(monkeypatch):
    st, most = await _clicked(monkeypatch, 5)
    assert (st.clicks, most, st.incomplete) == (7, 3, [])
    st, _ = await _clicked(monkeypatch, 25)
    assert st.clicks == 22 and "Only 20 of the 25" in st.incomplete[0]


async def test_out_of_time_is_never_a_pass(monkeypatch):
    st, _ = await _clicked(monkeypatch, 2, deadline=0)
    assert st.clicks == 0 and st.incomplete
    st.unclear.clear()  # even with nothing else left open
    f = t9c.evaluate(st, [])
    assert (f.outcome.value, f.rows[-1]) == ("NEEDS_REVIEW", "G3")
