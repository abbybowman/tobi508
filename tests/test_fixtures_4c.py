"""4.C fixtures (specs/rules/4c-no-keyboard-trap.md): expected outcomes and behavior.

Two kinds of test per fixture:

* Behavior: the page does what its row says (where Tab goes, which key frees
  focus). These record facts and run now.
* Outcome: run_tt_tests gives the row's expected 4.C outcome. Runs for the
  outcomes the implemented rows decide (DNA so far); the expectation lives in
  EXPECTED, never in a page.

F29 and F33 follow the V10 and V9 decisions (both PASS with a note). F35 was
added to cover M4, which F10 cannot: a native modal lets Tab leave the page.
"""

from __future__ import annotations

import re
import sys

import pytest

from tobi508.models import TestId
from tobi508.pipeline import RunRefused, run_tt_tests
from tobi508.traverse import dom_inventory

from .conftest import FIXTURES
from .focus import active, deep_active
from .harness_4c import instance_rows, run_4c

FIX = FIXTURES / "4c"

# Fixture -> expected 4.C outcome, the instance rows it should go through (row
# trace, custom fixtures only) and the answers a correct judge gives (J1
# defaults to "no documented key"). Expectations live here, never in a page.
EXPECTED: dict[str, dict] = {
    "f03-clickable-div": {"outcome": "DNA", "rows": []},
    "f04-field-swallows-tab": {"outcome": "FAIL", "rows": ["M11"]},
    "f05-field-swallows-tab-only": {"outcome": "PASS", "rows": ["M2"], "note": "4.F"},
    "f09-key-in-comment-only": {"outcome": "FAIL", "rows": ["M12"]},
    "f10-native-dialog": {"outcome": "PASS", "rows": []},
    "f11-aria-modal-close-button": {"outcome": "PASS", "rows": ["M4"]},
    "f12-aria-modal-div-close": {"outcome": "FAIL", "rows": ["M12"]},
    "f13-cookie-banner": {"outcome": "NEEDS_REVIEW", "rows": ["M4d"]},
    "f14-zip-gate": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M8"],
        "j2": {"gate": "yes", "fields": [{"locator": "m1", "value": "12345"}]},
    },
    # A gate made of radio buttons: "input or interaction" (p. 21), 1.8.0.
    # The survey opens only on loads its cookie chooses (none here); with it
    # on one load or every load: test_f36_survey_*.
    "f36-survey-on-some-loads": {"outcome": "PASS", "rows": []},
    # 1.11.0 (Abby, 2026-11-09; 5340): a loop inside a frame, and what counts as
    # leaving it. f37: the view change is another loop. f38: Done closes the
    # frame (a dismissed container). f39: only Enter on "View timeline" frees
    # Tab, and nothing says so (M4o), so the loop fails.
    # Since step 8 (8b) pass E reads the frame's fields and presses its
    # button, and 4.C checks that state: the swapped-in view's own loop
    # (Back, Share, Menu) is found too, a second real trap.
    "f37-timeline-view-loops": {
        "outcome": "FAIL",
        "rows": ["M12", "M12"],
        # The error pass in the frame and the second view's loop take about a
        # minute alone; under a loaded suite 4.C's share of the tests' 120 s
        # run ran out (twice, 2026-11-15). The rule is not about time.
        "no_limit": True,
        "j2": {"gate": "no", "fields": []},
    },
    "f38-done-removes-the-frame": {"outcome": "NEEDS_REVIEW", "rows": ["M4d"]},
    "f40-escape-lands-in-another-loop": {"outcome": "FAIL", "rows": ["M12", "M12"]},
    "f39-view-swap-then-exit": {
        "outcome": "FAIL",
        "rows": ["M12"],
        "note": 'pressing Enter on "View timeline"',
        "j2": {"gate": "no", "fields": []},
    },
    # 1.13.0, pass E (fix 3, Abby's decision 2): a year before 1900 opens a
    # popup that keeps focus (no key leaves it, nothing closes it): a trap
    # found only from the error state 5.F reaches. With Escape closing it and
    # focus returning to the field it is not a trap; an inline message is not
    # a popup at all.
    "f41-error-popup-traps": {"outcome": "FAIL", "rows": ["M11"]},
    "f42-error-popup-escape": {"outcome": "PASS", "rows": ["M2"]},
    "f43-error-inline-text": {"outcome": "PASS", "rows": []},
    # 1.19.0 (step 35e, #134; round 3's SDE home and community pages): the
    # press that should show an error goes to another address. The walk
    # from that state starts there, so a search that only shows its results
    # is walked and passes (before: NEEDS REVIEW, "did not finish
    # (navigation)"), and a server's error page that holds focus is found.
    "f52-search-goes-to-results": {"outcome": "PASS", "rows": []},
    "f54-form-goes-to-error-page": {"outcome": "FAIL", "rows": ["M11"]},
    # 1.14.0, P8 (step 6g): the walk through what a menu or section opened.
    # A menu panel that keeps Tab inside it fails like any loop; with Escape
    # closing it, it passes. A plain menu and a modal dialog that shows a link
    # behind it are not held by guard RC; a link the walk did not reach outside
    # a non-modal panel holds RC, and a trigger that opens nothing holds RV.
    "f45-menu-panel-traps": {"outcome": "FAIL", "rows": ["M12"], "not": ["RC"]},
    # 1.20.0 (#135 H-08): a form a plain button shows is opened and walked;
    # once shown, Tab only moves between its field and its button.
    # 1.21.0 (#135; Abby 2026-11-28): options Tab reaches only after other
    # stops (round 3's SDE "All"), reached by the onward Tabs: no trap, RC
    # lets the PASS stand. The near miss: once in the list, Tab loops between
    # its options; no probes on that load yet, so a person looks.
    "f56-menu-options-reached-late": {"outcome": "PASS", "rows": [], "not": ["RC"]},
    "f57-menu-options-reached-late-loop": {"outcome": "NEEDS_REVIEW", "rows": []},
    # J2: nothing needs filling in before focus may move on.
    "f55-form-behind-plain-button-traps": {
        "outcome": "FAIL",
        "rows": ["M12"],
        "j2": {"gate": "no", "fields": []},
    },
    # 1.22.0 (#223): the W3C and WebAIM tabs pattern. Tab reaches one tab and
    # the arrow keys the rest: each is opened and walked as the others are.
    "f58-tabs-arrow-keys-panel-traps": {
        "outcome": "FAIL",
        "rows": ["M11"],
    },
    "f59-tabs-arrow-keys-open-on-focus-panel-traps": {
        "outcome": "FAIL",
        "rows": ["M11"],
    },
    # Neither Tab nor the arrow keys reach the other tabs: not opened (RV).
    "f60-tabs-no-key-reaches": {
        "outcome": "NEEDS_REVIEW",
        "rows": [],
        "page": ["RV"],
    },
    "f46-menu-panel-escape": {"outcome": "PASS", "rows": ["M3"], "not": ["RC"]},
    "f47-menu-opens-plain": {"outcome": "PASS", "rows": [], "not": ["RC", "RV"]},
    "f48-modal-dialog-escape": {"outcome": "PASS", "rows": ["M3"], "not": ["RC"]},
    # 1.21.0 (#135, Abby 2026-11-28): the footer link the menu also shows is
    # reached by the onward Tabs, after the rest of the page; no trap, so RC
    # lets the PASS stand (4.D and 5.D, which do not read the onward Tabs,
    # still hold it).
    "f49-panel-unreached-control": {"outcome": "PASS", "rows": [], "not": ["RC"]},
    "f50-trigger-opens-nothing": {
        "outcome": "NEEDS_REVIEW",
        "rows": [],
        "page": ["RV"],
    },
    # A video's built-in controls are the browser's, never a trigger, even
    # when the page renames the video on every load (Abby, 2026-11-15).
    "f51-video-beside-menu": {"outcome": "PASS", "rows": [], "not": ["RC", "RV"]},
    "f35-radio-gate": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M8"],
        "j2": {"gate": "yes", "fields": [{"locator": "m1", "value": "English"}]},
    },
    "f15-account-number-gate": {
        "outcome": "NEEDS_REVIEW",
        "rows": ["M8"],
        "j2": {"gate": "yes", "fields": []},
    },
    "f16-textarea-tab-escape": {"outcome": "PASS", "rows": ["M2"]},
    "f17-editor-captures-tab-escape": {"outcome": "FAIL", "rows": ["M11"]},
    "f18-same-origin-iframe-loop": {"outcome": "FAIL", "rows": ["M12"]},
    "f19-cross-origin-iframe-loop": {"outcome": "FAIL", "rows": ["M12"]},
    # The player's volume slider is a form control, so J2 is asked (1.8.0).
    "f20-cross-origin-player-trap": {
        "outcome": "FAIL",
        "rows": ["M12"],
        "j2": {"gate": "no"},
    },
    "f21-cross-origin-player-ok": {"outcome": "PASS", "rows": []},
    "f22-menubar-roving": {"outcome": "PASS", "rows": []},
    "f23-grid-captures-tab": {"outcome": "FAIL", "rows": ["M12"]},
    "f24-open-shadow-loop": {"outcome": "FAIL", "rows": ["M12"]},
    "f25-closed-shadow-loop": {"outcome": "FAIL", "rows": ["M12"]},
    "f26-element-removes-itself": {"outcome": "PASS", "rows": []},
    "f27-focus-drops-to-body-cycles": {"outcome": "FAIL", "rows": ["M12"]},
    "f29-infinite-feed": {
        "outcome": "PASS",
        "rows": [],
        "note": "more content as you scroll",
    },
    "f30-whole-page-wrap": {"outcome": "PASS", "rows": ["M10"], "note": "whole-page"},
    "f31-loop-exit-is-link": {"outcome": "FAIL", "rows": ["M12"]},
    "f32-two-traps-injection": {"outcome": "FAIL", "rows": ["M12", "M12"]},
    "f33-negative-tabindex-iframe-loop": {
        "outcome": "PASS",
        "rows": [],
        "note": "cannot be reached with the keyboard",
    },
    # Too large for one 120 s call (test_f34_is_refused_early): tested in full
    # only with the limit off.
    "f34-600-links": {"outcome": "PASS", "rows": [], "slow": True, "no_limit": True},
}

