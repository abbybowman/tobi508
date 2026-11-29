"""4.A (2.1.1-keyboard-access) on W3C ACT cases (akn7bn, 0ssw9k) and custom
fixtures for gaps, plus rules unit tests for rows no page triggers reliably.
Section 508 Baseline cases are in test_baseline_cases.py. Expected outcomes
and scripted answers (what a correct agent would say) live here and in the
manifests, never in a page."""

from __future__ import annotations

import json
import re

import pytest

from tobi508.checks import t4a
from tobi508.models import Outcome, TestId
from tobi508.observe import Effect

from .conftest import ACT_ROOT, FIXTURES
from .harness import instance_rows, run_check
from .scoring import write_score

NO_ALT = {"J1": {"choice": "no_alternative"}}

EXPECTED: dict[str, dict] = {
    "f01-click-only-text": {"outcome": "FAIL", "rows": ["M6"], "choice": NO_ALT},
    "f02-custom-button-ignores-keys": {"outcome": "FAIL", "rows": ["M10"]},
    # D-03 (part D): listeners are read inside web components. The review's
    # mouse-only span inside one (PASS on main) asks J1 like f01; f30, f03's
    # keyboard-ready button inside one, still PASS on its rows.
    "f29-click-only-in-web-component": {
        "outcome": "FAIL",
        "rows": ["M6"],
        "choice": NO_ALT,
    },
    "f30-custom-button-with-keys-in-web-component": {"outcome": "PASS", "rows": ["M8"]},
    # D-04 (part D): a click whose only effect is inside a server-rendered
    # shadow root (no attachShadow call) is an effect, as f01's.
    "f31-click-changes-server-rendered-component": {
        "outcome": "FAIL",
        "rows": ["M6"],
        "choice": NO_ALT,
    },
    "f03-custom-button-with-keys": {"outcome": "PASS", "rows": ["M8"]},
    "f04-hover-only-menu": {"outcome": "FAIL", "rows": ["M6", "M6"], "choice": NO_ALT},
    "f05-hover-and-focus-menu": {"outcome": "PASS", "rows": []},
    "f06-print-icon-and-button": {
        "outcome": "PASS",
        "rows": ["M5"],
        "choice": {"J1": {"choice": "alternative", "element": 1}},
    },
    "f07-same-address-link": {"outcome": "PASS", "rows": ["M3"]},
    # Fix 24 (4.A 1.8.0): an arrow that scrolls a container whose items the
    # Tab walk reaches is decided mechanically. The nearest case that must
    # still ask: the same arrow over items with no link or control.
    # Fix 25 (4.A 1.8.1): J1's input says where the click went; the one reached
    # link goes to a different address, so nothing matches mechanically.
    "f22-click-goes-elsewhere": {"outcome": "FAIL", "rows": ["M6"], "choice": NO_ALT},
    "f20-scroll-arrow-items-have-links": {"outcome": "PASS", "rows": ["M3s"]},
    "f21-scroll-arrow-items-have-no-links": {
        "outcome": "FAIL",
        "rows": ["M6"],
        "choice": NO_ALT,
    },
    # Native date input parts are native (1.2.0): only the custom picker is
    # executed. NEEDS REVIEW from 1.5.0 (guard RC: the picker's panel was not
    # read); 1.21.0 (#135 step 15) reads it and the walk reached all of it.
    "f13-native-date-and-custom-picker": {"outcome": "PASS", "rows": ["M8"]},
    "f08-title-only-format": {
        "outcome": "FAIL",
        "rows": ["M14"],
        "choice": {"J2": {"choice": "essential"}},
    },
    "f09-title-repeats-label": {"outcome": "PASS", "rows": ["M11"]},
    # 1.18.0 (#136): an icon button whose title rewords its name (round 2's
    # sort button) is not essential; one whose title adds to it is.
    "f38-icon-button-title-rewords-name": {
        "outcome": "PASS",
        "rows": ["M13"],
        "choice": {"J2": {"choice": "not_essential"}},
    },
    "f39-icon-button-title-adds-to-name": {
        "outcome": "FAIL",
        "rows": ["M14"],
        "choice": {"J2": {"choice": "essential"}},
    },
    # 1.19.0 (#136; Abby, 2026-11-22): native radio buttons that share a
    # name are one group; Tab reaches one and the arrow keys the others, so
    # a radio button Tab skips is reached when an arrow press lands on it
    # (round 1's search filters: "Last Month" was asked J1, judged FAIL). In
    # f41 a script stops the arrows: J1 is asked as before, for "Last Month"
    # only (Shift+Tab into the group, nothing checked, lands on "Last Week").
    "f40-radio-group-arrow-keys": {"outcome": "PASS", "rows": []},
    "f41-radio-group-arrows-blocked": {
        "outcome": "FAIL",
        "rows": ["M6"],
        "choice": NO_ALT,
    },
    # 1.20.0 (#136; Abby, 2026-11-22, option 1): a group whose change submits
    # its form (round 2's date filters). Focus never rests where the arrow
    # took it, so the probe records the radio each press selects: ArrowDown
    # lands on "Past week", ArrowUp wraps to "Past year", so the arrows move
    # through the group and "Past month" counts as reached too.
    "f43-radio-group-submits-on-change": {"outcome": "PASS", "rows": []},
    # 1.19.0 (Abby, 2026-11-22): a link named by its feed format, "(RSS)",
    # already says what its title spells out (round 2's search page).
    "f42-feed-link-title-spells-out": {
        "outcome": "PASS",
        "rows": ["M13", "M13"],
        "choice": {"J2": {"choice": "not_essential"}},
    },
    "f10-canvas-map": {"outcome": "NEEDS_REVIEW", "rows": ["M16"]},
    "f11-pointer-cursor-decoration": {"outcome": "PASS", "rows": ["M2", "M2"]},
    # 1.16.0: the selected tab has its own keydown (arrows), so it is
    # executed; Enter selects it as the click does (M8).
    "f12-roving-tabs": {"outcome": "PASS", "rows": ["M8"]},
    # Row WK (1.11.0, step 6d): a script skips link 2 in both directions, so
    # no pass stops on it: 3 of the page's 4 elements reached, NEEDS REVIEW.
    # f30 is the same page without the script: 4 of 4, PASS.
    "f29-link-skipped-by-script-both-ways": {
        "outcome": "NEEDS_REVIEW",
        "choice": "unsure",
        # 1.16.0: the two links with the script's keydown are executed (M8).
        "rows": ["M7", "M8", "M8"],
        "page_rows": ["WK"],
        "walk": (3, 4),
    },
    "f30-links-all-reached": {"outcome": "PASS", "rows": [], "walk": (4, 4)},
    # Media start (1.4.0): a click that starts a video is an effect. The row's
    # click handler is added by script, which the main-world listener read
    # finds (CILab, round 2).
    "f14-script-added-click-row": {
        "outcome": "FAIL",
        "rows": ["M6"],
        "choice": NO_ALT,
    },
    "f15-video-click-to-play": {"outcome": "FAIL", "rows": ["M6"], "choice": NO_ALT},
    "f16-video-click-and-button": {
        "outcome": "PASS",
        "rows": ["M5"],
        "choice": {"J1": {"choice": "alternative", "element": 1}},
    },
    "f17-click-only-play-button": {"outcome": "FAIL", "rows": ["M10"]},
    # E-01: 175 links, a mouse-only menu on the 175th. The hover scan stops at
    # HOVER_MAX (160 since 1.17.0; 40 and 45 links before), a cap reached:
    # never PASS (spec G3).
    "f18-hover-menu-past-the-cap": {"outcome": "NEEDS_REVIEW", "rows": []},
    # E-02: a mouse-only <a href="#"> beside another <a href="#">. "#" goes
    # nowhere, so the two do not "go to the same place" (M3): J1 is asked.
    "f19-placeholder-link-twin": {
        "outcome": "FAIL",
        "rows": ["M6"],
        "choice": NO_ALT,
    },
    # C-01 (1.9.0): an alert() or a download is an effect of a click, so a
    # mouse-only control whose only effect is one is a candidate (J1 is
    # asked). The control: a click that does nothing is still no instance.
    "f23-click-only-alert": {"outcome": "FAIL", "rows": ["M6"], "choice": NO_ALT},
    "f24-click-only-download": {"outcome": "FAIL", "rows": ["M6"], "choice": NO_ALT},
    "f25-click-only-does-nothing": {"outcome": "PASS", "rows": ["M2"]},
    # E-08 (1.10.0): Tab reaches a native button that answers only mousedown,
    # but Enter and Space do nothing (F54). f27 has a click handler too
    # (Enter works); f28 is a link whose Enter follows its address.
    "f26-native-button-mousedown-only": {"outcome": "FAIL", "rows": ["M10"]},
    "f27-native-button-mousedown-and-click": {"outcome": "PASS", "rows": []},
    "f28-link-with-mousedown-tracking": {"outcome": "PASS", "rows": []},
    # 1.16.0 (#136 step 28; round 3 MySearchStory, key Fail): a carousel's
    # keydown takes Enter and Space from the native buttons inside it. Their
    # clicks open a window and go to another address; the keys only advance
    # the carousel: M10g. f33: a toolbar that listens only for arrows, whose
    # buttons and link work by keyboard (M8). f34: a custom control whose
    # Enter does something other than its click (M8r).
    "f32-carousel-takes-button-enter": {"outcome": "FAIL", "rows": ["M10g", "M10g"]},
    "f33-toolbar-arrows-buttons-work": {
        "outcome": "PASS",
        "rows": ["M8", "M8", "M8"],
    },
    # A page that scrolls smoothly (Bootstrap's scroll-behavior): the scan
    # scrolled each target into view and read its place before the scroll
    # ended, so a mouse-only control far down was "not hit" and never a
    # candidate (round 2's home page: 182 targets read, 328 there).
    "f35-smooth-scroll-click-only": {
        "outcome": "FAIL",
        "rows": ["M6"],
        "choice": NO_ALT,
    },
    # 1.17.0 (#136 step 32; round 3's Drupal pages, key Pass): a share
    # widget's hidden helper frame and its 0 px strip with a touch listener
    # have no visible area, so neither is something a mouse could use.
    "f36-hidden-share-helpers": {"outcome": "PASS", "rows": []},
    # The near miss: the same two, shown on the page, still go to a person.
    "f37-visible-unread-frame-and-touch-area": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M16", "M16"],
    },
    "f34-custom-control-enter-does-other": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M8r"],
    },
    # 1.21.0 (#135 step 15): what menus open is read on a load opened the
    # same way. A menu Tab reaches once opened: its links are reached.
    "f44-menu-tab-reaches-once-opened": {"outcome": "PASS", "rows": []},
    # A list that closes when focus leaves its button: neither Tab nor the
    # arrows reach its options; each is a candidate and J1 decides.
    "f45-menu-options-never-reached": {
        "outcome": "FAIL",
        "rows": ["M6", "M6"],
        "choice": NO_ALT,
    },
    # Round 3's SDE "All" pattern: the list stays open, Tab reaches its
    # options only after the search box, and they answer the mouse only.
    "f46-menu-options-reached-late-ignore-keys": {
        "outcome": "FAIL",
        "rows": ["M10", "M10"],
    },
    # A menu that opens on a click only: executed first (Abby, 2026-11-15).
    "f47-menu-opens-only-by-click": {"outcome": "FAIL", "rows": ["M10"]},
    # 1.21.0 (Terms, effect; Abby 2026-11-23, option ii): Space only scrolls
    # the page and the open list, positioned over it, follows in its style:
    # no effect, so the options FAIL as round 3's SDE "All" (key Fail).
    "f48-menu-options-space-scrolls-layer-follows": {
        "outcome": "FAIL",
        "rows": ["M10", "M10"],
    },
    # The near miss: Space also changes text, a change of its own; the keys
    # do not do the click's, so a person looks (M8r).
    "f49-menu-option-space-scrolls-and-marks": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M8r", "M8r"],
    },
    # 1.22.0 (#135 H-08): a form a plain button shows (no ARIA marker) is
    # opened like a menu: its controls are reached, so 4.A decides on them.
    "f50-form-behind-plain-button": {"outcome": "PASS", "rows": []},
    # The near miss: the form's Subscribe answers the mouse only.
    "f51-form-behind-plain-button-mouse-only-submit": {
        "outcome": "FAIL",
        "rows": ["M10"],
    },
    # 1.23.0 (#135; gate 2026-11-28-135h round 1, NASA's slide-in): a
    # pop-up that opens by itself after the menu is used takes focus and
    # keeps Tab inside it, so the menu's links are not shown to be out of
    # the keyboard's reach (was FAIL M6 by J1): NEEDS REVIEW. F44 is the
    # menu without the pop-up.
    "f52-menu-then-popup-takes-focus": {
        "outcome": "NEEDS_REVIEW",
        "rows": [],
        "choice": NO_ALT,
    },
    # 1.23.0 (#135; gate 2026-11-28-135h round 2, SVS's video page): a
    # page's click-only text whose id is new on each load is the page's
    # candidate once (M1: its id is not found again on a fresh load), not
    # again "inside what Topics opens" on the load the menu is read on.
    "f53-page-control-new-id-each-load-and-menu": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M1"],
        "choice": NO_ALT,
    },
    # 1.24.0 (round 1's Artemis III rerun): the pop-up opens with the menu
    # and takes focus, so it is among what the opening showed; against the
    # region the button names it is not the menu (was FAIL M6 M6).
    "f54-menu-and-popup-open-together": {
        "outcome": "NEEDS_REVIEW",
        "rows": [],
        "choice": NO_ALT,
    },
}

