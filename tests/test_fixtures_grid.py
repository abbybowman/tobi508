"""The grid of hard pages (plan 2026-11-12 part I, Q-03; roadmap step 7).

One table: page by TT test. Every page of `tests/fixtures/grid/` is run
against all 22 checks in one call, with no answers to open questions, and
each cell says what the run gives today. The rule the table obeys:

* PASS only where the test really read the content (roadmap step 8:
  inside a web component or a frame too; guard CN is quiet there) and a
  fixture page, the same with one defect, must still FAIL (`fails_on`), and
* DOES NOT APPLY only with a written reason.

A cell that breaks the rule today is not hidden and not fixed here: it is
a *known wrong outcome* that names its review item
(docs/reviews/2026-11-11-code-review.md). The test still asserts the
outcome the run gives today, so the day a fix lands the cell fails and must
be updated, as an expected failure that is no longer one. A cell the grid
found that the review has no item for is `NEW-n`, described in `UNFILED`.

Expected outcomes live here, never in a page (tests/AGENTS.md, "Fixtures"). Pages
are served from `tests/fixtures/` by the shared fixture server (conftest).
Step 8 (part D) moves a cell from NEEDS REVIEW to PASS only with its twin.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

from tobi508.checks import REGISTRY
from tobi508.models import Outcome, TestId
from tobi508.pipeline import run_tt_tests

GRID = Path(__file__).parent / "fixtures" / "grid"
REVIEW = Path(__file__).parent.parent / "docs" / "reviews" / "2026-11-11-code-review.md"
# Pages another page loads: part of a grid page, not a grid page of their own.
HELPERS = {"frame-inner"}


@dataclass(frozen=True)
class Cell:
    # None: the page has nothing for this test (see `nothing_here`); the run's
    # outcome there is not part of the table.
    outcome: Outcome | None
    # No outcome: why the page is not a case for this test (a plain page, for
    # a test about something the page does not have).
    nothing_here: str | None = None
    # DOES NOT APPLY only: why the page has nothing for this test.
    nothing_for_it: str | None = None
    # A cell that breaks the rule today: (review item, what is wrong).
    known_wrong: tuple[str, str] | None = None
    # PASS only: the nearest fixture page (under tests/fixtures/) that must
    # still FAIL, read the same way; its own test file asserts the FAIL.
    fails_on: str | None = None
    # PASS earned by coverage (step 6d), instead of `fails_on`: the evidence
    # the reason names, (elements reached, elements counted), which the run's
    # rationale must show ("Walk: reached 7 of 7"), and the nearest fixture
    # page (under tests/fixtures/) that must still be NEEDS REVIEW because an
    # element was never reached; its own test file asserts that.
    reached: tuple[int, int] | None = None
    holds_on: str | None = None


def nr() -> Cell:
    return Cell(Outcome.NEEDS_REVIEW)


def passes(fails_on: str) -> Cell:
    return Cell(Outcome.PASS, fails_on=fails_on)


def earned(reached: tuple[int, int], holds_on: str) -> Cell:
    return Cell(Outcome.PASS, reached=reached, holds_on=holds_on)


def fail() -> Cell:
    return Cell(Outcome.FAIL)


def dna(reason: str) -> Cell:
    return Cell(Outcome.DNA, nothing_for_it=reason)


def na(reason: str) -> Cell:
    return Cell(None, nothing_here=reason)


def wrong(outcome: Outcome, item: str, what: str) -> Cell:
    return Cell(outcome, known_wrong=(item, what))


# Findings of the grid that the code review has no item for. Each needs a
# line in the review's list (or a fix) from whoever takes it up; none is
# fixed here.
UNFILED = {}


def _site_cells() -> dict[str, Cell]:
    """9.A to 9.C and 19.A compare with other pages; the grid gives none, so
    they cannot be performed (rows A1, 'needs other pages')."""
    return {t: nr() for t in ("9.A", "9.B", "9.C", "19.A")}


def _frame_cells() -> dict[str, Cell]:
    """What a page whose content is in a frame (same site or another) gives:
    the two frame pages read the same today."""
    # Step 8: the walk reached every stop in the frame and the readings
    # beside it read the frame, so these PASS; each names its twin, the same
    # defect in a frame, which must still FAIL (the grid's NEW-2, closed).
    return {
        # Audio that starts by itself and has no control before it: a real FAIL.
        "2.A": fail(),
        # The looping video moves by itself; essential or not is a question.
        "2.B": nr(),
        "2.C": dna(
            "no text, counter or feed on the page updates by itself; the "
            "looping video is 2.B's"
        ),
        "2.D": dna("nothing on the page changes by itself except the video (2.B)"),
        "3.A": dna(
            "the only moving thing is a grey video that never changes "
            "brightness, so nothing flashes"
        ),
        "4.A": nr(),
        "4.B": nr(),
        "4.C": passes("4c/f19-cross-origin-iframe-loop.html"),
        "4.D": passes("4d/f28-no-focus-indicator-in-frame.html"),
        "4.E": passes("4e/f14-dialog-in-frame-on-focus.html"),
        "4.F": passes("4f/f25-positive-tabindex-in-frame.html"),
        # Pass L opens the frame as a page of its own and reads it with ANDI
        # (5.A, 5.C 1.11.0; part D): both fields are labelled.
        "5.A": passes("5a/f52-frame-other-site-placeholder-only.html"),
        "5.B": nr(),
        # 5.C 1.18.0 (#137 step 37): the page's sentence above the frame is
        # read beside its fields, so J1 asks whether their names are
        # complete; no answers in the grid.
        "5.C": nr(),
        "5.D": passes("5d/f09-field-in-iframe.html"),
        # Part D, 8b (5.F 1.10.0, 5.G 1.8.0, 5.H 1.8.0): pass E reads the form
        # in its frame; it checks nothing and is a plain contact form.
        "5.F": NO_CHECKING,
        "5.G": dna(
            "the page did not check the form for errors, so there is no "
            "error to suggest a fix for"
        ),
        "5.H": CONTACT_FORM,
        **_site_cells(),
    }


CONTACT_FORM = dna(
    "the form is a plain contact form: no payment, legal agreement, change to "
    "saved data or test"
)
NO_CHECKING = dna(
    "the form has no required field and no typed field, so the page never "
    "checks it for errors"
)


# page -> test -> the cell. Review IDs in the `wrong` cells.
EXPECTED: dict[str, dict[str, Cell]] = {
    # An open shadow root with a form, a navigation block, a mouse-only
    # control, a sentence about holding a key, audio and a video.
    "shadow": {
        # N-01 (part D, 2.A 1.2.0): pass T reads the audio inside the web
        # component: it plays by itself with no control first, a real FAIL.
        "2.A": fail(),
        # N-01 (part D, 2.B 1.4.0): pass T reads media inside web
        # components; the looping video moves, essential or not is a question.
        "2.B": nr(),
        "2.C": dna(
            "no text, counter or feed on the page updates by itself; the "
            "looping video is 2.B's"
        ),
        "2.D": dna("nothing on the page changes by itself except the video (2.B)"),
        "3.A": dna(
            "the only moving thing is a grey video that never changes "
            "brightness, so nothing flashes"
        ),
        # D-03 (part D): listeners are read inside web components, so the
        # mouse-only "Show details" asks J1.
        "4.A": nr(),
        # NEW-1 (part D): the page's text includes its web components', so
        # the timing sentence asks J1.
        "4.B": nr(),
        "4.C": passes("4c/f24-open-shadow-loop.html"),
        "4.D": passes("4d/f27-no-focus-indicator-in-web-component.html"),
        "4.E": passes("4e/f13-dialog-in-web-component-on-focus.html"),
        "4.F": passes("4f/f24-positive-tabindex-in-web-component.html"),
        # D-01: pass L reads the web component (5.A, 5.C 1.10.0; part D):
        # both fields are labelled, so 5.A and 5.C PASS on their rows; 5.B
        # asks whether the labels describe the fields.
        "5.A": passes("5a/f46-shadow-placeholder-only.html"),
        "5.B": nr(),
        "5.C": passes("5a/f48-shadow-labelledby-outside.html"),
        "5.D": passes("5d/f23-web-component-shows-full-terms.html"),
        # Part D (5.F 1.9.0, 5.G 1.7.0, 5.H 1.7.0): pass E reads the form
        # inside the web component; it checks nothing and sends nothing
        # anywhere special, as the hidden-text page's form.
        "5.F": NO_CHECKING,
        "5.G": dna(
            "the page did not check the form for errors, so there is no "
            "error to suggest a fix for"
        ),
        "5.H": CONTACT_FORM,
        **_site_cells(),
    },
    # The same four things in a frame from the same site (frame-inner.html).
    "frame-same": {
        **_frame_cells(),
    },
    # The same frame from another site (localhost against 127.0.0.1): it is
    # recorded and replayed in full Chromium, so the frame is out of process.
    "frame-other": {
        **_frame_cells(),
    },
}


def _plain(reason: str, tests: tuple[str, ...]) -> dict[str, Cell]:
    return {t: na(reason) for t in tests}


WALK = ("4.A", "4.B", "4.C", "4.D", "4.E", "4.F")
FIELDS = ("5.A", "5.C", "5.D", "5.F")
NOTHING_MOVES = {
    "2.C": dna("no text, counter or feed on the page updates by itself"),
    "2.D": dna("nothing on the page changes by itself"),
}
NO_MEDIA = {
    "2.A": dna("the page has no audio or video and plays no sound"),
    "2.B": dna("nothing on the page moves, blinks or scrolls"),
    "3.A": dna("nothing on the page flashes"),
    **NOTHING_MOVES,
}

EXPECTED.update(
    {
        # More than a cap: 31 images, then a long gap, then an animated image.
        # N-06; guard CN holds 2.B and 3.A. The rest of the page is plain.
        "cap": {
            "2.A": dna("the page has no audio or video and plays no sound"),
            "2.B": nr(),
            "2.C": NOTHING_MOVES["2.C"],
            "2.D": NOTHING_MOVES["2.D"],
            # 3.A 1.4.0 reads every image: the animated one after the 31st
            # only fades from one colour to the next, so nothing flashes.
            "3.A": dna(
                "every image was read for animation (3.A 1.4.0); the animated "
                "one after the 31st fades, it does not flash"
            ),
            **_plain(
                "the cap is on images; the page has no mouse-only control, "
                "trap, menu or hidden text",
                WALK,
            ),
            **_plain("a plain labelled form; the cap is on images", FIELDS),
            "5.B": nr(),
            "5.G": nr(),
            "5.H": CONTACT_FORM,
            **_site_cells(),
        },
        # A trap in mid-page: the Search field swallows Tab; a form follows.
        "trap": {
            **NO_MEDIA,
            "4.A": nr(),
            "4.B": nr(),
            "4.C": nr(),
            "4.D": nr(),
            # NEW-3 withdrawn (step 6d): the walk stops inside the trap in both
            # directions, yet every one of the page's 7 elements is reached by
            # one of them (P1: 4, P2: 4 from the end), so "each element we could
            # reach" is all of them. 4e/f13 is the page where one was not.
            "4.E": earned((7, 7), "4e/f13-link-skipped-by-script.html"),
            "4.F": nr(),
            "5.A": na(
                "5.A read all 3 fields, the 2 after the trap too (rows c1 to "
                "c3), and their labels are plain"
            ),
            "5.B": nr(),
            "5.C": nr(),
            "5.D": nr(),
            # Fixed (M-05, step 6b): the walk ended in a trap before the last
            # field, so the form after it was never tested. The identical form
            # PASSes 5.F on cap.html: only the trap differs.
            "5.F": nr(),
            "5.G": nr(),
            "5.H": nr(),
            **_site_cells(),
        },
        # Starts late: a script plays a sound after 4.5 s, a block flashes
        # from 9 s; the watch is 6.5 s.
        "late": {
            "2.A": wrong(
                Outcome.DNA,
                "N-02",
                "a sound a script starts after about 4.5 s is not heard in "
                'the 6.5 s watch ("No audio played by itself").',
            ),
            "2.B": wrong(
                Outcome.DNA,
                "N-04",
                "a block that starts to flash after 9 s is past the 6.5 s "
                'watch ("Nothing on it moved").',
            ),
            "2.C": nr(),
            "2.D": nr(),
            "3.A": wrong(
                Outcome.DNA,
                "N-07",
                "flashing that starts after 9 s is past the capture "
                '("Nothing on this page flashes").',
            ),
            **_plain(
                "what starts late is audio and a flash; the page has no "
                "mouse-only control, trap, menu or hidden text",
                WALK,
            ),
            **_plain("a plain labelled form; what starts late is not a field", FIELDS),
            "5.B": nr(),
            "5.G": nr(),
            "5.H": CONTACT_FORM,
            **_site_cells(),
        },
        # lang="ru": Russian and Japanese labels, a Russian sentence about
        # holding a key, fields with a misleading aria-label.
        "language": {
            **NO_MEDIA,
            "4.A": na("no mouse-only control: nothing here depends on the words"),
            "4.B": wrong(
                Outcome.PASS,
                "M-03",
                "an English word list decides 4.B: the Russian sentence "
                '"Нажмите и удерживайте пробел 3 секунды" (press and hold '
                'the space bar for 3 seconds) is not found, so "nothing on '
                'this page asks you to press keys at a certain speed".',
            ),
            **_plain(
                "decided by the keyboard walk and focus pictures, not by the "
                "page's words",
                ("4.C", "4.D", "4.E", "4.F"),
            ),
            "5.A": na(
                "every field has a visible label with text (rows c1, c2); "
                "5.A asks only that one is there"
            ),
            "5.B": nr(),
            # Fixed (H-02, step 6b): the visible labels are Cyrillic and
            # Japanese and the announced names "f1" and "x1": J1 is asked.
            "5.C": nr(),
            "5.D": na("two plain text fields; nothing on the page changes on input"),
            "5.F": NO_CHECKING,
            "5.G": dna(
                "the page did not check the form for errors, so there is no "
                "error to suggest a fix for"
            ),
            "5.H": CONTACT_FORM,
            **_site_cells(),
        },
        # Words hidden from people: a screen-reader-only label and a label
        # pushed off the screen by text-indent.
        "hidden-text": {
            **NO_MEDIA,
            **_plain("no mouse-only control, trap, menu or timing text", WALK),
            # H-01 (5.A 1.10.0): a label's text is what people see, so
            # neither label counts and J1 asks.
            "5.A": nr(),
            "5.B": nr(),
            "5.C": nr(),
            "5.D": na("two plain text fields; nothing on the page changes on input"),
            "5.F": NO_CHECKING,
            "5.G": dna(
                "the page did not check the form for errors, so there is no "
                "error to suggest a fix for"
            ),
            "5.H": CONTACT_FORM,
            **_site_cells(),
        },
        # A form behind a plain button (the panel is `hidden` until a click).
        # #135 H-08: hidden.py's sweep finds the button that shows it, and
        # reveal.py opens it as a trigger: walked, read and filled. (Was
        # NEW-4: 4.A and 4.C-4.F PASS without reaching the form.)
        "form-behind-button": {
            **NO_MEDIA,
            "4.A": passes("4a/f51-form-behind-plain-button-mouse-only-submit.html"),
            "4.B": na(
                "no text about timing, hidden or shown: the panel holds only a form"
            ),
            "4.C": passes("4c/f55-form-behind-plain-button-traps.html"),
            # J1 on Subscribe's faint change: no answers in the grid.
            "4.D": nr(),
            "4.E": passes("4e/f17-menu-link-navigates-on-focus.html"),
            "4.F": passes("4f/f41-form-behind-plain-button-reached-late.html"),
            # The opened form is read (5.A-5.C) and filled (5.D, pass FO).
            "5.A": passes("5a/f23-accordion-unlabeled-field.html"),
            "5.B": nr(),  # J1, no answers in the grid
            "5.C": passes("5a/f23-accordion-unlabeled-field.html"),
            "5.D": passes("5d/f26-section-select-sends-form.html"),
            # 5.F and 5.G do not read opened content: guard CN holds them.
            **{t: nr() for t in ("5.F", "5.G")},
            # 5.H 1.9.0 reads the hidden form for applicability without
            # submitting it: an email box and Subscribe, no consequence hint.
            "5.H": dna(
                "the only form, behind a button, is an email sign-up: read "
                "for applicability (5.H 1.9.0), it makes no payment, agreement, "
                "change to saved data or test submission"
            ),
            **_site_cells(),
        },
    }
)


def _items() -> set[str]:
    """Review item IDs: a heading or a bold ID in the review file."""
    text = REVIEW.read_text()
    ids: set[str] = set()
    for m in re.finditer(r"^#### (.+)$", text, re.M):
        ids.update(re.findall(r"\b[A-Z]-\d{2}\b", m.group(1).split(" ", 1)[0]))
        ids.update(re.findall(r"\b[A-Z]-\d{2}\b", m.group(1)))
    ids.update(re.findall(r"^- \*\*([A-Z]-\d{2})\*\*", text, re.M))
    return ids


def _pages_in_folder() -> set[str]:
    return {p.stem for p in GRID.glob("*.html")} - HELPERS


# --- The table's own rules: fast, no browser --------------------------------


def test_every_grid_page_has_a_row_and_every_row_a_cell_for_every_test():
    assert set(EXPECTED) == _pages_in_folder()
    tests = {t.value for t in REGISTRY}
    for page, cells in EXPECTED.items():
        assert set(cells) == tests, (page, tests ^ set(cells))


def test_the_table_passes_only_with_a_twin_and_does_not_apply_only_with_a_reason():
    for page, cells in EXPECTED.items():
        for test, c in cells.items():
            where = (page, test)
            if c.outcome is None:
                assert c.nothing_here and len(c.nothing_here) > 20, where
                assert c.known_wrong is None and c.nothing_for_it is None, where
                continue
            assert c.nothing_here is None, where
            if c.known_wrong is not None:
                assert c.outcome in (Outcome.PASS, Outcome.DNA), where
                assert c.nothing_for_it is None, where
                assert len(c.known_wrong[1]) > 20, where
                continue
            if c.outcome is Outcome.PASS and c.reached:
                assert c.holds_on and c.fails_on is None, where
                assert c.reached[0] == c.reached[1] > 0, where
                assert (GRID.parent / c.holds_on).is_file(), where
                continue
            if c.outcome is Outcome.PASS:
                assert c.fails_on, ("PASS needs a page that must FAIL", where)
                assert (GRID.parent / c.fails_on).is_file(), where
                continue
            assert c.fails_on is None, where
            if c.outcome is Outcome.DNA:
                assert c.nothing_for_it and len(c.nothing_for_it) > 20, where
            else:
                assert c.nothing_for_it is None, where


def test_a_known_wrong_cell_names_an_item_the_review_or_this_file_has():
    known = _items()
    for page, cells in EXPECTED.items():
        for test, c in cells.items():
            if c.known_wrong is None:
                continue
            item = c.known_wrong[0]
            assert item in known or item in UNFILED, (page, test, item)
    for item in UNFILED:  # an unfiled item is used at least once
        assert any(
            c.known_wrong and c.known_wrong[0] == item
            for cells in EXPECTED.values()
            for c in cells.values()
        ), item


# --- The run ----------------------------------------------------------------


@pytest.mark.parametrize("page", sorted(EXPECTED))
async def test_each_page_gives_each_cell_its_outcome(page, settings, server):
    out = await run_tt_tests(
        settings, f"{server.base}/grid/{page}.html", [TestId(t) for t in REGISTRY]
    )
    assert out.errors == [], out.errors
    by = {f.test_id.value: f for f in out.report.findings}
    assert set(by) == {t.value for t in REGISTRY}
    off = []
    for test, c in EXPECTED[page].items():
        f = by[test]
        if c.outcome is None:
            continue  # the page has nothing for this test; the table says why
        if f.outcome is not c.outcome:
            fixed = " (a known wrong outcome: fixed? update the cell)" * bool(
                c.known_wrong
            )
            got = f"{test}: {f.outcome.value}, table says {c.outcome.value}"
            got += " :: " + f.summary[:400] + " :: " + f.rationale[:200]
            off.append(got + fixed)
        # The only outcomes that need no reason; never PASS on this page unless
        # the table says it is a known wrong outcome.
        if f.outcome is Outcome.PASS:
            assert c.known_wrong or c.fails_on or c.reached, (
                test,
                "a PASS the table does not own up to",
            )
            if c.reached:  # the evidence the reason names, not only a sentence
                assert (
                    f"Walk: reached {c.reached[0]} of {c.reached[1]}" in f.rationale
                ), (test, f.rationale)
            if c.fails_on:
                assert "CN" not in f.rows, (test, "a PASS on content not read")
        if f.outcome is Outcome.DNA:
            assert c.nothing_for_it or c.known_wrong, (test, f.summary)
    assert not off, off