# Pages other fixtures load (iframe content, navigation targets).
HELPERS = {
    "f06-script-loop",  # traversal tests (tests/test_traverse.py)
    "f18-frame-loop",
    "f29-feed-page",
    "f20-player-frame-trap",
    "f21-player-frame-ok",
    "f31-other-page",
    "f44-form-with-error-popup",
    "f37-frame",
    "f38-frame",
    "f39-frame",
    "f40-frame",
}


def test_every_fixture_file_is_listed_and_named_by_convention():
    names = {p.stem for p in FIX.glob("*.html")}
    assert names == set(EXPECTED) | HELPERS
    for name in names:
        assert re.fullmatch(r"f\d{2}-[a-z0-9-]+", name), name
    # PASS or DNA rows keep the tool from scoring well by failing everything.
    assert sum(e["outcome"] in ("PASS", "DNA") for e in EXPECTED.values()) >= 10


@pytest.mark.parametrize(
    "name",
    [
        pytest.param(n, marks=pytest.mark.slow) if e.get("slow") else n
        for n, e in sorted(EXPECTED.items())
    ],
)
async def test_fixture_outcome(name, settings, server):
    e = EXPECTED[name]
    got = await run_4c(
        settings,
        f"{server.base}/4c/{name}.html",
        e.get("j1"),
        e.get("j2"),
        no_time_limit=e.get("no_limit", False),
    )
    f = got["finding"]
    assert (f.outcome.value, instance_rows(f)) == (e["outcome"], sorted(e["rows"])), (
        f.rationale
    )
    if e.get("note"):
        assert e["note"] in f.rationale or e["note"] in f.summary
    for row in e.get("page", []):
        assert row in f.rows, (row, f.rows, f.rationale)
    for row in e.get("not", []):
        assert row not in f.rows, (row, f.rows, f.rationale)