ACT = {
    c["id"]: c
    for c in json.loads((ACT_ROOT / "manifest.json").read_text())["cases"]
    if c["tt_test"] == "4.A"
}
# 62673162 and aa153f67 need no answer: keyboard focus reaches nothing, so
# no alternative can exist (M4n, mechanical).
ANSWERS: dict[str, dict] = {}


def test_every_fixture_is_listed():
    names = {p.stem for p in (FIXTURES / "4a").glob("*.html")}
    assert names == set(EXPECTED)
    for n in names:
        assert re.fullmatch(r"f\d{2}-[a-z0-9-]+", n), n


@pytest.mark.parametrize("name", sorted(EXPECTED))
async def test_outcome(name, settings, server):
    e = EXPECTED[name]
    got = await run_check(
        settings, f"{server.base}/4a/{name}.html", TestId.T4A, e.get("choice")
    )
    f = got["finding"]
    assert (f.outcome.value, instance_rows(f)) == (e["outcome"], e["rows"]), (
        f.rationale,
        f.summary,
    )
    if "page_rows" in e:
        assert set(e["page_rows"]) <= set(f.rows), f.rows
    if "walk" in e:  # row WK's evidence: elements reached of elements counted
        r, c = e["walk"]
        assert f"Walk: reached {r} of {c}" in f.rationale, f.rationale


