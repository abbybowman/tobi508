"""4.E (3.2.1-on-focus) on custom fixtures (no ACT rule covers 3.2.1), plus
rules unit tests for rows no page triggers reliably. Expected outcomes live
here, never in a page."""

from __future__ import annotations

import re

import pytest

from tobi508.browser import new_context
from tobi508.checks import t4e
from tobi508.models import Outcome, TestId
from tobi508.traverse import INIT_JS, open_session

from .conftest import FIXTURES
from .harness import instance_rows, run_check

EXPECTED: dict[str, dict] = {
    "f01-new-window-on-focus": {"outcome": "FAIL", "rows": ["M5"]},
    "f02-navigate-on-focus": {"outcome": "FAIL", "rows": ["M4"]},
    "f03-focus-moves-to-help": {"outcome": "FAIL", "rows": ["M6"]},
    "f04-blur-on-focus": {"outcome": "FAIL", "rows": ["M7"]},
    # 4.E 1.7.0: the same inside a web component (it was WK, NEEDS REVIEW).
    "f15-blur-on-focus-in-web-component": {"outcome": "FAIL", "rows": ["M7"]},
    "f05-listbox-delegates-focus": {"outcome": "PASS", "rows": []},
    "f06-menu-and-tooltip-on-focus": {"outcome": "PASS", "rows": []},
    "f07-signup-dialog-on-focus": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "choice": "changes_context",
    },
    "f08-help-bubble-on-focus": {
        "outcome": "PASS",
        "rows": ["M10"],
        "choice": "content_only",
    },
    # F-08 (part D, 4.E 1.5.0): a dialog that opens inside a web component or
    # inside a frame is a dialog too; before, both were PASS.
    "f13-dialog-in-web-component-on-focus": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "choice": "changes_context",
    },
    "f14-dialog-in-frame-on-focus": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "choice": "changes_context",
    },
    # The open notice and the sign-up dialog share their nearest 6 ancestors:
    # a key that stops at 6 levels took the sign-up dialog for the notice.
    "f09-dialog-beside-open-notice": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "choice": "changes_context",
    },
    # 1.2.0: a tips panel over most of the window, not marked modal; J1's
    # input says how much it covers (test_j1_says_how_much_a_dialog_covers).
    "f10-tips-panel-covers-window": {
        "outcome": "FAIL",
        "rows": ["M9"],
        "choice": "changes_context",
    },
    # F-06: only the #fragment changes on focus: not a change of context.
    # The first page is the review's (location.hash). Before the fix the
    # fragment change was a "navigation" (M4), and the walk read old focus
    # events again because it counted them per address with the fragment (M6).
    "f11-hash-change-on-focus": {"outcome": "PASS", "rows": []},
    "f12-pushstate-on-focus": {"outcome": "PASS", "rows": []},
    # Row WK (1.5.0, step 6d): a script moves focus past link 2 in both
    # directions, so no pass ever stops on it: 4.E checked 3 of the page's 4
    # elements and may not say PASS ("each element we could reach").
    # f14 is the nearest page that must still PASS: a trap in the search
    # field, and Shift+Tab from the end reaches the 3 elements behind it, so
    # every element was reached by some pass.
    "f13-link-skipped-by-script": {
        "outcome": "NEEDS_REVIEW",
        "rows": [],
        "page_rows": ["WK"],
        "walk": (3, 4),
    },
    "f14-trap-other-pass-reaches-the-rest": {
        "outcome": "PASS",
        "rows": [],
        "walk": (5, 5),
    },
    # 1.8.0 (step 6g): what a menu opened is Tabbed through (4.C's P8).
    # Opening it is activation, not focus; a link inside that navigates when
    # it gets focus fails like any other.
    "f16-menu-focuses-first-item": {"outcome": "PASS", "rows": [], "not": ["RC"]},
    "f17-menu-link-navigates-on-focus": {"outcome": "FAIL", "rows": ["M4"]},
    # 1.11.0 (#135; Abby 2026-11-28): a list that stays open, its options
    # reached by Tab only after other stops (round 3's SDE "All"): the onward
    # Tabs reach them, so guard RC lets the PASS stand...
    "f21-menu-options-reached-late": {"outcome": "PASS", "rows": [], "not": ["RC"]},
    # ...and an option that goes to another page on focus fails.
    "f22-menu-option-navigates-on-focus": {"outcome": "FAIL", "rows": ["M4"]},
    # A modal dialog keeping focus inside it (TT p. 23, 4.F HtT 3) is not
    # focus moving on its own; a field inside it that sends focus elsewhere
    # in the dialog still is (1.8.0; round 2's Search, Bootstrap's trap).
    "f18-modal-dialog-keeps-focus": {"outcome": "PASS", "rows": [], "not": ["RC"]},
    "f19-modal-dialog-field-jumps": {"outcome": "FAIL", "rows": ["M6"]},
    # Step 24 (1.9.0; plan after round 3, cause 14): an application changes
    # its address on its own 2.5 s after load, among the walk's first presses.
    # The control replay waits until the same time after its load as the
    # original step was read, so the change is the page's own (M2), not
    # focus. Before: M3, the control having waited only 2 s from a replay
    # that skips the walk's draw wait. Still NEEDS REVIEW: the walk left the
    # page, so the rest of it was not checked (G3).
    "f20-navigates-by-itself-after-load": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M2"],
        "page_rows": ["G3"],
    },
}
HELPERS = {"f02-other", "f22-other"}
# Pages from other tests that prove a "not an instance" rule for 4.E.
REUSED = {
    "../no_trap.html": {"outcome": "PASS", "rows": []},
    # A field that swallows Tab: focus never moves, no signal.
    "../4c/f04-field-swallows-tab.html": {"outcome": "PASS", "rows": []},
    # 1.8.0: 4.C's opened-content pages. A plain menu is not held by RC; a
    # control the walk did not reach holds RC; a trigger that opens nothing
    # holds RV.
    "../4c/f47-menu-opens-plain.html": {"outcome": "PASS", "rows": [], "not": ["RC"]},
    # 1.11.0 (#135): reached by the onward Tabs, no change on focus.
    "../4c/f49-panel-unreached-control.html": {
        "outcome": "PASS",
        "rows": [],
        "not": ["RC"],
    },
    "../4c/f50-trigger-opens-nothing.html": {
        "outcome": "NEEDS_REVIEW",
        "rows": [],
        "page_rows": ["RV"],
    },
}


