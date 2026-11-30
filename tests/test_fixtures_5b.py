"""5.B (2.4.6, labels) on the vendored W3C ACT cc0f0a cases; expected
outcomes are in fixtures/act/manifest.json (ours follow the visible label,
as DHS's verdicts do). Scripted answers (what a correct agent would say)
live here, never in a page. The TC10.A/TC10.E Baseline cases are in
test_baseline_cases.py."""

from __future__ import annotations

import json

import pytest

from .conftest import ACT_ROOT
from .drafts import drafts  # noqa: F401 (a fixture)
from .harness import instance_rows, run_tests
from .scoring import write_score

MANIFEST = json.loads((ACT_ROOT / "manifest.json").read_text())
CASES = {c["id"]: c for c in MANIFEST["cases"] if c["tt_test"] == "5.B"}

ALL = {"J1": {"choice": "all_descriptive"}}


def _not(*n: int) -> dict:
    return {"J1": {"choice": "some_not_descriptive", "elements": list(n)}}


ANSWERS = {
    "9b967559": _not(1),  # "Menu"
    "1e520607": _not(1),
    "fa5104f9": _not(1),
    "3ee841b7": _not(1),  # "Info:" on a date field
    "64994609": _not(1, 2, 3, 4),  # Name/Street twice, headings off screen
    "2f1d9641": _not(1),  # the field's only visible cue is "Go"
}


@pytest.mark.parametrize("case_id", sorted(CASES))
async def test_act_case(case_id, settings, act_server, drafts):  # noqa: F811
    case = CASES[case_id]
    got = await run_tests(
        settings,
        f"{act_server}/{case['path']}",
        ["5.B"],
        {"5.B": ANSWERS.get(case_id, ALL)},
    )
    f = got["5.B"]
    write_score(case_id, f.outcome.value, f.rows)
    assert f.outcome.value == case["expected"], (f.rows, f.summary)
    if case["expected"] == "FAIL":
        assert "M2" in instance_rows(f)


def test_an_option_in_a_set_does_not_take_the_legend_as_its_label():
    """5.B 1.1.0 (5.A's rule): the legend is the option's group, never its
    label. Built evidence: no ACT or Baseline 5.B case has a radio set."""
    from tobi508.checks.t5b import items_of
    from tobi508.labels import Comp, LabelsPass

    legend = {"text": "How should we contact you?", "shown": True, "group": True}

    def radio(n, own):
        shown = [legend] + (
            [{"text": own, "shown": True, "group": False}] if own else []
        )
        return Comp(
            n=n,
            css=f"#c{n}",
            type="radio",
            option=True,
            set_size=2,
            group="f:radio:contact",
            group_labels=[legend["text"]],
            label_shown=shown,
            nearby=[legend["text"], *([own] if own else [])],
            nearby_own=[own] if own else [],
        )

    items, _, no_label = items_of(
        LabelsPass(components=[radio(1, "Email"), radio(2, "")])
    )
    assert [(i.label, i.group) for i in items] == [("Email", legend["text"])]
    assert legend["text"] not in items[0].near
    assert no_label == 1  # the blank option: no label of its own (5.A M2o)


def test_an_incomplete_label_pass_is_never_dna():
    """5.B 1.1.0: when pass L stopped early, unread fields may have labels to
    judge, so no item is NEEDS REVIEW, not DNA (A2)."""
    from tobi508.checks.t5b import State5B, evaluate
    from tobi508.labels import Comp, LabelsPass

    field = Comp(n=1, css="#f", type="text")
    full = evaluate(State5B(lp=LabelsPass(components=[field])), [])
    assert (full.outcome.value, full.rows[0]) == ("DNA", "A2")
    lp = LabelsPass(
        components=[field], incomplete=["2 fields inside frames were not checked."]
    )
    cut = evaluate(State5B(lp=lp), [])
    assert cut.outcome.value == "NEEDS_REVIEW"


async def test_header_menu_buttons_are_not_a_form(settings, server, drafts):  # noqa: F811
    """Post-round 1 fixes 10 and 14 (Abby, 2026-11-04): a site header's menu
    buttons ("Explore") beside a search box whose only text is its
    placeholder neither label the box (5.A M3, mechanical) nor make a form
    for 5.B, which has no visible label to judge (DNA, A2)."""
    got = await run_tests(
        settings,
        f"{server.base}/5a/f18-header-menu-beside-search.html",
        ["5.A", "5.B"],
        {},
    )
    assert (got["5.A"].outcome.value, instance_rows(got["5.A"])) == ("FAIL", ["M3"])
    assert (got["5.B"].outcome.value, got["5.B"].rows[0]) == ("DNA", "A2")


