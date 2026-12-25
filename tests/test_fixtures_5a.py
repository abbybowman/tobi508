"""5.A (3.3.2) and 5.C (1.3.1, 4.1.2) on custom fixtures (the Baseline
Alignment TC10.A and TC10.E cases are in test_baseline_cases.py). Expected
outcomes and scripted answers (what a correct agent would say) live here,
never in a page."""

from __future__ import annotations

import re

import pytest

from tobi508.models import Answer, ChoiceAnswer, Outcome, TestId
from tobi508.pipeline import answer_questions, run_tt_tests

from .conftest import FIXTURES
from .drafts import drafts  # noqa: F401 (a fixture)
from .harness import instance_rows, run_tests
from .harness_4c import assert_plain


def labeled(q: str) -> dict:
    return {"J1": {"choice": "labeled", "quote": q}}


NOT_LABELED = {"J1": {"choice": "not_labeled"}}
COMPLETE = {"J1": {"choice": "complete"}}
NOT_PURPOSE = {"J1": {"choice": "not_purpose"}}


def missing(q: str) -> dict:
    return {"J1": {"choice": "missing", "quote": q}}


# name -> test -> expected outcome, instance rows (non-PASS rows are listed
# in the finding; PASS rows too, as instance_rows reads the trace), answers.
EXPECTED: dict[str, dict] = {
    # Step 35a (#134): pages with no <form> element (round 3's applications).
    # f56: the header's "SDE" button is named "SDESDE" (an icon's text and
    # the label run together): M5 (5.C 1.16.0), where J1 was unsure. Its 5.B
    # grouping is in test_fixtures_5b.py.
    "f56-no-form-header-switcher": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        # 5.B 1.14.0: the judge eval reads it (test_fixtures_5b.py checks
        # which items J1 is shown).
        "5.B": {"outcome": "PASS"},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M6"], "answers": COMPLETE},
    },
    "f57-no-form-header-search": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        # 5.B 1.14.0: the judge eval reads it (test_fixtures_5b.py checks
        # which items J1 is shown).
        "5.B": {"outcome": "PASS"},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M6"], "answers": COMPLETE},
    },
    # #137 step 35c (5.C 1.18.0): an event card that is a button shows its
    # own time; the name leaves the time out. A control's own content is not
    # an instruction or cue for using it (J1 complete). Round 3's community
    # home ("GMT" on a card).
    "f58-event-card-button": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {
            "outcome": "PASS",
            "rows": ["M5", "M6", "M6", "M6"],
            "answers": COMPLETE,
        },
    },
    # #137 step 35d (5.A 1.18.0): a checkbox the page's style hides is read
    # from its label[for]; its label is shown (M2), as the file field's.
    "f59-styled-checkbox-label": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.B": {"outcome": "PASS"},  # the judge eval reads it
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    "f01-visually-hidden-label": {
        "5.A": {"outcome": "FAIL", "rows": ["M5"], "answers": NOT_LABELED},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    "f02-aria-label-only": {
        "5.A": {"outcome": "FAIL", "rows": ["M5"], "answers": NOT_LABELED},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    # 5.A 1.8.0 (Abby, 2026-11-13): a button that goes with the field labels
    # it whatever its words (TT p. 25 Note 3); whether "Subscribe" says what
    # to enter is 5.B's (FAIL, as ACT cc0f0a's "Go").
    "f40-subscribe-button-only-cue": {
        "5.A": {"outcome": "PASS", "rows": ["M4"], "answers": labeled("Subscribe")},
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M5"]},  # no name at all
        # 5.B 1.6.0: checked in test_fixtures_5b.py; the judge eval reads it.
        "5.B": {"outcome": "FAIL"},
    },
    # The nearest case that must still FAIL: a form's Continue button below
    # several fields labels none of them.
    "f41-continue-below-several-fields": {
        "5.A": {"outcome": "FAIL", "rows": ["M2", "M2", "M5"], "answers": NOT_LABELED},
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M5", "M5", "M5"]},
    },
    # H-02 (5.C 1.9.0): a label in Cyrillic or Japanese gave no words, so
    # M5 passed whatever the field announced. f43 is the nearest page that
    # must still PASS: the same labels, announced in full (the label is the
    # name, so the words match in any script).
    "f42-non-latin-labels-not-announced": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {"outcome": "FAIL", "rows": ["M8", "M8"], "answers": NOT_PURPOSE},
    },
    "f43-non-latin-labels-announced": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    # H-01 (5.A 1.10.0): a label's text is what a person can see. A label
    # showing only "*" (its words in a screen-reader-only span), an empty
    # label wrapping a drop-down, and a label pushed off screen with
    # text-indent are no visible label: J1 asks, and "not labeled" FAILs.
    "f44-label-words-hidden": {
        "5.A": {"outcome": "FAIL", "rows": ["M5", "M5", "M5"], "answers": NOT_LABELED},
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M5", "M6"], "answers": COMPLETE},
    },
    # Part D (5.A and 5.C 1.10.0): fields inside web components are read like
    # any field; inside one, the name comes from Chrome's accessibility tree
    # (ANDI does not analyse shadow roots). Each PASS has a twin that FAILs.
    "f45-shadow-labelled": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M5"]},
    },
    # f45's twin for 5.A: the field's only text is its placeholder.
    "f46-shadow-placeholder-only": {
        "5.A": {"outcome": "FAIL", "rows": ["M3"]},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    # A label filled through a slot is the field's label, seen and announced.
    "f47-shadow-slotted-label": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    # f45's twin for 5.C: aria-labelledby cannot reach out of a shadow root,
    # so the field has no name although the text is right there.
    "f48-shadow-labelledby-outside": {
        "5.A": {"outcome": "PASS", "rows": ["M4"], "answers": labeled("Search terms")},
        "5.C": {"outcome": "FAIL", "rows": ["M3"]},
    },
    # Web components inside a web component, the same tag twice.
    "f49-shadow-nested": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    # Part D (5.A, 5.C 1.11.0): each frame is opened as a page of its own on
    # the replay and read with ANDI there (Abby, 2026-11-14). The same site
    # and another site (localhost against 127.0.0.1) read alike; each PASS
    # has a twin in a frame from another site that FAILs.
    "f50-frame-same-site-labelled": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M5"]},
    },
    "f51-frame-other-site-labelled": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M5"]},
    },
    # f51's twin for 5.A: the field's only text is its placeholder.
    "f52-frame-other-site-placeholder-only": {
        "5.A": {"outcome": "FAIL", "rows": ["M3"]},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    # #137 step 37 (5.A 1.18.0): the field's words are on the page beside
    # the frame, not in it. Pictured and read in place, J1 sees them (round
    # 2's 4914: FAIL by M3 on the frame opened alone, key Pass).
    "f60-frame-label-beside-it": {
        "5.A": {"outcome": "PASS", "rows": ["M4"], "answers": labeled("Mission name")},
        "5.B": {"outcome": "PASS"},  # the judge eval reads it
        "5.C": {"outcome": "FAIL", "rows": ["M3"]},
    },
    # #137: two frames with one address, a label beside the first only. Each
    # field is pictured in its own frame, so the second is not given the
    # first's label (it was: 5.A PASS).
    "f73-two-frames-one-address": {
        "5.A": {
            "outcome": "FAIL",
            "rows": ["M4", "M5"],
            "answers": labeled("Mission name") | {"c2-J1": {"choice": "not_labeled"}},
        },
        "5.B": {"outcome": "PASS"},  # the judge eval reads it
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M3"]},
    },
    # #137 steps 35d and 37 together: a checkbox the frame's style hides is
    # pictured from its shown label in the frame too (its picture was 1 px
    # wide).
    "f74-frame-styled-checkbox": {
        "5.A": {
            "outcome": "PASS",
            "rows": ["M4"],
            "answers": labeled("Send it to me"),
        },
        "5.B": {"outcome": "PASS"},  # the judge eval reads it
        "5.C": {"outcome": "FAIL", "rows": ["M3"]},
    },
    # #137 step 37 (5.B 1.16.0): a button's words that name the setting it
    # changes ("Arrange by:" beside a list of orders) are descriptive; round
    # 2's search page. 5.B is read by the judge eval.
    "f61-order-button-beside-list": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2i"]},
        "5.B": {"outcome": "PASS"},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M5", "M5"]},
    },
    # #137 step 29 (5.A 1.18.0): a picture drawn inside the field (its own
    # background on a dark bar, as round 3's Drupal header; or an image over
    # the box, as round 3's forum) goes to J1 instead of M3. Whether it
    # describes the field is 5.B's: an unrelated picture passes 5.A and fails
    # 5.B (f64). 5.B is read by the judge eval.
    "f62-search-box-picture-in-dark-bar": {
        "with": ["5.A"],  # 5.B judges the picture 5.A calls graphic
        "5.A": {
            "outcome": "PASS",
            "rows": ["M4"],
            "answers": {
                "J1": {"choice": "graphic", "reasons": "a picture drawn in the box"}
            },
        },
        "5.B": {"outcome": "PASS"},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    "f63-search-box-picture-over-it": {
        "with": ["5.A"],  # 5.B judges the picture 5.A calls graphic
        "5.A": {
            "outcome": "PASS",
            "rows": ["M4"],
            "answers": {
                "J1": {"choice": "graphic", "reasons": "a picture drawn in the box"}
            },
        },
        "5.B": {"outcome": "PASS"},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    "f64-search-box-unrelated-picture": {
        "with": ["5.A"],  # 5.B judges the picture 5.A calls graphic
        "5.A": {
            "outcome": "PASS",
            "rows": ["M4"],
            "answers": {
                "J1": {"choice": "graphic", "reasons": "a picture drawn in the box"}
            },
        },
        "5.B": {"outcome": "FAIL"},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    # #137 (5.A 1.18.0): on a page that scrolls smoothly, pass L scrolls at
    # once, so its read and picture of a field far down agree (round 3's FITS
    # verifier: the checkbox's own label read as not shown, the picture taken
    # of the file button above it).
    "f66-smooth-scroll-checkbox-in-label": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    # #137 (5.A 1.18.0): a <button role="checkbox" value="on"> beside the
    # field shows no words; "on" is never its text (round 2's 5340).
    "f67-button-checkbox-value-on": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        # The checkbox button has no name at all: 5.C fails it (M3).
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M5", "M5"]},
    },
    # #137 (5.A 1.19.0): a drop-down's shown option is its value, not a
    # label (round 2's 4914, "WheatYields.01000_print.jpg"; Abby's key
    # corrected to Fail, 2026-11-29).
    "f68-select-shows-a-value": {
        "5.A": {"outcome": "FAIL", "rows": ["M5"], "answers": NOT_LABELED},
        "5.C": {"outcome": "FAIL", "rows": ["M3"]},
    },
    # A first option that is a prompt ("Choose a file format"), nothing else
    # beside it: testers differ, so J1 is unsure and a person decides.
    "f69-select-shows-a-prompt": {
        "5.A": {
            "outcome": "NEEDS_REVIEW",
            "rows": ["M6"],
            "answers": {"J1": {"choice": "unsure"}},
        },
        "5.C": {"outcome": "FAIL", "rows": ["M3"]},
    },
    # #137 (5.A 1.20.0): the arrow a style draws as a background picture is
    # part of the drop-down, not a label; a globe drawn in it still counts.
    "f75-select-arrow-is-a-background": {
        "5.A": {"outcome": "FAIL", "rows": ["M5"], "answers": NOT_LABELED},
        "5.C": {"outcome": "FAIL", "rows": ["M3"]},
    },
    "f76-select-with-globe-and-arrow": {
        "5.A": {
            "outcome": "PASS",
            "rows": ["M4"],
            "answers": {
                "J1": {"choice": "graphic", "reasons": "a globe drawn in the box"}
            },
        },
        "5.C": {"outcome": "FAIL", "rows": ["M3"]},
    },
    # #137 (5.B 1.17.0): a button a press shows to only show and hide a
    # panel is not judged by 5.B (round 2's 5144); one that adds a field is.
    # Their 5.B items are checked in test_fixtures_5b.py; the judge eval
    # reads 5.B.
    "f70-button-shows-and-hides-panel": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2", "M2"]},
        "5.B": {"outcome": "PASS"},
        "5.C": {
            "outcome": "PASS",
            "rows": ["M5", "M6", "M6", "M6"],
            "answers": COMPLETE,
        },
    },
    "f72-frame-button-shows-and-hides-panel": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2", "M2"]},
        "5.B": {"outcome": "PASS"},
        "5.C": {
            "outcome": "PASS",
            "rows": ["M5", "M6", "M6", "M6"],
            "answers": COMPLETE,
        },
    },
    "f71-button-adds-a-field": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.B": {"outcome": "PASS"},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M5"]},
    },
    # f51's twin for 5.C: the text above the field is not its name.
    "f53-frame-other-site-unnamed": {
        "5.A": {"outcome": "PASS", "rows": ["M4"], "answers": labeled("Email address")},
        "5.C": {"outcome": "FAIL", "rows": ["M3"]},
    },
    "f03-date-format-outside-label": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {
            "outcome": "FAIL",
            "rows": ["M5", "M7"],
            "answers": missing("MM/DD/YYYY"),
        },
    },
    "f04-required-marker-not-announced": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {"outcome": "FAIL", "rows": ["M5", "M7"], "answers": missing("*")},
    },
    # 5.C 1.4.0: the "*" is drawn by CSS (::after) on an empty span beside
    # the label, so no text node holds it and the name does not include it;
    # it counts as shown, and the field is not marked required.
    "f21-required-marker-from-css": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {
            "outcome": "FAIL",
            "rows": ["M5", "M5", "M7"],
            "answers": missing("*"),
        },
    },
    "f05-radio-question-not-grouped": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {
            "outcome": "FAIL",
            "rows": ["M5", "M7", "M7"],
            "answers": missing("Are you a veteran?"),
        },
    },
    "f06-radio-question-grouped": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M5"]},
    },
    "f07-phone-parts-unnamed": {
        "5.A": {
            "outcome": "PASS",
            "rows": ["M2", "M4", "M4"],
            "answers": labeled("Phone number"),
        },
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M3", "M5", "M5"]},
    },
    "f08-table-column-headers": {
        "5.A": {
            "outcome": "PASS",
            "rows": ["M4", "M4"],
            "answers": labeled("Full name"),
        },
        "5.C": {"outcome": "PASS", "rows": ["M5", "M6", "M6"], "answers": COMPLETE},
    },
    "f09-icon-search-box": {
        # 5.A 1.8.0: its "Go" button is in the search form (M2i).
        "5.A": {"outcome": "PASS", "rows": ["M2i"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    "f10-floating-label-focus-tip": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {
            "outcome": "FAIL",
            "rows": ["M5", "M7"],
            "answers": missing("Use 5 digits"),
        },
    },
    "f11-unnamed-buttons": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M3", "M5"]},
    },
    # Its image must be taken after scrolling (viewport clip coordinates).
    "f13-field-below-the-fold": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    # Pass R (4.F) opens the disclosure; the "Other" field it reveals is read
    # on that replay.
    "f12-revealed-other-field": {
        "with": ["4.F"],
        "5.A": {"outcome": "PASS", "rows": ["M2", "M4"], "answers": labeled("Other:")},
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M5", "M5", "M5"]},
    },
    # Two options under one legend, nothing beside either: the legend asks
    # the question and labels neither answer.
    "f14-blank-options-under-legend": {
        "5.A": {"outcome": "FAIL", "rows": ["M2o", "M2o"]},
        "5.C": {"outcome": "FAIL", "rows": ["M3o", "M3o", "M5"]},
    },
    # A single option: its legend is its label.
    "f15-single-checkbox-under-legend": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    # The button beside the box labels it (G167): J1, not M3.
    "f16-search-button-beside-box": {
        # 5.A 1.8.0: the button is in the search form (M2i).
        "5.A": {"outcome": "PASS", "rows": ["M2i"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    # Post-round 1 fix 10: a header's menu button beside a placeholder-only
    # search box does not label it (5.A 1.2.0): M3, no question. Its name
    # comes from a hidden <label>, so screen readers announce "Search".
    # Fix 9b (5.A-5.C 1.3.0/1.5.0): what a menu, tab or filter shows when
    # opened is read like the page at load. A filter whose choices add remove
    # buttons that all announce "X" while the rows differ: one question for
    # the set (decision 1).
    "f22-filter-adds-remove-buttons": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2", "M2"]},
        "5.C": {
            "outcome": "FAIL",
            "rows": ["M5", "M5", "M5", "M5", "M7", "M7"],
            "answers": missing("Earth; Sun"),
        },
    },
    # An accordion hides a text field with no label.
    "f23-accordion-unlabeled-field": {
        "5.A": {"outcome": "FAIL", "rows": ["M5"], "answers": NOT_LABELED},
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M5"]},
    },
    # A collapsed control that opens nothing: what it should hold was not
    # checked (guard RV), never a PASS.
    "f24-trigger-opens-nothing": {
        "5.A": {"outcome": "NEEDS_REVIEW", "rows": ["M2"]},
        "5.C": {"outcome": "NEEDS_REVIEW", "rows": ["M5", "M5"]},
    },
    # C-03: a menu trigger written as <a href="#"> adds "#" to the address.
    # That is not a navigation, so the menu is read and its unlabeled field
    # is found, as in f23 (before: dropped unread, PASS).
    "f25-hash-link-opens-menu": {
        "5.A": {"outcome": "FAIL", "rows": ["M2", "M5"], "answers": NOT_LABELED},
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M5", "M5"]},
    },
    # H-15: the only field is in a <fieldset disabled>: disabled, so no field
    # for either test (5.A and 5.C said NEEDS REVIEW while 5.B and 5.D said
    # DOES NOT APPLY on the same page).
    "f26-field-in-disabled-fieldset": {
        "5.A": {"outcome": "DNA", "rows": []},
        "5.C": {"outcome": "DNA", "rows": []},
    },
    # Post-round 2 fix 8 (5.A 1.5.0, 1.7.0; svs.gsfc.nasa.gov's site search,
    # key Pass on 7 pages): a placeholder-only box whose input group holds
    # icon buttons (a magnifier submit, a clear button) has a graphic label
    # (M2i).
    "f27-icon-buttons-in-search-group": {
        "5.A": {"outcome": "PASS", "rows": ["M2i"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M5"]},
        # 5.B 1.5.0: checked in test_fixtures_5b.py; the judge eval reads it.
        "5.B": {"outcome": "PASS"},
    },
    # The nearest case that must still FAIL: the icon button in the box's
    # group opens a menu, so it says nothing about the field (M3 as f18;
    # round 1's key failed nasa.gov's box with "no magnifier glass icon").
    "f28-menu-icon-in-search-group": {
        "5.A": {"outcome": "FAIL", "rows": ["M3"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    # 5.A 1.7.0 (Abby, 2026-11-13; TT p. 25 Note 3, "regardless of
    # accuracy"): an icon button that is part of the box is a label
    # provided, whatever it shows: an arrow (unclear, so 5.B's judge may
    # answer unsure) or an envelope on a search box (names something else);
    # 5.B judges whether it describes the box (test_fixtures_5b.py).
    "f37-arrow-icon-in-search-group": {
        "5.A": {"outcome": "PASS", "rows": ["M2i"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
        # 5.B 1.5.0: checked in test_fixtures_5b.py; the judge eval reads it.
        "5.B": {"outcome": "FAIL"},
    },
    "f39-envelope-icon-on-search-box": {
        "5.A": {"outcome": "PASS", "rows": ["M2i"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
        # 5.B 1.5.0: checked in test_fixtures_5b.py; the judge eval reads it.
        "5.B": {"outcome": "FAIL"},
    },
    # The nearest case that must still FAIL: a logo that only sits near the
    # box, outside its form, is not part of it: pass L does not count it, M3.
    "f38-logo-beside-search-box": {
        "5.A": {"outcome": "FAIL", "rows": ["M3"]},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
        # 5.B 1.5.0: checked in test_fixtures_5b.py; the judge eval reads it.
        "5.B": {"outcome": "DNA"},
    },
    # 5.B 1.10.0 (step 29): a picture beside a box with no words and no form;
    # 5.A asks J1 (here graphic). 5.B's cases are in test_fixtures_5b.py.
    "f54-picture-beside-unlabelled-box": {
        "5.A": {
            "outcome": "PASS",
            "rows": ["M4"],
            "answers": {
                "J1": {"choice": "graphic", "reasons": "a magnifier beside it"}
            },
        },
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    # The nearest case that must keep 5.A FAIL and 5.B DOES NOT APPLY (round
    # 1's nasa.gov): a placeholder-only search box with no icon.
    "f55-placeholder-only-search-no-icon": {
        "5.A": {"outcome": "FAIL", "rows": ["M3"]},
        "5.C": {"outcome": "PASS", "rows": ["M5"]},
    },
    "f18-header-menu-beside-search": {
        "5.A": {"outcome": "FAIL", "rows": ["M3"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5", "M5"]},
    },
    # Post-round 1 (5.C 1.2.0): three filter boxes whose only gap is the
    # set's question (a heading, not announced): one J1 for the set, its
    # answer recorded for each box. Judge eval run 22's agent answered
    # missing "Mission status": the heading is the set's question (TT 5.C
    # Note 4), and since 1.3.0 a quote from the heading over an option
    # passes M7's check (Abby, 2026-11-06).
    # Post-round 2 fix 9c (5.C 1.7.0): the heading sits directly over the
    # set, so it is the set's question; not announced, it fails without a
    # question (M3h), as the judge's "missing" answer did before.
    "f19-filter-boxes-under-heading": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2", "M2"]},
        "5.C": {"outcome": "FAIL", "rows": ["M3h", "M3h", "M3h"]},
    },
    # Fix 9c (svs.gsfc.nasa.gov Home): result cards added inside the filter
    # form no longer reach a box's nearby text ("ID: 15116"), and each set's
    # heading sits directly over it: M3h, no question (36 questions before).
    "f29-filter-sets-over-result-cards": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2", "M2", "M2"]},
        "5.C": {"outcome": "FAIL", "rows": ["M3h", "M3h", "M3h", "M3h", "M5"]},
    },
    # The nearest case that must still FAIL: the question is a paragraph,
    # not a heading, and each option's label wraps it. Text in a block of
    # its own (no link, no other option) stays the option's nearby text.
    "f30-question-text-over-wrapped-options": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {
            "outcome": "FAIL",
            "rows": ["M5", "M7", "M7"],
            "answers": missing("Are you a veteran?"),
        },
    },
    # A heading with text between it and the set may be a section title
    # (Note 5): still J1's.
    "f31-heading-then-intro-over-set": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2"]},
        "5.C": {
            "outcome": "FAIL",
            "rows": ["M7", "M7"],
            "answers": missing("Topics"),
        },
    },
    # f29 without the headings: one J1 per set, as on Home's 36 boxes
    # before fix 9c (see the test below).
    "f33-filter-sets-no-heading-over-cards": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2", "M2", "M2"]},
        "5.C": {
            "outcome": "PASS",
            "rows": ["M6", "M6", "M6", "M6"],
            "answers": COMPLETE,
        },
    },
    # Post-round 2 fix 9 (5.C 1.8.0; svs.gsfc.nasa.gov carousels on 14592,
    # 14194, Galleries, key Pass): scroll buttons that are aria-hidden and
    # outside the Tab order are in neither the Tab order nor the
    # accessibility tree, and Tab reaches every card: not components.
    "f34-hidden-scroll-buttons-off-tab-order": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M5", "M5"]},
    },
    # The nearest case that must still FAIL: the same buttons, but Tab
    # reaches them, so a screen reader user lands on a control with no name.
    "f35-hidden-scroll-buttons-in-tab-order": {
        "5.A": {"outcome": "PASS", "rows": ["M2"]},
        "5.C": {"outcome": "FAIL", "rows": ["M3", "M3", "M5", "M5"]},
    },
    # Three boxes of one name with no heading and no group: one J1 for the
    # set (1.2.0).
    "f32-filter-boxes-no-heading": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2", "M2"]},
        "5.C": {"outcome": "PASS", "rows": ["M6", "M6", "M6"], "answers": COMPLETE},
    },
    # 5.C 1.3.0 (Abby, 2026-11-06; NASA's Missions filters): two groups of
    # boxes under two headings share one field name and no group label, so
    # screen readers hear one flat list: FAIL without a question (M3s).
    "f20-filter-groups-one-name": {
        "5.A": {"outcome": "PASS", "rows": ["M2", "M2", "M2", "M2"]},
        "5.C": {"outcome": "FAIL", "rows": ["M3s", "M3s", "M3s", "M3s"]},
    },
    # Each option's words are beside it but not connected: a person looks
    # (5.A J1); screen readers announce only the question (5.C).
    "f17-option-text-not-connected": {
        "5.A": {
            "outcome": "PASS",
            "rows": ["M4", "M4"],
            "answers": {"J1": {"choice": "labeled", "quote": "Email"}},
        },
        "5.C": {"outcome": "FAIL", "rows": ["M3o", "M3o", "M5"]},
    },
}


def test_every_fixture_is_listed():
    names = {p.stem for p in (FIXTURES / "5a").glob("*.html")}
    assert names == set(EXPECTED)
    for n in names:
        assert re.fullmatch(r"f\d{2}-[a-z0-9-]+", n), n


async def run_both(settings, url: str, answers: dict[str, dict], extra) -> dict:
    """5.A and 5.C in one call (they share pass L), plus any test that
    reveals fields for them. Only 5.A and 5.C questions are answered."""
    tests = [TestId(t) for t in extra] + [TestId.T5A, TestId.T5C]
    out = await run_tt_tests(settings, url, tests)
    assert out.errors == [], out.errors
    report = out.report
    for _ in range(3):
        qs = [q for q in report.open_questions if q.test_id.value in ("5.A", "5.C")]
        if not qs:
            break
        sent = []
        for q in qs:
            by_id = answers.get(q.test_id.value) or {}
            # "c2-J1" answers one item's question, "J1" every other's.
            f = by_id.get(q.question_id.split("-", 1)[-1]) or by_id.get(
                q.question_id.rsplit("-", 1)[-1]
            )
            assert f is not None, f"{url}: no scripted answer for {q.question_id}"
            sent.append(
                Answer(
                    question_id=q.question_id,
                    choice=ChoiceAnswer(**{"reasons": "scripted test answer", **f}),
                    rationale="scripted test answer",
                    seen="scripted: the picture was not opened",
                )
            )
        res = await answer_questions(settings, out.run_id, sent)
        assert res.errors == [] and res.rejected == [], (res.errors, res.rejected)
        report = res.report
    got = {f.test_id.value: f for f in report.findings}
    for t in ("5.A", "5.C"):
        assert_plain(got[t].summary)
    return got


@pytest.mark.parametrize("name", sorted(EXPECTED))
async def test_outcome(name, settings, server, drafts):  # noqa: F811
    e = EXPECTED[name]
    got = await run_both(
        settings,
        f"{server.base}/5a/{name}.html",
        {t: e[t].get("answers") or {} for t in ("5.A", "5.C")},
        e.get("with", []),
    )
    for t in ("5.A", "5.C"):
        f = got[t]
        assert (f.outcome.value, instance_rows(f)) == (
            e[t]["outcome"],
            e[t]["rows"],
        ), (t, f.rationale, f.summary)


async def test_options_of_one_set_are_asked_about_once(settings, server, drafts):  # noqa: F811
    """5.C 1.2.0 (post-round 1: a NASA page asked 56 alike questions, one
    per filter box, and the agent answered none of them)."""
    out = await run_tt_tests(
        settings,
        f"{server.base}/5a/f32-filter-boxes-no-heading.html",
        [TestId.T5C],
    )
    qs = [q for q in out.report.open_questions if q.test_id is TestId.T5C]
    assert len(qs) == 1, [q.question_id for q in qs]
    [q] = qs
    assert len(q.also_instances) == 2
    assert [c["visible"] for c in q.input["components"]] == [
        ["Active"],
        ["Future"],
        ["Past"],
    ]


async def test_same_named_buttons_are_asked_about_once_with_each_rows_text(
    settings,
    server,
    drafts,  # noqa: F811
):
    """5.C 1.5.0, fix 9b decision 1 (NASA Home: twelve remove buttons, all
    announced alike, each beside a different filter)."""
    out = await run_tt_tests(
        settings,
        f"{server.base}/5a/f22-filter-adds-remove-buttons.html",
        [TestId.T5C],
    )
    qs = [q for q in out.report.open_questions if q.test_id is TestId.T5C]
    assert len(qs) == 1, [q.question_id for q in qs]
    [q] = qs
    assert len(q.also_instances) == 1  # two buttons, one question
    assert [c["announced"] for c in q.input["components"]] == [
        {"name (ANDI)": "X"},
        {"name (ANDI)": "X"},
    ]
    assert [c["visible"] for c in q.input["components"]] == [
        ["X", "Earth"],
        ["X", "Sun"],
    ]


async def test_a_quote_for_a_button_set_may_hold_words_of_several_rows(
    settings,
    server,
    drafts,  # noqa: F811
):
    url = f"{server.base}/5a/f22-filter-adds-remove-buttons.html"

    async def rows(quote):
        got = await run_both(settings, url, {"5.A": {}, "5.C": missing(quote)}, [])
        return got["5.C"].outcome.value, instance_rows(got["5.C"])[-2:]

    # words from one row, from both rows, and a quote shown on no button's row
    assert await rows("Earth") == ("FAIL", ["M7", "M7"])
    assert await rows("Earth; Sun") == ("FAIL", ["M7", "M7"])
    out, last = await rows("Moon")  # the Moon row is not on the page's buttons
    assert out == "NEEDS_REVIEW" and last == ["M9", "M9"]
    # the button's own announced word is not a missing word
    assert (await rows("X"))[0] == "NEEDS_REVIEW"


async def test_result_cards_do_not_reach_a_filter_boxs_text(settings, server, drafts):  # noqa: F811
    """Post-round 2 fix 9c (5.C 1.7.0; svs.gsfc.nasa.gov Home): result cards
    that script adds inside a filter form ("ID: 15116") are another row's
    text. Before, each box carried card text, the set merge broke, and the
    judge got one question per box."""
    out = await run_tt_tests(
        settings,
        f"{server.base}/5a/f33-filter-sets-no-heading-over-cards.html",
        [TestId.T5C],
    )
    qs = [q for q in out.report.open_questions if q.test_id is TestId.T5C]
    assert len(qs) == 2, [q.question_id for q in qs]
    assert [[c["visible"] for c in q.input["components"]] for q in qs] == [
        [["Earth"], ["Sun"]],
        [["Visualization"], ["Animation"]],
    ]


async def test_a_star_quoted_as_the_label_is_no_label(settings, server, drafts):  # noqa: F811
    """5.A 1.12.0 (H-01): the judge eval of 2026-11-14 answered "labeled"
    quoting the "*" a field shows while its words are hidden. A quote with no
    word is no label: never PASS on it."""
    got = await run_both(
        settings,
        f"{server.base}/5a/f44-label-words-hidden.html",
        {"5.A": labeled("*"), "5.C": COMPLETE},
        [],
    )
    f = got["5.A"]
    assert f.outcome is not Outcome.PASS, f.summary
    assert "M4" not in instance_rows(f), (instance_rows(f), f.rationale)


def test_a_name_with_visible_words_run_together_holds_them():
    """5.C 1.16.0 (M5, step 35a, #134): ANDI reads an icon's text and the
    label run together ("SDESDE" for the visible "SDE", round 3's SDE home
    and MySearchStory). A word made only of visible words holds them; part
    of a word never does."""
    from tobi508.checks.t5c import holds, words

    assert holds("SDE", words("SDESDE"))
    assert holds("First name", words("FirstName"))
    assert holds("SEARCH", words("SEARCHsearch-icon"))
    assert not holds("Go", words("Google"))
    assert not holds("Name", words("Surname"))
    assert not holds("Email address", words("Emailaddr"))


async def test_a_frame_field_is_pictured_in_place(settings, server, drafts):  # noqa: F811
    """#137 step 37 (5.A 1.18.0): J1's picture of a frame's field is taken in
    the frame on its page, with the page's words beside the frame in its
    text, whatever J1 then answers (not only when it fails)."""
    from PIL import Image

    out = await run_tt_tests(
        settings, f"{server.base}/5a/f60-frame-label-beside-it.html", [TestId.T5A]
    )
    [q] = [q for q in out.report.open_questions if q.question_id.endswith("-J1")]
    assert "Mission name" in q.input["text"], q.input
    run_dir = settings.runs_dir / out.run_id
    rel = q.input["image_a"].split("/", 3)[-1]
    img = Image.open(run_dir / rel).convert("RGB")
    red = sum(1 for p in img.getdata() if p[0] > 170 and p[1] < 60 and p[2] < 70)
    assert red > 200, red  # the page's red tag beside the frame is in it


async def test_two_frames_with_one_address_are_each_read_in_place(
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 step 37: a frame is found again by its place in the page, not by
    its address alone, so the second field never shows the words beside the
    first (principle 3)."""
    out = await run_tt_tests(
        settings, f"{server.base}/5a/f73-two-frames-one-address.html", [TestId.T5A]
    )
    qs = [q for q in out.report.open_questions if q.question_id.endswith("-J1")]
    assert [q.input["text"] for q in qs] == [["Mission name"], []]


async def test_a_frame_checkbox_is_pictured_from_its_label(
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 steps 35d and 37: the picture in the frame shows the label."""
    from PIL import Image

    out = await run_tt_tests(
        settings, f"{server.base}/5a/f74-frame-styled-checkbox.html", [TestId.T5A]
    )
    [q] = [q for q in out.report.open_questions if q.question_id.endswith("-J1")]
    rel = q.input["image_a"].split("/", 3)[-1]
    with Image.open(settings.runs_dir / out.run_id / rel) as img:
        assert img.width > 100, img.size


async def test_out_of_time_keeps_no_frame_alone_picture():
    """#137 step 37: when there is no time to picture a frame's field in
    place, it has no picture, never the one of the frame opened alone."""
    from types import SimpleNamespace

    from tobi508.labels import Comp, LabelsPass, _picture_in_place

    c = Comp(n=1, kind="text field", css="#q", entry=True, image="alone.png")
    c.frame_chain, c.frame_url = ["#f"], "https://example.gov/f"
    lp = LabelsPass(components=[c])
    await _picture_in_place(SimpleNamespace(out_of_time=lambda: True), lp)
    assert (c.image, c.pictured_in_place) == (None, False)


@pytest.mark.parametrize(
    ("name", "shown", "first"),
    [
        ("f68-select-shows-a-value", "RiceYields.01000_print.jpg", True),
        ("f69-select-shows-a-prompt", "Choose a file format", True),
    ],
)
async def test_a_drop_down_shows_j1_its_shown_option(
    name,
    shown,
    first,
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 (5.A 1.19.0): J1 is told the option a drop-down shows and
    whether it is the first, so it can tell a value from a prompt."""
    asked: list = []
    await run_tests(
        settings,
        f"{server.base}/5a/{name}.html",
        ["5.A"],
        {"5.A": {"J1": {"choice": "unsure"}}},
        asked=asked,
    )
    [q] = [q for q in asked if q.test_id is TestId.T5A]
    field = q.input["field"]
    assert (field["shown_option"], field["shown_option_is_first"]) == (shown, first)
