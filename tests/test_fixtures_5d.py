"""5.D (3.2.2-on-input) on custom fixtures (the Baseline Alignment TC10.C
cases are in test_baseline_cases.py; 5.D is a draft, registered by
tests/drafts.py), plus behavior tests that each page
does what it is meant to in Chrome. Expected outcomes live here, never in a
page."""

from __future__ import annotations

import json
import re

import pytest

from tobi508.checks import t5d
from tobi508.engine import first_match
from tobi508.models import TestId
from tobi508.observe import UNREAD, Effect, asked
from tobi508.pipeline import run_tt_tests

from .conftest import FIXTURES
from .drafts import drafts  # noqa: F401 (a fixture)
from .harness import instance_rows, run_check

TOLD = {"J1": {"choice": "told"}}
NOT_TOLD = {"J1": {"choice": "not_told"}}

# Scripted answers stand in for the calling agent (test data, never in a
# page). J1 "told" answers carry the quote the mechanical check looks for.
EXPECTED: dict[str, dict] = {
    # Row WK (5.D 1.7.0, step 6d): a script skips the second field in both
    # directions, so the walk wraps having reached 1 of the page's 2 fields
    # and 5.D filled in only that one: NEEDS REVIEW. f24 is the same page
    # without the script: 2 of 2, PASS.
    "f23-field-skipped-by-script": {
        "outcome": "NEEDS_REVIEW",
        "rows": [],
        "page_rows": ["WK"],
        "walk": (1, 2),
    },
    "f24-two-fields-all-reached": {"outcome": "PASS", "rows": [], "walk": (2, 2)},
    # Pass FO (5.D 1.13.0, #135 step 15): fields inside what a button opens
    # are filled on a load opened the same way; guard RC holds only what
    # 4.C's P8 walk did not reach.
    "f25-section-field-does-nothing": {"outcome": "PASS", "rows": []},
    "f26-section-select-sends-form": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": NOT_TOLD,
    },
    "f27-menu-of-links-and-a-field": {"outcome": "PASS", "rows": []},
    "f28-section-field-far-in-tab-order": {
        "outcome": "NEEDS_REVIEW",
        "rows": [],
        "page_rows": ["RC"],
    },
    "f01-jump-menu": {"outcome": "FAIL", "rows": ["M9"], "answers": NOT_TOLD},
    "f02-jump-menu-notice-before": {
        "outcome": "PASS",
        "rows": ["M8"],
        "answers": {
            "J1": {
                "choice": "told",
                "quote": "Pick a state from the list and its office page opens "
                "right away.",
            }
        },
    },
    "f03-submit-when-last-field-filled": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": NOT_TOLD,
    },
    # #137 (5.D 1.15.0, wording): a change that goes to the form's own
    # address with its fields sends the form, though no submit event fires
    # (the page's own log leaves with the page).
    "f33-change-sends-form-by-address": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": NOT_TOLD,
    },
    "f04-radio-opens-window": {"outcome": "FAIL", "rows": ["M9"], "answers": NOT_TOLD},
    "f05-phone-auto-advance": {
        "outcome": "FAIL",
        "rows": ["M9", "M9"],
        "answers": NOT_TOLD,
    },
    "f06-phone-auto-advance-notice": {
        "outcome": "PASS",
        "rows": ["M8", "M8"],
        "answers": {
            "J1": {
                "choice": "told",
                "quote": "the cursor jumps on to the next part",
            }
        },
    },
    "f07-checkbox-reveals-fields": {
        "outcome": "PASS",
        "rows": ["M11"],
        "answers": {"J2": {"choice": "content_only"}, "J1": {"choice": "not_told"}},
    },
    # 1.2.0: checking a box puts a panel over most of the window; J2's input
    # says how much changed (test_j2_says_how_much_of_the_window_changed).
    "f16-checkbox-shows-full-terms": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": {"J2": {"choice": "changes_context"}, "J1": {"choice": "not_told"}},
    },
    # D-21 (part D, 5.D 1.8.0): f16 inside a web component; the change
    # inside it is a change in the page.
    "f23-web-component-shows-full-terms": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": {"J2": {"choice": "changes_context"}, "J1": {"choice": "not_told"}},
    },
    "f08-autocomplete-list": {"outcome": "PASS", "rows": []},
    "f09-field-in-iframe": {"outcome": "FAIL", "rows": ["M9"], "answers": NOT_TOLD},
    "f10-zip-submits-when-valid": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": {"J3": {"choice": "value", "value": "20500"}, **NOT_TOLD},
    },
    "f11-jump-menu-notice-after": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": NOT_TOLD,
    },
    "f12-slider-reloads": {"outcome": "FAIL", "rows": ["M9"], "answers": NOT_TOLD},
    "f13-spinbutton-updates-total": {"outcome": "PASS", "rows": []},
    "f14-plain-form-controls": {"outcome": "PASS", "rows": []},
    # 1.4.0: focus is read again after 1,000 ms, so a handler that moves it a
    # moment after the field is left is seen (the first read is where the Tab
    # put it). Pages f17-f21; test_tab_away_says_which_read_counted.
    "f17-blur-moves-focus-now": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": NOT_TOLD,
    },
    # Two rows: the second field is reached through the first, whose jump
    # lands while it is being filled in (the replay passes through Name).
    "f18-blur-moves-focus-later": {
        "outcome": "FAIL",
        "rows": ["M9", "M9"],
        "answers": NOT_TOLD,
    },
    "f19-rerender-on-change": {"outcome": "FAIL", "rows": ["M9"], "answers": NOT_TOLD},
    "f20-blur-moves-focus-from-frame": {
        "outcome": "FAIL",
        "rows": ["M9", "M9"],
        "answers": NOT_TOLD,
    },
    # A message that appears after the field is left, focus where Tab put it.
    "f21-blur-checks-without-moving": {
        "outcome": "PASS",
        "rows": ["M11"],
        "answers": {"J2": {"choice": "content_only"}, "J1": {"choice": "not_told"}},
    },
    # Four filter boxes that each go to another page, one question for all.
    "f15-filter-checkboxes-navigate": {
        "outcome": "FAIL",
        "rows": ["M9", "M9", "M9", "M9"],
        "answers": NOT_TOLD,
    },
    # H-11: leaving the field only changes the #fragment: not a change of
    # context (before: reported as a navigation, J1 asked, FAIL on "not told").
    "f22-hash-change-on-blur": {"outcome": "PASS", "rows": []},
    # #137 step 35b (5.D 1.15.0). A filter whose request the recording cannot
    # answer shows the site's error and moves focus: what the answer would
    # have done is unknown (M16). Round 3's blog filters.
    "f29-filter-request-unanswered": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M16", "M16"],
    },
    # Focus on the field's own wrapper, or on the same field drawn again, is
    # not a move: the change is the content's (M11 on J2's answer).
    "f30-focus-on-own-wrapper": {
        "outcome": "PASS",
        "rows": ["M11", "M11"],
        "answers": {"J2": {"choice": "content_only"}, "J1": {"choice": "not_told"}},
    },
    "f31-focus-on-same-field-redrawn": {
        "outcome": "PASS",
        "rows": ["M11", "M11"],
        "answers": {"J2": {"choice": "content_only"}, "J1": {"choice": "not_told"}},
    },
    # Leaving the second box puts focus in the first, another box with the
    # same name: the box that was left is still there, so focus moved.
    "f38-leaving-jumps-to-same-name": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": NOT_TOLD,
    },
    # Choosing a state asks the site where to go; the copy has no answer and
    # nothing shows (the page ignores a failed request).
    "f39-unanswered-request-shows-nothing": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M16"],
    },
    # Leaving each field sends the same request whether or not it was filled in
    # (the site's own log), and nothing shows: not the field's change.
    "f47-visit-log": {"outcome": "PASS", "rows": []},
    # The request goes to one address, but what was filled in is in its body
    # (State) or a header (Note): not the request an untouched field sends.
    "f48-office-lookup-on-leave": {"outcome": "NEEDS_REVIEW", "rows": ["M16", "M16"]},
    # Choosing a state sends the request that leaving it sends anyway: one
    # more than an untouched field sends, and that one is the change's.
    "f49-visit-log-and-lookup": {"outcome": "NEEDS_REVIEW", "rows": ["M16"]},
    # A drop-down that shows its choice's page in a panel (a frame) below it:
    # the field and focus stay, so the change is content. Round 1's p01.
    "f40-select-loads-panel": {
        "outcome": "PASS",
        "rows": ["M11"],
        "answers": {"J2": {"choice": "content_only"}, "J1": {"choice": "not_told"}},
    },
    # The same, and the copy lacks the panel's page.
    "f41-select-loads-missing-panel": {"outcome": "NEEDS_REVIEW", "rows": ["M16"]},
    # A form inside a frame, drawn again after a value changes: the next Tab
    # starts at the top of the frame. The pattern Abby failed on round 2's 5340,
    # whose recording lacks the scripts that do it: focus is lost, M17.
    "f43-frame-redraw-loses-focus": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M17", "M17", "M17", "M17"],
        "answers": {"J2": {"choice": "content_only"}, "J1": {"choice": "not_told"}},
    },
    # Leaving the second box draws both rows again and puts focus in the first,
    # another box with the same name: the box that was left is gone from the
    # page, but focus is not on its new copy, so focus moved. Was PASS.
    "f44-order-rows-drawn-again": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": NOT_TOLD,
    },
    # Two drop-downs load one panel and the copy lacks both pages. The second
    # replaces one error page with another, so no frame's address changes; it
    # read as no change, and only State was left for a person.
    "f45-state-and-city-panel": {"outcome": "NEEDS_REVIEW", "rows": ["M16", "M16"]},
    # A day that only the Up and Down arrows change, with a panel: read as
    # f40 is, though the first key (Right) does nothing. Was a navigation.
    "f46-day-and-times-panel": {
        "outcome": "PASS",
        "rows": ["M11"],
        "answers": {"J2": {"choice": "content_only"}, "J1": {"choice": "not_told"}},
    },
    # A drop-down that takes its own frame to another page, field and all.
    "f42-select-in-frame-leaves": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "answers": NOT_TOLD,
    },
    # The filters and the feed drawn again replace the element Tab went to:
    # focus falls to the page, which is not focus moved to another control
    # (M17, a person looks). Round 2's SVS home. Leaving the last box goes to
    # the link after the filters, which the draw keeps: M11.
    "f32-filter-redraw-loses-focus": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M11", "M17"],
        "answers": {"J2": {"choice": "content_only"}, "J1": {"choice": "not_told"}},
    },
    # #167 (5.D 1.16.0): a field's handler opens a new panel and moves focus
    # into it after `await`, which cannot be traced to the field or the page:
    # a person looks (M19). Was FAIL (M9).
    "f36-await-opens-panel": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M19"],
        "answers": NOT_TOLD,
    },
    # A poll the page set at load moves focus once the box has a value: not
    # the page's own (a poll can read the field), so today's rows: FAIL.
    "f37-poll-moves-focus": {"outcome": "FAIL", "rows": ["M9"], "answers": NOT_TOLD},
    # The page reacts a fixed time after typing (#221), so a Tab pressed at once
    # always comes first and lands where the page was about to put focus.
    "f50-late-advance": {"outcome": "FAIL", "rows": ["M9"], "answers": NOT_TOLD},
}
HELPERS = {"f01-other", "f09-frame", "f20-frame", "f40-panel", "f42-frame", "f43-frame"}
# Pages a pop-up opens on by itself on a timer (#167): tested only with the
# fill held so the timer fires during it (HELD, below).
TIMED = {"f34-timed-popup-search", "f35-timed-popup-field-moves-focus"}
# Pages from other tests: no form fields at all. A small page: row A1 does
# not depend on page size, and the 100-link page cost a 50 s walk here.
REUSED = {"../4d/f01-background-change.html": {"outcome": "DNA", "rows": []}}