@pytest.mark.parametrize("case_id", sorted(ACT))
async def test_act_case(case_id, settings, act_server):
    case = ACT[case_id]
    got = await run_check(
        settings, f"{act_server}/{case['path']}", TestId.T4A, ANSWERS.get(case_id)
    )
    outcome = got["finding"].outcome.value
    write_score(case_id, outcome, got["finding"].rows)
    assert outcome == case["expected"], got["finding"].rationale


async def test_pass_says_what_was_looked_for_and_the_browser(settings, server):
    got = await run_check(
        settings, f"{server.base}/4a/f05-hover-and-focus-menu.html", TestId.T4A
    )
    s = got["finding"].summary
    assert "We looked for" in s and "Results are for the browser used" in s


# ── Rules on recorded evidence (rows no page triggers reliably) ──────────────


def _state(*insts: t4a.Inst4A, incomplete: list[str] | None = None) -> t4a.State4A:
    return t4a.State4A(
        p1={"end": "wrap"},
        p2={"end": "wrap"},
        stops=2,
        inventory=2,
        targets=2,
        stop_list=[
            t4a.StopRef(n=1, path_key="#a", role="link", name="A", index=0),
            t4a.StopRef(n=2, path_key="#b", role="button", name="B", index=1),
        ],
        instances=list(insts),
        incomplete=incomplete or [],
    )