def test_every_fixture_is_listed():
    names = {p.stem for p in (FIXTURES / "4e").glob("*.html")}
    assert names == set(EXPECTED) | HELPERS
    for n in names:
        assert re.fullmatch(r"f\d{2}-[a-z0-9-]+", n), n


@pytest.mark.parametrize("name", sorted(EXPECTED) + sorted(REUSED))
async def test_outcome(name, settings, server):
    e = EXPECTED.get(name) or REUSED[name]
    path = name if name.endswith(".html") else f"{name}.html"
    got = await run_check(
        settings, f"{server.base}/4e/{path}", TestId.T4E, e.get("choice")
    )
    f = got["finding"]
    assert (f.outcome.value, instance_rows(f)) == (e["outcome"], e["rows"]), (
        f.rationale,
        f.summary,
    )
    if "page_rows" in e:
        assert set(e["page_rows"]) <= set(f.rows), f.rows
    for row in e.get("not", []):
        assert row not in f.rows, (row, f.rows, f.rationale)
    if "walk" in e:
        # Row WK's evidence, not only its sentence: elements reached against
        # elements counted (the finding's rationale records them).
        reached, counted = e["walk"]
        assert f"Walk: reached {reached} of {counted}" in f.rationale, f.rationale
        if e["outcome"] == "NEEDS_REVIEW":
            assert f"reached {reached} of the {counted} elements" in f.summary
    if name in COVERS:
        # 1.2.0: J1's input gives the dialog's share of the window and whether
        # it is modal, read from the DOM (checked on this run's questions).
        [q] = got["asked"]
        low, high = COVERS[name]
        share = int(q.input["dialog"]["covers_window"].rstrip("%"))
        assert low <= share <= high and q.input["dialog"]["modal"] is False, q.input


# Fixture -> the range its dialog's covers_window must fall in (percent).
COVERS = {"f10-tips-panel-covers-window": (51, 100), "f08-help-bubble-on-focus": (0, 4)}


# ── Rules on recorded evidence (rows no page triggers reliably) ──────────────


def _state(**inst) -> t4e.State4E:
    base = dict(
        id="e1",
        pass_name="P1",
        step=2,
        key="Tab",
        keys=["Tab", "Tab"],
        target={"css_path": "#x", "role": "link", "name": "X"},
        signal=t4e.Signal(kind="navigation"),
    )
    return t4e.State4E(
        p1={"end": "navigation"},
        p2={"end": "wrap"},
        stops=3,
        inventory=3,
        instances=[t4e.Inst4E(**{**base, **inst})],
    )