def test_every_fixture_is_listed():
    names = {p.stem for p in (FIXTURES / "5d").glob("*.html")}
    assert names == set(EXPECTED) | HELPERS | TIMED
    for n in names:
        assert re.fullmatch(r"f\d{2}-[a-z0-9-]+", n), n


@pytest.mark.parametrize("name", sorted(EXPECTED) + sorted(REUSED))
async def test_outcome(name, settings, server, drafts):  # noqa: F811
    e = EXPECTED.get(name) or REUSED[name]
    path = name if name.endswith(".html") else f"{name}.html"
    got = await run_check(
        settings, f"{server.base}/5d/{path}", TestId.T5D, e.get("answers")
    )
    f = got["finding"]
    assert (f.outcome.value, instance_rows(f)) == (e["outcome"], e["rows"]), (
        f.rationale,
        f.summary,
    )
    if "page_rows" in e:
        assert set(e["page_rows"]) <= set(f.rows), f.rows
    if "walk" in e:  # row WK's evidence: fields reached of fields counted
        r, c = e["walk"]
        assert f"Walk: reached {r} of {c} fields" in f.rationale, f.rationale
    if name in COVERS:
        # 1.2.0: J2's input gives the share of the window that changed (or a
        # new dialog or layer covers) and whether a new dialog is modal.
        [q] = [q for q in got["asked"] if q.question_id.endswith("-J2")]
        low, high = COVERS[name]
        share = int(q.input["covers_window"].rstrip("%"))
        assert low <= share <= high and q.input["modal"] is False, q.input