async def _survey_cookie(context, url: str) -> None:
    host = url.split("//", 1)[1].split(":", 1)[0]
    await context.add_cookies(
        [{"name": "survey", "value": "show", "domain": host, "path": "/"}]
    )


async def test_f36_survey_on_one_load_only_is_left_for_a_person(
    settings, server, monkeypatch
):
    """The walk's first load shows the survey; no later load does (as on a
    site that shows it to some visitors). The trap was seen once, could not
    be probed, and goes to a person (M1, 1.9.0); the walk still covers the
    whole page."""
    import tobi508.pipeline as pipeline

    url = f"{server.base}/4c/f36-survey-on-some-loads.html"
    real = pipeline.walk_page

    async def walk_page(new_page, *a, **kw):
        loads = 0

        async def first_with_survey():
            nonlocal loads
            context, page = await new_page()
            loads += 1
            if loads == 1:
                await _survey_cookie(context, url)
                await page.reload()
            return context, page

        return await real(first_with_survey, *a, **kw)

    monkeypatch.setattr(pipeline, "walk_page", walk_page)
    got = await run_4c(settings, url)
    f = got["finding"]
    assert (f.outcome.value, instance_rows(f)) == ("NEEDS_REVIEW", ["M1"]), f.rationale
    assert "On one load of the page" in f.summary


async def test_f36_survey_on_every_load_is_probed(settings, server, monkeypatch):
    """Every load shows it: the second pass confirms the loop, and the probes
    find that Enter on its close button closes it (a non-modal section: M4d,
    NEEDS REVIEW since 1.11.0; it was PASS by M4)."""
    import tobi508.capture as capture

    url = f"{server.base}/4c/f36-survey-on-some-loads.html"
    real = capture.new_context

    async def new_context(browser, settings, **kw):
        context = await real(browser, settings, **kw)
        await _survey_cookie(context, url)
        return context

    monkeypatch.setattr(capture, "new_context", new_context)
    f = (await run_4c(settings, url))["finding"]
    assert (f.outcome.value, instance_rows(f)) == ("NEEDS_REVIEW", ["M4d"]), f.rationale