def _k(**kw) -> t4a.Inst4A:
    return t4a.Inst4A(
        id="k1",
        kind="K",
        target={"css_path": "#k", "name": "K", "reason": "native"},
        **kw,
    )


def _x(**kw) -> t4a.Inst4A:
    return t4a.Inst4A(
        id="x1", kind="X", target={"css_path": "#x", "name": "X"}, keys=["Tab"], **kw
    )


EFF = Effect(kinds=["dom"], mutations=1, region="#r")
ELSEWHERE = Effect(kinds=["dom"], mutations=1, region="#other")
NAV = Effect(kinds=["navigation"], url="https://example.gov/b")
NONE = Effect()
NOISY = Effect(kinds=["dom"], mutations=2, noise=3)


@pytest.mark.parametrize(
    ("inst", "outcome", "row"),
    [
        (_k(checked=False), "NEEDS_REVIEW", "C?"),
        (_k(unreliable=True), "NEEDS_REVIEW", "M1"),
        (_x(enter=NOISY), "NEEDS_REVIEW", "M1"),
        (_k(j={"choice": "unsure"}), "NEEDS_REVIEW", "M7"),
        # The named alternative must be a stop; otherwise it is unsure.
        (_k(j={"choice": "alternative", "element": 9}), "NEEDS_REVIEW", "M7"),
        (_k(j={"choice": "alternative", "element": 2}), "PASS", "M5"),
        # 1.16.0: an alternative whose reasons hedge is unsure (round 3 p10).
        (
            _k(
                j={
                    "choice": "alternative",
                    "element": 2,
                    "reasons": "It goes to nasa.gov, so it is not the same. "
                    "Not certain.",
                }
            ),
            "NEEDS_REVIEW",
            "M7",
        ),
        (
            _k(j={"choice": "alternative", "element": 2, "reasons": "Unclear."}),
            "NEEDS_REVIEW",
            "M7",
        ),
        (
            _k(
                j={
                    "choice": "alternative",
                    "element": 2,
                    "reasons": "A second print button.",
                }
            ),
            "PASS",
            "M5",
        ),
        (_x(enter=NONE, space=EFF, click=EFF), "PASS", "M8"),
        # 1.16.0: a key must do what the click does.
        (_x(enter=EFF, click=ELSEWHERE), "NEEDS_REVIEW", "M8r"),
        (_x(enter=EFF, click=NONE), "NEEDS_REVIEW", "M8r"),
        (_x(enter=EFF, space=EFF, click=NAV), "FAIL", "M10g"),
        (_x(enter=NAV, click=NAV), "PASS", "M8"),
        (_x(enter=NONE, space=NONE, click=EFF), "FAIL", "M10"),
        (_x(enter=NONE, space=NONE, click=NONE), "PASS", "M9"),
        (
            t4a.Inst4A(
                id="t1",
                kind="T",
                target={"name": "T"},
                title="x",
                elsewhere=False,
                j={"choice": "not_essential"},
            ),
            "PASS",
            "M13",
        ),
        (
            t4a.Inst4A(
                id="t1",
                kind="T",
                target={"name": "T"},
                title="x",
                elsewhere=False,
                j={"choice": "unsure"},
            ),
            "NEEDS_REVIEW",
            "M15",
        ),
    ],
)
def test_rows_on_recorded_evidence(inst, outcome, row):
    f = t4a.evaluate(_state(inst), [])
    page = {"M9": "PASS", "M5": "PASS", "M8": "PASS", "M13": "PASS"}.get(row, outcome)
    assert (f.outcome.value, instance_rows(f)) == (page, [row]), f.rationale