def test_only_buttons_that_act_on_a_form_are_judged():
    """5.B 1.2.0: menu buttons, and buttons in a group with no labelled
    field, are not judged; a form's own submit button is."""
    from tobi508.checks.t5b import items_of
    from tobi508.labels import Comp, LabelsPass

    shown = [{"text": "Email", "shown": True, "group": False}]
    comps = [
        Comp(n=1, css="#m", button=True, own_text="Explore", menu=True),
        Comp(n=2, css="#n", button=True, own_text="Newsroom"),
        Comp(n=3, css="#e", type="email", form="form", label_shown=shown),
        Comp(n=4, css="#s", button=True, own_text="Subscribe", form="form"),
        Comp(n=5, css="#x", button=True, own_text="Open menu", form="form", menu=True),
    ]
    items, forms, _ = items_of(LabelsPass(components=comps))
    assert [i.label for i in items] == ["Email", "Subscribe"]
    assert forms == ["form"]


@pytest.mark.parametrize(
    "page,answer,outcome",
    [
        ("f27-icon-buttons-in-search-group", ALL, "PASS"),  # a magnifier
        ("f37-arrow-icon-in-search-group", _not(1), "FAIL"),
        ("f39-envelope-icon-on-search-box", _not(1), "FAIL"),
    ],
)
async def test_a_field_labelled_only_by_an_icon_is_judged(
    page,
    answer,
    outcome,
    settings,
    server,
    drafts,  # noqa: F811
):
    """5.B 1.5.0 (Abby, 2026-11-13; TT p. 26 Note 2, a label "can be
    graphical"): the icon button that labels the box (5.A M2i) is judged by
    looking, with the picture; an arrow or an envelope on a search
    box does not say what to enter. Before, the box was not an item (DNA)."""
    got = await run_tests(
        settings, f"{server.base}/5a/{page}.html", ["5.A", "5.B"], {"5.B": answer}
    )
    assert (got["5.A"].outcome.value, instance_rows(got["5.A"])) == ("PASS", ["M2i"])
    f = got["5.B"]
    assert f.outcome.value == outcome, (f.rows, f.summary)


async def test_a_logo_near_the_box_is_not_its_label(settings, server, drafts):  # noqa: F811
    """The nearest case: a logo beside the box, not part of it, gives 5.B
    nothing to judge (DNA); 5.A fails it (M3: a picture outside the box's
    form is not counted)."""
    got = await run_tests(
        settings,
        f"{server.base}/5a/f38-logo-beside-search-box.html",
        ["5.A", "5.B"],
        {},
    )
    assert (got["5.A"].outcome.value, instance_rows(got["5.A"])) == ("FAIL", ["M3"])
    assert (got["5.B"].outcome.value, got["5.B"].rows[0]) == ("DNA", "A2")


async def test_a_field_labelled_only_by_its_button_is_judged(settings, server, drafts):  # noqa: F811
    """5.B 1.6.0 (Abby, 2026-11-13): in a form of one field, the button
    beside it labels it (5.A 1.8.0); "Subscribe" says what the button does,
    not what to enter (as ACT cc0f0a's "Go"). Before, the field was not an
    item and only the button was judged."""
    got = await run_tests(
        settings,
        f"{server.base}/5a/f40-subscribe-button-only-cue.html",
        ["5.A", "5.B"],
        {"5.A": {"J1": {"choice": "labeled", "quote": "Subscribe"}}, "5.B": _not(1)},
    )
    assert got["5.A"].outcome.value == "PASS"
    f = got["5.B"]
    assert (f.outcome.value, instance_rows(f)) == ("FAIL", ["M2", "M3"]), f.rows


async def test_a_forms_button_below_several_fields_labels_none(
    settings,
    server,
    drafts,  # noqa: F811
):
    """The nearest case: the third field of three, with only the form's
    Continue button below it, has no label to judge (it is not an item)."""
    got = await run_tests(
        settings,
        f"{server.base}/5a/f41-continue-below-several-fields.html",
        ["5.A", "5.B"],
        {"5.A": {"J1": {"choice": "not_labeled"}}, "5.B": ALL},
    )
    assert got["5.A"].outcome.value == "FAIL"
    f = got["5.B"]
    # First name, Last name and the Continue button; not the third field.
    assert (f.outcome.value, instance_rows(f)) == ("PASS", ["M1", "M1", "M1"]), f.rows