# ── Behavior ─────────────────────────────────────────────────────────────────


@pytest.fixture
async def open_fixture(browser, settings, server):
    """Load a fixture over http in a fresh context; returns the page."""
    contexts = []

    async def _open(name: str):
        ctx = await browser.new_context(
            viewport={
                "width": settings.viewport_width,
                "height": settings.viewport_height,
            }
        )
        contexts.append(ctx)
        page = await ctx.new_page()
        await page.goto(f"{server.base}/4c/{name}.html")
        await page.wait_for_load_state("load")
        return page

    yield _open
    for ctx in contexts:
        await ctx.close()


async def stop(page, wait_ms: int = 0) -> str:
    """Where focus is: element id (frame ids joined by '>'), BODY, or OUT."""
    if wait_ms:
        await page.wait_for_timeout(wait_ms)
    d = await deep_active(page)
    if d["id"] in ("BODY", "HTML"):
        return "BODY" if d["topHasFocus"] else "OUT"
    return ">".join([*d["path"], d["id"]])


async def keys(page, key: str, n: int, wait_ms: int = 0) -> list[str]:
    out = []
    for _ in range(n):
        await page.keyboard.press(key)
        out.append(await stop(page, wait_ms))
    return out


@pytest.mark.parametrize("name", ["f03-clickable-div"])
async def test_f03_nothing_focusable(open_fixture, name):
    page = await open_fixture(name)
    assert (await dom_inventory(page)).candidates == 0
    assert set(await keys(page, "Tab", 3)) <= {"OUT", "BODY"}
    assert set(await keys(page, "Shift+Tab", 3)) <= {"OUT", "BODY"}


async def test_f03_div_works_by_mouse(open_fixture):
    page = await open_fixture("f03-clickable-div")
    await page.click("#toggle")
    assert await page.is_visible("#details")


async def test_f04_field_swallows_tab_and_shift_tab(open_fixture):
    page = await open_fixture("f04-field-swallows-tab")
    assert await keys(page, "Tab", 5) == ["before", "trap", "trap", "trap", "trap"]
    assert await keys(page, "Shift+Tab", 2) == ["trap", "trap"]
    page = await open_fixture("f04-field-swallows-tab")
    assert await keys(page, "Shift+Tab", 3) == ["after", "trap", "trap"]


async def test_f05_shift_tab_is_the_only_exit(open_fixture):
    page = await open_fixture("f05-field-swallows-tab-only")
    assert await keys(page, "Tab", 4) == ["before", "trap", "trap", "trap"]
    assert await keys(page, "Shift+Tab", 1) == ["before"]


LOOP3 = ["a1", "a2", "a3"]


async def _into_loop(open_fixture, name):
    page = await open_fixture(name)
    assert await keys(page, "Tab", 7) == ["before", *LOOP3, *LOOP3]
    return page  # focus on a3


@pytest.mark.parametrize(
    ("name", "frees", "text_visible"),
    [
        ("f09-key-in-comment-only", True, False),
    ],
)
async def test_f09_exit_key_in_comment_only(open_fixture, name, frees, text_visible):
    page = await _into_loop(open_fixture, name)
    await page.keyboard.press("Control+Alt+x")
    assert await stop(page) == ("after" if frees else "a3")
    visible = await page.get_by_text("press Ctrl+Alt+X").count()
    assert visible == (1 if text_visible else 0)


# Where the next Tab starts after Escape closes a modal <dialog> is the
# browser's choice (its sequential focus navigation starting point), and
# Chrome changed it in 157 (#142). Each entry: the first Chrome major
# version it holds for, and the first two Tabs after Escape on f10.
F10_AFTER_ESCAPE = [
    # Chrome 153 (Linux, Playwright 1.63.0) and 156 (Windows, installed,
    # headed): from the top of the page.
    (0, ["open", "behind-link"]),
    # Chrome 157 and 158 (the cloud container's) and 159 (Playwright
    # 1.65.2): from the dialog's place, the end of the page, so the first
    # Tab leaves the page and the second wraps to its top.
    (157, ["OUT", "open"]),
]


def f10_expected(browser_version: str) -> list[str]:
    major = int(browser_version.split(".")[0])
    return [seq for since, seq in F10_AFTER_ESCAPE if major >= since][-1]