# ── A pop-up that opens by itself on a timer (#167, 5.D 1.16.0) ─────────────
# Round 1 p06 (Artemis III): a "Was this page helpful?" pop-up opens 5 s after
# load (on one load in ten) and takes focus; on a slow run it fired while 5.D
# typed in the search box, and 5.D blamed the box. A timer from load cannot be
# made to land in a fill on a busy machine (#151), so these tests hold 5.D's
# completion until just before the page's timer (`__popAt`, page time) for
# the first `attempts` fills; later fills run at their own pace (before the
# timer), as Artemis III's refill is clean on nine loads in ten.
HELD = {
    # The pop-up takes focus during the fill: not the field's; the refill on a
    # fresh load is clean: PASS (M14). Was FAIL (M9).
    ("f34-timed-popup-search", 1, 0.15): {"outcome": "PASS", "rows": []},
    # The pop-up takes focus during the fill on the refill too: a person
    # looks (M18). Was FAIL (M9).
    ("f34-timed-popup-search", 2, 0.15): {"outcome": "NEEDS_REVIEW", "rows": ["M18"]},
    # Typing a full code moves focus to the button (the field's change), and
    # the pop-up takes it after: still FAIL.
    ("f35-timed-popup-field-moves-focus", 1, 0.6): {"outcome": "FAIL", "rows": ["M9"]},
    # The pop-up first, then the refill shows the field's own move: FAIL.
    ("f35-timed-popup-field-moves-focus", 1, 0.15): {"outcome": "FAIL", "rows": ["M9"]},
}