def test_incomplete_scan_is_never_pass():
    f = t4a.evaluate(_state(incomplete=["The run time limit was reached."]), [])
    assert f.outcome is Outcome.NEEDS_REVIEW and f.note


def test_p1_without_wrap_is_never_pass():
    st = _state()
    st.p1 = {"end": "stuck"}
    assert t4a.evaluate(st, []).outcome is Outcome.NEEDS_REVIEW


async def test_shadow_and_frame_stops_are_reached(settings, server):
    # no_trap.html: a button in a shadow root, one in a frame, and an inert
    # role=button div that neither keys nor a click change (not an instance).
    got = await run_check(settings, f"{server.base}/no_trap.html", TestId.T4A)
    f = got["finding"]
    assert (f.outcome.value, instance_rows(f)) == ("PASS", ["M9"]), f.rationale


async def test_no_stops_fails_without_a_question(settings, act_server):
    # ACT akn7bn Failed Example 1: a link only in a tabindex=-1 frame, nothing
    # else on the page. No keyboard alternative can exist, so no question.
    case = ACT["62673162"]
    got = await run_check(settings, f"{act_server}/{case['path']}", TestId.T4A)
    f = got["finding"]
    assert (f.outcome.value, instance_rows(f)) == ("FAIL", ["M4n"]), f.rationale
    assert "did not get through the whole page" not in f.summary


def test_scroll_arrow_is_covered_only_when_every_revealed_item_is_reached():
    """4.A 1.8.0 (fix 24): row M3s needs at least one revealed item and every
    one of them reached; a partly reached scroller still asks J1."""
    from tobi508.checks.t4a import Inst4A, _scroll_covered

    def inst(scroll):
        return Inst4A(id="k1", kind="K", target={}, scroll=scroll)

    assert _scroll_covered(inst({"container": "ul", "items": 3, "reached": 3}))
    assert not _scroll_covered(inst({"container": "ul", "items": 3, "reached": 2}))
    assert not _scroll_covered(inst({"container": "ul", "items": 0, "reached": 0}))
    assert not _scroll_covered(inst(None))


async def test_j1_says_where_the_click_goes(settings, server):
    """4.A 1.8.1 (fix 25): a candidate whose click navigates carries the
    address it went to, so the judge can compare it with the stops' links."""
    got = await run_check(
        settings,
        f"{server.base}/4a/f22-click-goes-elsewhere.html",
        TestId.T4A,
        NO_ALT,
    )
    [q] = got["asked"]
    assert q.input["candidate"]["goes_to"].endswith("#form-b"), q.input
    assert "goes_to" in q.question