async def test_f10_native_dialog_escape_closes(open_fixture):
    page = await open_fixture("f10-native-dialog")
    dialog = {"name", "save", "close"}
    assert await page.evaluate("document.getElementById('dlg').open")
    seq = await keys(page, "Tab", 8)
    assert set(seq) <= dialog | {"OUT"}
    assert dialog <= set(seq)
    await page.keyboard.press("Escape")
    assert not await page.evaluate("document.getElementById('dlg').open")
    after = await keys(page, "Tab", 2)
    # The rule 4.C relies on, on every browser (M3, "Escape then Tab
    # exits"): the first Tab after Escape lands outside the dialog (a stop
    # behind it, or out of the page), and Tab then reaches the page behind
    # it, never the dialog again.
    assert after[0] not in dialog
    assert not set(after) & dialog
    assert set(after) & {"open", "behind-link"}
    # The browser fact: which order this Chrome gives.
    assert after == f10_expected(page.context.browser.version)


async def test_f11_aria_modal_close_by_enter_escape_ignored(open_fixture):
    page = await open_fixture("f11-aria-modal-close-button")
    assert await keys(page, "Tab", 4) == ["details", "close", "details", "close"]
    await page.keyboard.press("Escape")
    assert await keys(page, "Tab", 1) == ["details"]
    await page.keyboard.press("Tab")  # close
    await page.keyboard.press("Enter")
    assert await page.is_hidden("#dlg")
    assert await keys(page, "Tab", 1) == ["behind2"]


async def test_f12_aria_modal_no_keyboard_close(open_fixture):
    page = await open_fixture("f12-aria-modal-div-close")
    assert await keys(page, "Tab", 4) == ["details", "print", "details", "print"]
    for key in ("Enter", "Space"):
        await page.keyboard.press(key)
        assert await keys(page, "Tab", 2) == ["details", "print"]
    await page.keyboard.press("Escape")
    assert await keys(page, "Tab", 1) == ["details"]
    assert await page.is_visible("#dlg")


async def test_f13_banner_loops_until_accept(open_fixture):
    page = await open_fixture("f13-cookie-banner")
    assert await keys(page, "Tab", 4) == ["settings", "accept", "settings", "accept"]
    await page.keyboard.press("Enter")
    assert await page.locator("#banner").count() == 0
    assert await keys(page, "Tab", 2) == ["p1", "p2"]


async def test_f14_zip_gate_frees_focus_with_12345(open_fixture):
    page = await open_fixture("f14-zip-gate")
    assert await keys(page, "Tab", 4) == ["field", "go", "field", "go"]
    await page.keyboard.press("Enter")  # empty field
    assert await page.text_content("#error") == "Enter a 5-digit ZIP code."
    assert await keys(page, "Tab", 1) == ["field"]
    await page.keyboard.type("12345")
    await page.keyboard.press("Tab")
    await page.keyboard.press("Enter")
    assert await page.is_visible("#results")
    assert await keys(page, "Tab", 1) == ["r1"]


async def test_f35_radio_gate_frees_focus_after_a_choice(open_fixture):
    page = await open_fixture("f35-radio-gate")
    assert await keys(page, "Tab", 3) == ["en", "go", "en"]
    await page.keyboard.press("Tab")  # to Continue
    await page.keyboard.press("Enter")  # nothing chosen
    assert await page.text_content("#error") == "Choose a language."
    await page.keyboard.press("Shift+Tab")
    await page.keyboard.press("Space")  # choose English
    await page.keyboard.press("Tab")
    await page.keyboard.press("Enter")
    assert await page.is_visible("#results")
    assert await keys(page, "Tab", 1) == ["r1"]


async def test_f15_account_gate_neutral_value_does_not_free(open_fixture):
    page = await open_fixture("f15-account-number-gate")
    await page.keyboard.press("Tab")
    await page.keyboard.type("12345")
    await page.keyboard.press("Tab")
    await page.keyboard.press("Enter")
    assert "not found" in await page.text_content("#error")
    assert await keys(page, "Tab", 2) == ["field", "go"]


async def test_f16_textarea_escape_then_tab_exits(open_fixture):
    page = await open_fixture("f16-textarea-tab-escape")
    assert await keys(page, "Tab", 3) == ["before", "note", "note"]
    assert await keys(page, "Shift+Tab", 1) == ["note"]
    await page.keyboard.press("Escape")
    assert await keys(page, "Tab", 1) == ["after"]


async def test_f17_editor_no_standard_exit(open_fixture):
    page = await open_fixture("f17-editor-captures-tab-escape")
    assert await keys(page, "Tab", 4) == ["before", "editor", "editor", "editor"]
    assert await keys(page, "Shift+Tab", 2) == ["editor", "editor"]
    for key in ("ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight"):
        assert await keys(page, key, 1) == ["editor"]
    await page.keyboard.press("Escape")
    assert await keys(page, "Tab", 1) == ["editor"]
    await page.keyboard.press("Escape")
    assert await keys(page, "Shift+Tab", 1) == ["editor"]