def _hold_fill(monkeypatch, attempts: int, lead_s: float) -> None:
    """Hold 5.D's first `attempts` completions until `lead_s` before the
    page's pop-up timer fires."""
    import asyncio

    orig = t5d.observe
    held = {"n": 0}

    async def observe(s, quiet_ms, act, own, *a, **k):
        if own is not None and k.get("submits") and held["n"] < attempts:
            held["n"] += 1
            left = await s.page.evaluate(
                "() => (window.__popAt || 0) - performance.now()"
            )
            if left / 1000 > lead_s:
                await asyncio.sleep(left / 1000 - lead_s)
        return await orig(s, quiet_ms, act, own, *a, **k)

    monkeypatch.setattr(t5d, "observe", observe)


@pytest.mark.parametrize("case", sorted(HELD), ids=lambda c: f"{c[0]}-{c[1]}-{c[2]}")
async def test_timed_popup(case, monkeypatch, settings, server, drafts):  # noqa: F811
    name, attempts, lead = case
    e = HELD[case]
    _hold_fill(monkeypatch, attempts, lead)
    url = f"{server.base}/5d/{name}.html?held={attempts}-{lead}"
    got = await run_check(settings, url, TestId.T5D, NOT_TOLD)
    f = got["finding"]
    assert (f.outcome.value, instance_rows(f)) == (e["outcome"], e["rows"]), (
        f.rationale,
        f.summary,
    )