# Step 29's small part (5.B 1.10.0; plan cause 6). Round 3's Drupal pages:
# the search box sits in a panel the magnifier opens, 5.A's J1 was unsure
# and 5.B still said no field has a visible label (A2, DOES NOT APPLY; the
# key passes, counting the magnifier). f54 stands in: a box with a picture
# beside it, outside any form, and no words.
async def test_a_box_5a_is_unsure_about_is_a_review_not_dna(settings, server, drafts):  # noqa: F811
    got = await run_tests(
        settings,
        f"{server.base}/5a/f54-picture-beside-unlabelled-box.html",
        ["5.A", "5.B"],
        {"5.A": {"J1": {"choice": "unsure"}}},
    )
    assert (got["5.A"].outcome.value, instance_rows(got["5.A"])) == (
        "NEEDS_REVIEW",
        ["M6"],
    )
    f = got["5.B"]
    assert (f.outcome.value, f.rows) == ("NEEDS_REVIEW", ["A2u", "G1"]), f.summary
    assert f.note == "This test could not be performed"
    assert "label test could not tell" in f.summary


async def test_a_box_5a_has_not_asked_about_is_a_review_not_dna(
    settings,
    server,
    drafts,  # noqa: F811
):  # noqa: F811
    """5.A is not part of the run: nothing says the box has no label."""
    got = await run_tests(
        settings,
        f"{server.base}/5a/f54-picture-beside-unlabelled-box.html",
        ["5.B"],
        {},
    )
    assert (got["5.B"].outcome.value, got["5.B"].rows) == (
        "NEEDS_REVIEW",
        ["A2u", "G1"],
    )


async def test_a_box_5a_finds_unlabelled_stays_dna(settings, server, drafts):  # noqa: F811
    """5.A's J1 = not_labeled is a finding (M5, FAIL): nothing for 5.B to judge."""
    got = await run_tests(
        settings,
        f"{server.base}/5a/f54-picture-beside-unlabelled-box.html",
        ["5.A", "5.B"],
        {"5.A": {"J1": {"choice": "not_labeled"}}},
    )
    assert (got["5.A"].outcome.value, instance_rows(got["5.A"])) == ("FAIL", ["M5"])
    assert (got["5.B"].outcome.value, got["5.B"].rows) == ("DNA", ["A2", "G1"])


@pytest.mark.parametrize(
    ("answer", "outcome", "row"),
    [
        (ALL, "PASS", "M1"),
        (_not(1), "FAIL", "M2"),
        ({"J1": {"choice": "unsure"}}, "NEEDS_REVIEW", "M4"),
    ],
)
async def test_a_box_5a_calls_graphic_is_an_item(
    answer,
    outcome,
    row,
    settings,
    server,
    drafts,  # noqa: F811
):
    """5.A's J1 = graphic (a graphic label, TT p. 26 Note 2): 5.B judges the
    field by its picture, in a form of its own."""
    got = await run_tests(
        settings,
        f"{server.base}/5a/f54-picture-beside-unlabelled-box.html",
        ["5.A", "5.B"],
        {
            "5.A": {"J1": {"choice": "graphic", "reasons": "a magnifier beside it"}},
            "5.B": answer,
        },
    )
    assert (got["5.A"].outcome.value, instance_rows(got["5.A"])) == ("PASS", ["M4"])
    f = got["5.B"]
    assert (f.outcome.value, instance_rows(f)) == (outcome, [row]), (f.rows, f.summary)
    if outcome == "FAIL":
        assert "labelled only by a picture" in f.summary


async def test_a_placeholder_only_search_box_with_no_icon_is_still_dna(
    settings,
    server,
    drafts,  # noqa: F811
):
    """Round 1's nasa.gov: 5.A FAILs it by rule (M3), so 5.B has nothing to
    judge. The nearest case that must keep its outcome."""
    got = await run_tests(
        settings,
        f"{server.base}/5a/f55-placeholder-only-search-no-icon.html",
        ["5.A", "5.B"],
        {},
    )
    assert (got["5.A"].outcome.value, instance_rows(got["5.A"])) == ("FAIL", ["M3"])
    assert (got["5.B"].outcome.value, got["5.B"].rows) == ("DNA", ["A2", "G1"])


# Step 35a (5.B 1.14.0, #134): with no <form> element every control was in
# one group, so the header's product switcher ("SDE", round 3's SDE home)
# joined the search box in the page, and J1 was unsure what "SDE" means. A
# button in the page's header, a navigation region or the page's footer now
# counts with a field only in that same one; a search box in the header keeps
# its own button (round 3's community pages).
@pytest.mark.parametrize(
    ("page", "judged", "left_out"),
    [
        ("f56-no-form-header-switcher", ["Search the data", "SEARCH"], "SDE"),
        ("f57-no-form-header-search", ["Search the hub", "Find posts"], "Like"),
    ],
)
async def test_a_page_with_no_form_groups_by_header_and_navigation(
    page, judged, left_out, settings, server
):
    from tobi508.models import TestId

    from .harness import run_check

    got = await run_check(
        settings, f"{server.base}/5a/{page}.html", TestId.T5B, "all_descriptive"
    )
    [q] = [q for q in got["asked"] if q.test_id is TestId.T5B]
    labels = [i["label"] or (i.get("near") or [""])[0] for i in q.input["items"]]
    assert labels == judged, labels
    assert left_out not in labels
    assert got["finding"].outcome.value == "PASS", got["finding"].rows