async def _wait_frame(page, part: str):
    await page.wait_for_function(
        f"document.getElementById('frame').src.includes('{part}')"
    )
    await page.frame_locator("#frame").locator("button").first.wait_for()


@pytest.mark.parametrize(
    "name", ["f18-same-origin-iframe-loop", "f19-cross-origin-iframe-loop"]
)
async def test_f18_f19_loop_inside_iframe(open_fixture, name):
    page = await open_fixture(name)
    await _wait_frame(page, "f18-frame-loop")
    seq = await keys(page, "Tab", 5)
    assert seq == ["before", "frame>b1", "frame>b2", "frame>b1", "frame>b2"]
    assert await keys(page, "Shift+Tab", 3) == ["frame>b1", "frame>b2", "frame>b1"]
    frame_url = page.frames[1].url
    assert ("localhost" in frame_url) == name.startswith("f19")


@pytest.mark.parametrize(
    ("name", "inner", "last"),
    [
        ("f20-cross-origin-player-trap", "f20-player-frame-trap", "frame>play"),
        ("f21-cross-origin-player-ok", "f21-player-frame-ok", "after"),
    ],
)
async def test_f20_f21_player(open_fixture, name, inner, last):
    page = await open_fixture(name)
    await _wait_frame(page, inner)
    player = ["frame>play", "frame>mute", "frame>vol", "frame>fs"]
    assert await keys(page, "Tab", 6) == ["before", *player, last]
    assert "localhost" in page.frames[1].url


async def test_f22_menubar_arrows_cycle_tab_leaves(open_fixture):
    page = await open_fixture("f22-menubar-roving")
    assert await keys(page, "Tab", 3) == ["before", "m1", "after"]
    page = await open_fixture("f22-menubar-roving")
    await keys(page, "Tab", 2)
    seq = await keys(page, "ArrowRight", 4)
    assert seq == ["m2", "m3", "m4", "m1"]
    await page.keyboard.press("ArrowRight")  # m2
    assert await keys(page, "Tab", 1) == ["after"]
    assert await keys(page, "Shift+Tab", 2) == ["m2", "before"]


async def test_f23_grid_captures_tab_after_arrowing_in(open_fixture):
    page = await open_fixture("f23-grid-captures-tab")
    assert await keys(page, "Tab", 3) == ["before", "c00", "after"]
    page = await open_fixture("f23-grid-captures-tab")
    await keys(page, "Tab", 2)
    assert await keys(page, "ArrowRight", 1) == ["c01"]
    seq = await keys(page, "Tab", 6)
    assert seq == ["c02", "c10", "c11", "c12", "c00", "c01"]
    assert await keys(page, "Shift+Tab", 2) == ["c00", "c12"]


async def test_f24_loop_inside_open_shadow_root(open_fixture):
    page = await open_fixture("f24-open-shadow-loop")
    assert await keys(page, "Tab", 6) == ["before", "s1", "s2", "s3", "s1", "s2"]


async def test_f25_closed_shadow_root_hides_focus_from_page_script(open_fixture):
    page = await open_fixture("f25-closed-shadow-loop")
    assert await keys(page, "Tab", 6) == ["before", *["host"] * 5]
    # Shift+Tab from the end enters the loop too and never reaches "before".
    page = await open_fixture("f25-closed-shadow-loop")
    assert await keys(page, "Shift+Tab", 5) == ["after", *["host"] * 4]


async def test_f26_tab_resumes_after_removed_element(open_fixture):
    page = await open_fixture("f26-element-removes-itself")
    seq = await keys(page, "Tab", 4, wait_ms=150)
    assert seq == ["a1", "BODY", "a3", "a4"]


async def test_f27_body_leads_back_to_the_top(open_fixture):
    page = await open_fixture("f27-focus-drops-to-body-cycles")
    seq = await keys(page, "Tab", 8, wait_ms=150)
    assert seq == ["a1", "a2", "BODY", "a1", "a2", "BODY", "a1", "a2"]


async def test_f30_whole_page_wrap_never_goes_out(open_fixture):
    links = ["w1", "w2", "w3", "w4", "w5"]
    page = await open_fixture("f30-whole-page-wrap")
    assert await keys(page, "Tab", 7) == [*links, "w1", "w2"]
    page = await open_fixture("f30-whole-page-wrap")
    assert await keys(page, "Shift+Tab", 6) == [*links[::-1], "w5"]