# Fixture -> the range J2's covers_window must fall in (percent).
COVERS = {
    "f16-checkbox-shows-full-terms": (51, 100),
    "f07-checkbox-reveals-fields": (0, 49),
}


async def test_f15_one_question_for_a_list_of_alike_fields(
    settings,
    server,
    drafts,  # noqa: F811
):
    """Post-round 1 fix 15: alike fields in a list are asked about once, and
    the one answer decides each of them (an instance per field)."""
    url = f"{server.base}/5d/f15-filter-checkboxes-navigate.html"
    out = await run_tt_tests(settings, url, [TestId.T5D])
    qs = [q for q in out.report.open_questions if q.test_id is TestId.T5D]
    assert len(qs) == 1, [q.question_id for q in qs]
    [q] = qs
    assert len(q.also_instances) == 3
    assert [f["label"] for f in q.input["fields"]] == [
        "Active",
        "Future",
        "Past",
        "Inactive",
    ]
    assert q.input["before"] == "Mission status"


# ── The pages behave as designed (plain Chrome, no tool) ─────────────────────


@pytest.fixture
async def page(browser, settings, server):
    ctx = await browser.new_context()
    p = await ctx.new_page()

    async def open_(name: str):
        await p.goto(f"{server.base}/5d/{name}.html")
        await p.wait_for_load_state("load")
        return p

    yield open_
    await ctx.close()


async def test_f01_jump_menu_navigates_on_arrow_down(page):
    p = await page("f01-jump-menu")
    await p.focus("#state")
    async with p.expect_navigation():
        await p.keyboard.press("ArrowDown")
    assert p.url.endswith("f01-other.html?state=al")


async def test_f03_submits_only_when_every_field_is_filled(page):
    p = await page("f03-submit-when-last-field-filled")
    await p.focus("#topic")
    await p.keyboard.type("Test")
    await p.keyboard.press("Tab")  # change fires; name and email empty
    assert "f03" in p.url
    await p.fill("#name", "Test")
    await p.fill("#email", "test@example.gov")
    await p.focus("#topic")
    await p.keyboard.type("x")
    async with p.expect_navigation():
        await p.keyboard.press("Tab")
    assert "f01-other.html" in p.url


async def test_f04_choosing_yes_opens_a_window(page):
    p = await page("f04-radio-opens-window")
    await p.focus("#no")
    async with p.context.expect_page():
        await p.keyboard.press("ArrowDown")  # selects Yes


async def test_f05_full_area_code_moves_focus(page):
    p = await page("f05-phone-auto-advance")
    await p.focus("#p1")
    await p.keyboard.type("123")
    assert await p.evaluate("document.activeElement.id") == "p2"


async def test_f07_checkbox_reveals_mailing_fields(page):
    p = await page("f07-checkbox-reveals-fields")
    assert await p.is_hidden("#mstreet")
    await p.focus("#diff")
    await p.keyboard.press("Space")
    assert await p.is_visible("#mstreet")