async def test_a_checkbox_the_style_hides_is_read_from_its_label(
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 step 35d (5.A 1.18.0, 5.B 1.16.0): a checkbox the page's style
    hides and draws itself is seen as its label[for], so 5.B judges the
    label people see (round 3's FITS verifier: label read as empty, and the
    picture showed the file button, not the checkbox)."""
    asked: list = []
    got = await run_tests(
        settings,
        f"{server.base}/5a/f59-styled-checkbox-label.html",
        ["5.A", "5.B"],
        {"5.A": {"J1": {"choice": "labeled"}}, "5.B": ALL},
        asked=asked,
    )
    [q] = [q for q in asked if q.question_id == "5.B-f1-J1"]
    labels = [i["label"] for i in q.input["items"]]
    assert labels == ["Choose a data file", "Show the file's header lines"], labels
    assert got["5.B"].outcome.value == "PASS", got["5.B"].rows


async def test_an_answer_that_did_not_see_an_item_is_unsure(
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 step 35d (5.B 1.16.0, row M5): J1 answered some_not_descriptive
    while its `seen` says the checkbox is not in the picture: the answer
    cannot rest on looking, NEEDS REVIEW. The same holds for all_descriptive."""
    for choice in (_not(2), ALL):
        j1 = {**choice["J1"], "seen": "A file button and its text; no checkbox visible"}
        got = await run_tests(
            settings,
            f"{server.base}/5a/f59-styled-checkbox-label.html",
            ["5.A", "5.B"],
            {"5.A": {"J1": {"choice": "labeled"}}, "5.B": {"J1": j1}},
        )
        f = got["5.B"]
        assert (f.outcome.value, instance_rows(f)) == ("NEEDS_REVIEW", ["M5", "M5"]), (
            choice,
            f.rows,
        )


async def test_a_button_checkbox_is_not_labelled_by_its_value(
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 (5.A 1.18.0): a <button role="checkbox" value="on"> with no text
    (a Radix checkbox) shows no words; its value is never shown, so "on" is
    not its label (round 2's 5340: five items read 'The button labelled
    "on"', 5.B FAIL against a Pass key)."""
    asked: list = []
    await run_tests(
        settings,
        f"{server.base}/5a/f67-button-checkbox-value-on.html",
        ["5.A", "5.B"],
        {"5.A": {"J1": {"choice": "labeled", "quote": "Your name"}}, "5.B": ALL},
        asked=asked,
    )
    shown = json.dumps([q.input for q in asked if q.question_id.startswith("5.B")])
    assert '"on"' not in shown, shown


@pytest.mark.parametrize(
    ("name", "judged"),
    [
        # A press hides the panel and a second shows it again: a disclosure,
        # not judged (round 2's 5144, "Click to Select").
        (
            "f70-button-shows-and-hides-panel",
            ["Constellations", "Radio quiet", "Radio loud"],
        ),
        # f70 in a frame from another site, pressed on the frame's own page.
        (
            "f72-frame-button-shows-and-hides-panel",
            ["Constellations", "Radio quiet", "Radio loud"],
        ),
        # A press adds a field and a second adds another: it acts on the form,
        # so it is judged.
        (
            "f71-button-adds-a-field",
            ["Email address", "Add another email address", "Save"],
        ),
    ],
)
async def test_a_button_that_only_shows_and_hides_is_not_judged(
    name,
    judged,
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 (5.B 1.17.0; Abby, 2026-11-29): a button with no show/hide
    marker that a press shows to only show and hide content is not one of
    the form's buttons."""
    asked: list = []
    got = await run_tests(
        settings,
        f"{server.base}/5a/{name}.html",
        ["5.A", "5.B"],
        {"5.A": {"J1": {"choice": "labeled"}}, "5.B": ALL},
        asked=asked,
    )
    [q] = [q for q in asked if q.question_id == "5.B-f1-J1"]
    labels = [i["label"] for i in q.input["items"]]
    assert labels == judged, labels
    assert got["5.B"].outcome.value == "PASS", got["5.B"].rows