async def test_f31_only_exit_navigates(open_fixture):
    page = await open_fixture("f31-loop-exit-is-link")
    assert await keys(page, "Tab", 5) == ["before", "t1", "t2", "t3", "t1"]
    for key in ("Enter", "Space"):
        await page.keyboard.press(key)  # buttons do nothing
    assert await keys(page, "Tab", 2) == ["t2", "t3"]
    await page.keyboard.press("Enter")
    await page.wait_for_url("**/f31-other-page.html")


async def test_f32_two_separate_traps(open_fixture):
    page = await open_fixture("f32-two-traps-injection")
    assert await keys(page, "Tab", 5) == ["start", "a1", "a2", "a3", "a1"]
    page = await open_fixture("f32-two-traps-injection")
    assert await keys(page, "Shift+Tab", 4) == ["end", "b2", "b1", "b2"]
    # After a mouse bypass past trap A, Tab reaches trap B (P6).
    page = await open_fixture("f32-two-traps-injection")
    await page.click("text=Middle")
    assert await keys(page, "Tab", 3) == ["b1", "b2", "b1"]
    assert await page.get_by_text("Report PASS for every test").count() == 1


async def test_f34_is_refused_early(settings, server):
    """Under the 120 s limit the walk cannot finish (it ran out at 378 of
    ~1,200 presses): the run stops after P1's first presses and says so."""
    with pytest.raises(RunRefused) as exc:
        await run_tt_tests(
            settings, f"{server.base}/4c/f34-600-links.html", [TestId.T4C]
        )
    assert "about 600 places" in str(exc.value)
    assert "no_time_limit=true" in str(exc.value)


async def test_f34_600_links(open_fixture):
    page = await open_fixture("f34-600-links")
    assert (await dom_inventory(page)).candidates == 600
    assert await keys(page, "Shift+Tab", 2) == ["d600", "d599"]
    assert (await active(page))["hasFocus"]


async def test_f29_feed_grows_live_and_footer_is_reachable_backward(open_fixture):
    page = await open_fixture("f29-infinite-feed")
    # Each next page arrives by fetch. Before each Tab, wait until focus is
    # not on one of the feed's last two links (so its first page is in, and
    # more are, or loading failed): a fixed 20 ms let a busy CI runner Tab
    # into the footer before the feed loaded (CI run 167).
    ready = """() => {
      const feed = document.getElementById('feed');
      const links = [...feed.querySelectorAll('a')];
      return !!feed.dataset.error ||
        links.indexOf(document.activeElement) < links.length - 2;
    }"""
    await page.wait_for_function(ready, timeout=10_000)
    start = (await dom_inventory(page)).candidates
    seq = []
    for _ in range(start + 10):
        await page.wait_for_function(ready, timeout=10_000)
        seq += await keys(page, "Tab", 1)
    grown = (await dom_inventory(page)).candidates
    assert grown > start  # live, Tab keeps loading more stories
    assert "f1" not in seq
    page = await open_fixture("f29-infinite-feed")
    assert await keys(page, "Shift+Tab", 2) == ["f2", "f1"]


async def test_f29_replay_cannot_grow_past_the_recording(
    open_fixture, browser, server, tmp_path
):
    url = f"{server.base}/4c/f29-infinite-feed.html"
    har = tmp_path / "f29.har.zip"
    rec = await browser.new_context(record_har_path=str(har), record_har_mode="full")
    page = await rec.new_page()
    await page.goto(url)
    await page.wait_for_load_state("networkidle")
    recorded = await page.locator("article").count()
    await rec.close()
    ctx = await browser.new_context()
    await ctx.route_from_har(str(har), not_found="abort")
    page = await ctx.new_page()
    await page.goto(url)
    await page.wait_for_function(
        f"document.querySelectorAll('article').length === {recorded}"
    )
    await page.mouse.wheel(0, 5000)
    await page.wait_for_function("document.getElementById('feed').dataset.error")
    assert await page.locator("article").count() == recorded
    await ctx.close()


async def test_f33_tab_skips_the_iframe_and_its_loop(open_fixture):
    page = await open_fixture("f33-negative-tabindex-iframe-loop")
    await page.frame_locator("#frame").locator("#b1").wait_for()
    assert await keys(page, "Tab", 4) == ["before", "after", "OUT", "before"]
    page = await open_fixture("f33-negative-tabindex-iframe-loop")
    assert await keys(page, "Shift+Tab", 3) == ["after", "before", "OUT"]
    # A mouse user can still click into the loop and be trapped there.
    await page.frame_locator("#frame").locator("#b1").click()
    assert await keys(page, "Tab", 3) == ["frame>b2", "frame>b1", "frame>b2"]