async def test_f10_submits_only_on_a_valid_zip(page):
    p = await page("f10-zip-submits-when-valid")
    await p.focus("#zip")
    await p.keyboard.type("Test")
    await p.keyboard.press("Tab")
    assert "f10" in p.url
    assert await p.evaluate("!document.getElementById('zip').checkValidity()")
    await p.fill("#zip", "")
    await p.focus("#zip")
    await p.keyboard.type("20500")
    async with p.expect_navigation():
        await p.keyboard.press("Tab")


async def test_f12_slider_arrow_navigates(page):
    p = await page("f12-slider-reloads")
    await p.focus("#min")
    async with p.expect_navigation():
        await p.keyboard.press("ArrowRight")
    assert p.url.endswith("min=20")


async def test_f13_spinbutton_updates_total_only(page):
    p = await page("f13-spinbutton-updates-total")
    await p.focus("#qty")
    await p.keyboard.press("ArrowUp")
    assert await p.text_content("#total") == "Total: 2 copies"
    assert "f13" in p.url


# ── Rules on recorded evidence (rows no page triggers reliably) ──────────────


def _inst(**kw) -> t5d.Inst5D:
    field = t5d.Field5D(n=1, index=0, path_key="#f", css_path="#f", control="select")
    attempt = kw.pop("attempt", {})
    return t5d.Inst5D(
        id="f1",
        field=field,
        info={"label": "State", "before": "Choosing a state  takes you to its page."},
        attempts=[t5d.Attempt(**attempt)] if attempt is not None else [],
        **kw,
    )


def _row(inst: t5d.Inst5D) -> str:
    return first_match(t5d.INSTANCE_ROWS, inst).id


NAV = {"complete": [Effect(kinds=["navigation"])], "completed": True}


def test_rows_on_recorded_evidence():
    assert _row(_inst(arrived=False, attempt=None)) == "M1"
    assert _row(_inst(attempt={"completed": False})) == "M2"
    assert _row(_inst(attempt=NAV)) == "J1?"
    # J1's quote is checked against the text before the field, whitespace and
    # case aside; a quote that is not there is not a notice.
    told = {"choice": "told", "quote": "choosing a state takes you to its PAGE."}
    assert _row(_inst(attempt=NAV, j1=told)) == "M8"
    made_up = {"choice": "told", "quote": "You will be redirected."}
    assert _row(_inst(attempt=NAV, j1=made_up)) == "M10"
    assert _row(_inst(attempt=NAV, j1={"choice": "unsure"})) == "M10"
    assert _row(_inst(attempt=NAV, j1={"choice": "not_told"})) == "M9"
    content = {
        "complete": [Effect(kinds=["dom"], mutations=3)],
        "outside_changed": True,
    }
    assert _row(_inst(attempt=content)) == "M13"  # J2 not answered yet
    assert _row(_inst(attempt=content, j2={"choice": "unsure"})) == "M13"
    assert _row(_inst(attempt=content, j2={"choice": "content_only"})) == "M11"
    taken = {"choice": "changes_context"}
    assert _row(_inst(attempt=content, j2=taken)) == "J1?"
    assert _row(_inst(attempt=content, j2=taken, j1={"choice": "not_told"})) == "M9"
    # 1.2.0, row M15: content_only for a change over most of the window, or
    # a modal dialog, is left for a person, never PASS.
    only = {"choice": "content_only"}
    wide = {**content, "cover": {"changed": 0.7, "layer": 0.0, "modal": False}}
    modal = {**content, "cover": {"changed": 0.1, "layer": 0.2, "modal": True}}
    small = {**content, "cover": {"changed": 0.1, "layer": 0.0, "modal": False}}
    assert _row(_inst(attempt=wide, j2=only)) == "M15"
    assert _row(_inst(attempt=modal, j2=only)) == "M15"
    assert _row(_inst(attempt=small, j2=only)) == "M11"
    # Page noise during the action, and only DOM changes: unreliable.
    noisy = {
        "complete": [Effect(kinds=["dom"], mutations=2, noise=3)],
        "outside_changed": True,
    }
    assert _row(_inst(attempt=noisy)) == "M1"
    # Nothing happened.
    assert _row(_inst(attempt={"complete": [Effect()], "completed": True})) == "M14"