@pytest.mark.parametrize(
    ("inst", "outcome", "row"),
    [
        ({"unreliable": True}, Outcome.NEEDS_REVIEW, "M1"),
        ({"reproduced": True, "timed": True}, Outcome.NEEDS_REVIEW, "M2"),
        ({"reproduced": False}, Outcome.NEEDS_REVIEW, "M3"),
        ({"reproduced": None}, Outcome.NEEDS_REVIEW, "R?"),
        ({"reproduced": True, "timed": False}, Outcome.FAIL, "M4"),
        (
            {"reproduced": True, "signal": t4e.Signal(kind="dialog")},
            Outcome.NEEDS_REVIEW,
            "J1?",
        ),
        (
            {
                "reproduced": True,
                "signal": t4e.Signal(kind="dialog"),
                "j1": {"choice": "unsure", "reasons": "", "decided_by": "model"},
            },
            Outcome.NEEDS_REVIEW,
            "M11",
        ),
    ],
)
def test_rows_on_recorded_evidence(inst, outcome, row):
    f = t4e.evaluate(_state(**inst), [])
    assert f.outcome is outcome and f"e1:{row}" in f.rows, (f.rows, f.summary)


def test_timed_redirect_is_a_note_not_an_instance():
    f = t4e.evaluate(_state(reproduced=True, timed=True), [])
    assert "goes to another page on its own" in f.summary
    assert f.instances == []


async def test_focus_pulled_back_by_the_element_left_is_not_an_instance(
    settings, act_server
):
    """ACT f5ea9fd3: a button refocuses itself on blur. That is 4.C's trap; the
    element receiving focus did not initiate it (spec section 3)."""
    import json

    case = next(
        c
        for c in json.loads((FIXTURES / "act" / "manifest.json").read_text())["cases"]
        if c["id"] == "f5ea9fd3"
    )
    got = await run_check(settings, f"{act_server}/{case['path']}", TestId.T4E)
    assert got["finding"].outcome is Outcome.PASS, got["finding"].rationale


async def test_a_move_between_the_address_and_the_counter_is_read_once(
    browser, settings, server
):
    """#151: the page moves by itself after a press's address is saved and
    before the navigation counter is read. The counter reports it on that
    press; the next press's address is the same move, not a second one."""

    class MoveInTheGap:
        name = "move-in-the-gap"

        async def on_step(self, t, step):
            if step.n == 2:
                await t.page.goto(f"{server.base}/4e/f02-other.html")

    async def new_page():
        ctx = await new_context(browser, settings)
        await ctx.add_init_script(INIT_JS)
        page = await ctx.new_page()
        await page.goto(f"{server.base}/no_trap.html")
        return ctx, page

    s = await open_session(new_page, 50, hooks=[MoveInTheGap(), t4e.ContextHook("P1")])
    try:
        steps = [await s.traversal.press("Tab") for _ in range(3)]
        # The gap: the counter saw the move on press 2, the address on press 3.
        assert steps[1].top_url == s.start_url != steps[2].top_url
        assert [(x.extras.get(t4e.HOOK) or {}).get("navigations") for x in steps] == [
            None,
            1,
            None,
        ]
        prev, kinds = None, []
        for step in steps:
            sig, _ = t4e.classify(step, prev, s.start_url, s.start_pages)
            kinds.append(sig.kind if sig else None)
            prev = step
        assert kinds == [None, "navigation", None]
    finally:
        await s.close()


def test_content_only_is_not_taken_for_a_dialog_over_most_of_the_window():
    """1.2.0, row M12: content_only for a dialog that covers more than half
    the window, or is modal, is left for a person, never PASS."""
    from tobi508.engine import first_match

    def row(other: dict) -> str:
        i = t4e.Inst4E(
            id="i1",
            pass_name="P1",
            step=2,
            key="Tab",
            keys=["Tab", "Tab"],
            target={},
            signal=t4e.Signal(kind="dialog", other={"dialogs": ["#d"], **other}),
            reproduced=True,
            j1={"choice": "content_only", "reasons": "", "decided_by": "model"},
        )
        return first_match(t4e.INSTANCE_ROWS, i).id

    assert row({"covers_window": "72%", "modal": False}) == "M12"
    assert row({"covers_window": "10%", "modal": True}) == "M12"
    assert row({"covers_window": "10%", "modal": False}) == "M10"
    assert row({}) == "M10"  # evidence from before 1.2.0