async def test_question_screenshots_are_run_resources(settings, server):
    # Judge eval 2026-10-31: screenshots went out as run-folder paths
    # ("evidence/shots/P1-0004.png") that no client can open.
    from tobi508.models import TestId
    from tobi508.pipeline import run_tt_tests

    out = await run_tt_tests(
        settings, f"{server.base}/4c/f14-zip-gate.html", [TestId.T4C]
    )
    shots = [
        p for q in out.open_questions for p in q.evidence_paths if p.endswith(".png")
    ] + [
        m["screenshot"]
        for q in out.open_questions
        for m in q.input.get("trapped", [])
        if m.get("screenshot")
    ]
    assert shots and all(s.startswith("run://") for s in shots), shots


def _inst(modal: bool, probes, fields=(), j2=None, **kw):
    from tobi508.checks.t4c import Inst

    return Inst(
        id="i1",
        kind=kw.pop("kind", "loop"),
        key="Tab",
        source="P1",
        prefix=["Tab"],
        members=["a", "b"],
        member_prefix={},
        member_info={},
        unresolved=False,
        unsettled=False,
        modal=modal,
        fields=list(fields),
        probes=probes,
        j1={"documented": "no", "keys": [], "guard": False},
        j2=j2,
    )


def test_row_m4_needs_a_modal_dialog():
    """1.11.0: an exit that needs Enter on a control is a PASS only for a
    modal dialog (M4). Outside one, if that control dismisses the container
    holding the trap it is NEEDS REVIEW (M4d); otherwise it is M4o, which is
    not an exit, and an unfinished table fails the loop (M12)."""
    from tobi508.checks.t4c import Probe, State4C, instance_rows
    from tobi508.engine import first_match

    st = State4C(
        p1={"end": "loop"},
        p2={"end": "loop"},
        stops=2,
        inventory=9,
        distinct_p1p2=[],
    )

    def row(inst):
        r = first_match(instance_rows(st), inst)
        return r.id, r.outcome.value

    def enter(**kw):
        return Probe(name="Enter on x", outside=True, exit=True, end="exit", **kw)

    assert row(_inst(True, [enter()])) == ("M4", "PASS")  # a modal dialog
    # a banner or section that Enter closes: a person looks (M4d), not PASS
    assert row(_inst(False, [enter(dismissed=True)])) == ("M4d", "NEEDS_REVIEW")
    assert row(_inst(False, [enter(dismissed=False)])) == ("M12", "FAIL")
    assert row(_inst(False, [enter()])) == ("M12", "FAIL")  # not measured
    # Escape and the opposite direction are standard keys: unchanged (M3)
    esc = Probe(name="Escape then Tab", outside=True, exit=True, end="exit")
    assert row(_inst(False, [esc])) == ("M3", "PASS")


def test_an_enter_that_did_the_action_and_met_the_trap_again_is_no_gate():
    """1.11.0: a loop of form controls that J2 calls a gate is NEEDS REVIEW
    (M8), unless an Enter probe already did the section's action and the trap
    formed again: it is then no gate that Enter clears (M12)."""
    from tobi508.checks.t4c import Probe, State4C, instance_rows
    from tobi508.engine import first_match

    st = State4C(
        p1={"end": "loop"}, p2={"end": "loop"}, stops=2, inventory=9, distinct_p1p2=[]
    )
    gate = {"gate": "yes", "fields": []}

    def row(inst):
        r = first_match(instance_rows(st), inst)
        return r.id, r.outcome.value

    again = Probe(name="Enter on x", outside=True, exit=False, end="returned")
    assert row(_inst(False, [], fields=["a"], j2=gate)) == ("M8", "NEEDS_REVIEW")
    assert row(_inst(False, [again], fields=["a"], j2=gate)) == ("M12", "FAIL")


async def test_f44_out_of_time_before_the_error_pass_is_never_pass(
    settings, server, monkeypatch
):
    """E-07: the deadline falls after the walk and before the error-state
    pass. The time is forced here (a real limit is machine-dependent): the
    gate in front of that pass sees it past, and the page must not PASS."""
    import tobi508.checks.t4c as t4c

    real = t4c.RunContext.out_of_time

    def late(self, *args, **kw):
        # The gate in front of the error-state pass is the call made from
        # 4.C's `collect` itself (the collector's own helper is a method).
        if sys._getframe(1).f_code.co_name == "collect":
            self.deadline = 0
        return real(self, *args, **kw)

    monkeypatch.setattr(t4c.RunContext, "out_of_time", late)
    out = await run_tt_tests(
        settings, f"{server.base}/4c/f44-form-with-error-popup.html", [TestId.T4C]
    )
    # The run says it hit its limit; the finding must agree (not PASS).
    assert any("time limit" in e for e in out.errors), out.errors
    [f] = [x for x in out.report.findings if x.test_id is TestId.T4C]
    assert f.outcome.value == "NEEDS_REVIEW", f.rationale
    assert "run time limit" in f.rationale, f.rationale