def test_rejected_value_asks_j3_then_stands_when_unsure():
    rejected = {
        "complete": [Effect()],
        "completed": True,
        "rejected": True,
        "value": "Test",
    }
    assert _row(_inst(attempt=rejected)) == "M3"
    assert _row(_inst(attempt=rejected, j3={"choice": "unsure"})) == "M14"


# ── 1.4.0: the second read of where focus landed ─────────────────────────────


def _attempts(settings, run_id: str) -> dict[str, dict]:
    """Each field's last attempt, by field name, from the run's evidence."""
    [path] = (settings.runs_dir / run_id / "evidence").glob("*5d*.json")
    out = {}
    for inst in json.loads(path.read_text())["instances"]:
        if inst.get("attempts"):
            out[inst["field"]["name"]] = inst["attempts"][-1]
    return out


async def test_tab_away_says_which_read_counted(settings, server, drafts):  # noqa: F811
    # A jump half a second after the field is left: the first read finds focus
    # on the next field, the 1,000 ms read finds it on "Back to top", and the
    # second one counts.
    got = await run_check(
        settings,
        f"{server.base}/5d/f18-blur-moves-focus-later.html",
        TestId.T5D,
        NOT_TOLD,
    )
    name = _attempts(settings, got["run_id"])["Name"]
    assert name["leave_read"] == "after_wait" and name["leave_expected"] is False
    assert name["focus_first"]["name"] == "Email"
    assert name["focus_after_leave"]["name"] == "Back to top"
    # No jump: both reads agree.
    got = await run_check(
        settings,
        f"{server.base}/5d/f21-blur-checks-without-moving.html",
        TestId.T5D,
        EXPECTED["f21-blur-checks-without-moving"]["answers"],
    )
    name = _attempts(settings, got["run_id"])["Name"]
    assert name["leave_read"] == "immediate" and name["leave_expected"] is True


async def test_a_navigation_carrying_the_form_reads_as_sending_it(
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 item 7: the request is the evidence that stays, so the sentence
    says the form was sent, not only that the page went elsewhere."""
    got = await run_check(
        settings,
        f"{server.base}/5d/f33-change-sends-form-by-address.html",
        TestId.T5D,
        NOT_TOLD,
    )
    text = " ".join(i.plain or "" for i in got["finding"].instances)
    assert "sends the form" in text, text


class _Request:
    def __init__(self, method="GET", body=None, **headers):
        self.url, self.method = "https://a.gov/next", method
        self.post_data_buffer, self.headers = body, headers


def test_what_a_request_asked_is_all_of_it():
    """Row M16: what was typed can travel in the body or a header."""
    assert asked(_Request()) == asked(_Request())
    assert asked(_Request("POST", b"s=md")) == asked(_Request("POST", b"s=md"))
    assert asked(_Request("POST", b"s=md")) != asked(_Request("POST", b"s="))
    assert asked(_Request(note="Test")) != asked(_Request(note="none"))
    assert asked(_Request("POST")) == UNREAD


def test_requests_sent_anyway_are_counted():
    """Row M16: one more than the untouched field sends is the change's, and
    a request that could not be read matches nothing."""
    assert t5d._all_among(["a"], ["a", "b"])
    assert not t5d._all_among(["a", "a"], ["a"])
    assert not t5d._all_among(["a", "b"], ["a"])
    assert not t5d._all_among([UNREAD], [UNREAD])
