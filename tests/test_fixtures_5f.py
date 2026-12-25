"""5.F (3.3.1) and 5.G (3.3.3) on custom fixtures (the Baseline Alignment
TC10.D cases are in test_baseline_cases.py). Expected outcomes and scripted
answers (what a correct agent would say) live here, never in a page."""

from __future__ import annotations

import re

import pytest

from tobi508.models import Answer, ChoiceAnswer, TestId
from tobi508.pipeline import answer_questions, run_tt_tests

from .conftest import FIXTURES
from .drafts import drafts  # noqa: F401 (a fixture)
from .harness import instance_rows, pick_quote, run_check
from .harness_4c import assert_plain

PICK_SEND = {"J0": {"choice": "element", "element": 2}}

# name -> test -> expected outcome, instance rows, scripted answers
EXPECTED: dict[str, dict[str, dict]] = {
    # #137 (5.F 1.18.0, 5.G 1.13.0; Abby, 2026-11-29): the browser's own
    # message is read on every run, in the browser the test ran in, and J1
    # judges its words like a page's message (step 21 had left it for a
    # person). Chrome's "Please fill out this field." names no field on this
    # two-field form: FAIL; on a one-field form "this field" is enough
    # (f13, f16, f25), as for a page's message. Chrome's words say how to
    # fix the value: 5.G PASS.
    # f15 (the page cancels the message) keeps its FAIL.
    "f01-native-validation": {
        "5.F": {
            "outcome": "FAIL",
            "rows": ["M8", "M8", "M8"],
            "answers": {"J1": {"choice": "not_identified"}},
            "says": "browser's own message",
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "Please"}},
        },
    },
    # M-06 (part D, 5.F 1.9.0): an error shown inside a web component is new
    # text like any other (it was DOES NOT APPLY, "the page did not check").
    # "Error." names no field: FAIL (M8, as TC10.D-2-fail-3); its twin
    # names the field and the problem in an alert region the web component
    # holds from the start (a notice): PASS.
    "f28-error-in-web-component-vague": {
        "5.F": {
            "outcome": "FAIL",
            "rows": ["M8", "M8", "M8", "M8"],
            "answers": {"J1": {"choice": "not_identified"}},
        },
        "5.G": {
            "outcome": "FAIL",
            "rows": ["N5", "N5", "N5", "N5"],
            "answers": {"J1": {"choice": "no_guidance"}},
        },
    },
    "f29-error-in-web-component-described": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6", "M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "Email: enter"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4", "N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "like name@example.com"}},
        },
    },
    # Part D, 8b (5.F 1.10.0): a form in a frame from another site is read in
    # its frame; its error there is new text. The same pair as f28 and f29.
    "f30-error-in-frame-vague": {
        "5.F": {
            "outcome": "FAIL",
            "rows": ["M8", "M8", "M8", "M8"],
            "answers": {"J1": {"choice": "not_identified"}},
        },
        "5.G": {
            "outcome": "FAIL",
            "rows": ["N5", "N5", "N5", "N5"],
            "answers": {"J1": {"choice": "no_guidance"}},
        },
    },
    "f31-error-in-frame-described": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6", "M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "Email: enter"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4", "N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "like name@example.com"}},
        },
    },
    # M-06 (5.F 1.11.0, 5.G 1.9.0, row A3c): the page changed when the form
    # was sent, but no read took it as an error: a red box around the fields
    # (f32), "Error." gone after 60 ms (f33). Was DOES NOT APPLY ("the page
    # did not check"); now a person looks.
    "f32-error-only-a-red-box": {
        "5.F": {"outcome": "NEEDS_REVIEW", "rows": []},
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": []},
    },
    "f33-error-gone-at-once": {
        "5.F": {"outcome": "NEEDS_REVIEW", "rows": []},
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": []},
    },
    # Step 36 (5.F 1.14.0, 5.G 1.12.0; round 2's 5340): pressing the button
    # only changes a number on the page ("3" to "4"). Text with no word is
    # not a candidate message, so each field is left for a person (M10, N9),
    # never a J1 question (the judge had failed 25 fields on "4"). Its twin
    # f35 shows a real one-word message, "Invalid", for two fields: still a
    # J1 question, and still FAIL (it names no field and no fix).
    "f34-button-changes-a-number": {
        "5.F": {
            "outcome": "NEEDS_REVIEW",
            "rows": ["M10", "M10", "M10", "M10"],
            "says": "with no words in it",
        },
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": ["N9", "N9", "N9", "N9"]},
    },
    "f35-one-word-error": {
        "5.F": {
            "outcome": "FAIL",
            "rows": ["M8", "M8", "M8", "M8"],
            "answers": {"J1": {"choice": "not_identified"}},
        },
        "5.G": {
            "outcome": "FAIL",
            "rows": ["N5", "N5", "N5", "N5"],
            "answers": {"J1": {"choice": "no_guidance"}},
        },
    },
    "f02-server-side-form": {
        "5.F": {"outcome": "NEEDS_REVIEW", "rows": []},
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": []},
    },
    "f03-error-summary-focused": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6", "M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "Enter"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4", "N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "Enter"}},
        },
    },
    "f04-inline-errors-live-region": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6", "M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": ": enter"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4", "N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "like"}},
        },
    },
    "f05-aria-invalid-only": {
        "5.F": {"outcome": "FAIL", "rows": ["M3"]},
        "5.G": {"outcome": "FAIL", "rows": ["N3"]},
    },
    # 1.5.0 (fix 3): a realistic wrong value for the field's kind. "abc" is a
    # valid name and types nothing into a number field, so these two pages'
    # silent refusals (a red border, no text) were never reached.
    "f22-name-refuses-symbols": {
        "5.F": {
            "outcome": "FAIL",
            "rows": ["M3", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "required"}},
        },
        "5.G": {
            "outcome": "FAIL",
            "rows": ["N3", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "required"}},
        },
    },
    "f23-year-out-of-range": {
        "5.F": {
            "outcome": "FAIL",
            "rows": ["M3", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "required"}},
        },
        "5.G": {
            "outcome": "FAIL",
            "rows": ["N3", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "required"}},
        },
    },
    "f06-password-only": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6"],
            "answers": {
                "J1": {
                    "choice": "described",
                    "quote": "password you entered is incorrect",
                }
            },
        },
        "5.G": {"outcome": "DNA", "rows": ["N2", "N2"]},
    },
    "f07-save-draft-and-continue": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6"],
            "answers": {"J1": {"choice": "described", "quote": "City: enter"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4"],
            "answers": {"J1": {"choice": "guides", "quote": "enter the city"}},
        },
    },
    "f08-errors-on-leaving-only": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6"],
            "answers": {"J1": {"choice": "described", "quote": "must be a number"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4"],
            "answers": {"J1": {"choice": "guides", "quote": "like 1250"}},
        },
    },
    "f09-valid-look-only": {
        "5.F": {
            "outcome": "DNA",
            "rows": [],
            "answers": {"J2": {"choice": "not_error"}},
        },
        "5.G": {
            "outcome": "DNA",
            "rows": [],
            "answers": {"J2": {"choice": "not_error"}},
        },
    },
    "f10-no-format-given": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6"],
            "answers": {
                "J1": {"choice": "described", "quote": "Date of birth: invalid entry."}
            },
        },
        "5.G": {
            "outcome": "FAIL",
            "rows": ["N5", "N5"],
            "answers": {"J1": {"choice": "no_guidance"}},
        },
    },
    "f11-agent-picks-send": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6"],
            "answers": {
                **PICK_SEND,
                "J1": {"choice": "described", "quote": "Your email address: enter"},
            },
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4"],
            "answers": {
                **PICK_SEND,
                "J1": {"choice": "guides", "quote": "like name@example.com"},
            },
        },
    },
    "f12-save-sends": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "Phone number: enter"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "enter 10 digits"}},
        },
    },
    # Native date fields get a date outside their range (spec 0.6.0). Both
    # errors are the browser's own messages, judged by their words (#137).
    "f13-date-after-max": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6"],
            "answers": {
                "J1": {
                    "choice": "described",
                    "quotes": ["Please fill out this field.", "or earlier"],
                }
            },
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4"],
            "answers": {
                "J1": {
                    "choice": "guides",
                    "quotes": ["Please fill out this field.", "or earlier"],
                }
            },
        },
    },
    "f14-birth-date-in-future": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "Date of birth:"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "Date of birth:"}},
        },
    },
    # The page cancels the invalid event (no browser message) and only sets
    # aria-invalid: not M2, the field is marked with no text.
    "f15-cancelled-browser-message": {
        "5.F": {"outcome": "FAIL", "rows": ["M3", "M3"]},
        "5.G": {"outcome": "FAIL", "rows": ["N3", "N3"]},
    },
    # 1,200 paragraphs before a footer form: only text new after the press
    # is read, so its error is found however long the page is.
    "f17-long-page-footer-form": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": ": enter"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "like"}},
        },
    },
    # No button: both attempts press Enter in the field (empty, then "abc");
    # the browser's own messages show both ran, judged by their words (#137).
    "f16-no-button": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "Please"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "Please"}},
        },
    },
    # Post-round 1 fix 17 (Abby, 2026-11-05): a site search accepts any
    # input, so both are Does Not Apply (A3s), though it was sent.
    # The page checks for 3 s with no text, past the settle window, then
    # shows its error: the read came too soon (M1), never DNA.
    "f20-slow-check": {
        "5.F": {"outcome": "NEEDS_REVIEW", "rows": []},
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": []},
    },
    # The field is marked at once and its text comes after the settle
    # window: no FAIL for a mark with no text, since the text was not read.
    "f21-marked-then-slow-text": {
        "5.F": {"outcome": "NEEDS_REVIEW", "rows": ["M1", "M1"]},
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": ["N1", "N1"]},
    },
    # #137 step 30 (5.F 1.18.0, 5.G 1.13.0): a site search with filters
    # beside its box (checkboxes, a select), nothing required or limited,
    # is A3s; marked required, it is not (f37); a page with a site search
    # and a contact form is decided by the contact form (f38). Round 3's
    # search results page.
    "f36-search-with-filters": {
        "5.F": {"outcome": "DNA", "rows": []},
        "5.G": {"outcome": "DNA", "rows": []},
    },
    "f37-search-with-filters-marked-required": {
        "5.F": {"outcome": "NEEDS_REVIEW", "rows": []},
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": []},
    },
    # "search" inside "research" does not mark a form as a site search: this
    # form was sent, so a server may check it (A4). It was DOES NOT APPLY.
    "f39-research-form-is-not-a-search": {
        "5.F": {"outcome": "NEEDS_REVIEW", "rows": []},
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": []},
    },
    "f38-site-search-and-contact-form": {
        "5.F": {
            "outcome": "FAIL",
            "rows": ["M7"],
            "answers": {
                "J1": {
                    "choice": "described",
                    "quote": "Error: Email address is required.",
                }
            },
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4"],
            "answers": {
                "J1": {"choice": "guides", "quote": "Email address is required"}
            },
        },
    },
    "f18-site-search": {
        "5.F": {"outcome": "DNA", "rows": []},
        "5.G": {"outcome": "DNA", "rows": []},
    },
    # A required search box is not free input: empty, the browser's message
    # is judged; with "abc" it is sent, and the server's reply cannot be seen
    # (A4), so the page stays NEEDS REVIEW.
    "f19-site-search-required": {
        "5.F": {
            "outcome": "NEEDS_REVIEW",
            "rows": [],
            "answers": {"J1": {"choice": "not_identified"}},
        },
        "5.G": {
            "outcome": "NEEDS_REVIEW",
            "rows": [],
            "answers": {"J1": {"choice": "guides", "quote": "Please"}},
        },
    },
    # M-05: a walk that ends in a trap is complete only when it reached
    # every field. The first page has two fields past the trap and a broken
    # error message there (FAIL when nothing stops the walk); the second has
    # the trap after the last field, so its outcome is unchanged.
    "f24-trap-before-second-form": {
        "5.F": {
            "outcome": "NEEDS_REVIEW",
            "rows": ["M6"],
            "page_rows": ["WK"],
            "answers": {
                "J1": {"choice": "described", "quote": "Please fill out this field."}
            },
        },
        "5.G": {
            "outcome": "NEEDS_REVIEW",
            "rows": ["N4"],
            "answers": {
                "J1": {"choice": "guides", "quote": "Please fill out this field."}
            },
        },
    },
    # M-01 (5.F 1.7.0, 5.G 1.5.0): a form checked by a type=button control.
    # f26 shows a described error when it is pressed (PASS: DOES NOT APPLY
    # before). f27 is the nearest case that must not become a PASS or a DNA:
    # the only button adds a row and shows nothing, so the press proves
    # nothing about whether the page checks for errors (NEEDS REVIEW).
    "f26-type-button-checks-the-form": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6", "M6", "M6", "M6"],
            "answers": {"J1": {"choice": "described", "quote": "valid email"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4", "N4", "N4", "N4"],
            "answers": {"J1": {"choice": "guides", "quote": "valid email"}},
        },
    },
    "f27-type-button-only-adds-a-row": {
        "5.F": {"outcome": "NEEDS_REVIEW", "rows": []},
        "5.G": {"outcome": "NEEDS_REVIEW", "rows": []},
    },
    # Row WK (5.F 1.8.0, 5.G 1.6.0, 5.H 1.6.0; step 6d): a script skips the
    # second field in both directions, so the walk wraps having reached 1 of
    # the page's 2 fields, and the second is never tested. f25 below is the
    # nearest page with no row WK: a trap, but every field reached (it was a
    # PASS until step 21; its message is judged by its words since #137).
    "f28-field-skipped-by-script": {
        "5.F": {
            "outcome": "NEEDS_REVIEW",
            "rows": ["M6"],
            "page_rows": ["WK"],
            "walk": (1, 2),
            "answers": {
                "J1": {"choice": "described", "quote": "Please fill out this field."}
            },
        },
        "5.G": {
            "outcome": "NEEDS_REVIEW",
            "rows": ["N4"],
            "answers": {
                "J1": {"choice": "guides", "quote": "Please fill out this field."}
            },
        },
    },
    # Its only error is the browser's own message, judged by its words
    # (#137): the walk is complete (no row WK).
    "f25-trap-after-last-field": {
        "5.F": {
            "outcome": "PASS",
            "rows": ["M6"],
            "no_page_rows": ["WK"],
            "answers": {"J1": {"choice": "described", "quote": "Please"}},
        },
        "5.G": {
            "outcome": "PASS",
            "rows": ["N4"],
            "no_page_rows": ["WK"],
            "answers": {"J1": {"choice": "guides", "quote": "Please"}},
        },
    },
}


def test_every_fixture_is_listed():
    names = {p.stem for p in (FIXTURES / "5f").glob("*.html")}
    assert names == set(EXPECTED)
    for n in names:
        assert re.fullmatch(r"f\d{2}-[a-z0-9-]+", n), n


async def run_both(settings, url: str, answers: dict[str, dict]) -> dict:
    """5.F and 5.G in one call, as a client runs them: 5.G reads the error
    pass 5.F collected (one pass per call). Each test's scripted answers
    are keyed by the question ID's last part (J0, J1, J2)."""
    out = await run_tt_tests(settings, url, [TestId.T5F, TestId.T5G])
    assert out.errors == [], out.errors
    report = out.report
    for _ in range(3):
        if not report.open_questions:
            break
        sent = []
        for q in report.open_questions:
            f = (answers.get(q.test_id.value) or {}).get(
                q.question_id.rsplit("-", 1)[-1]
            )
            assert f is not None, f"{url}: no scripted answer for {q.question_id}"
            sent.append(
                Answer(
                    question_id=q.question_id,
                    choice=ChoiceAnswer(
                        **{"reasons": "scripted test answer", **pick_quote(q, f)}
                    ),
                    rationale="scripted test answer",
                    seen="scripted: the picture was not opened",
                )
            )
        res = await answer_questions(settings, out.run_id, sent)
        assert res.errors == [] and res.rejected == [], (res.errors, res.rejected)
        report = res.report
    got = {f.test_id.value: f for f in report.findings}
    for f in got.values():
        assert_plain(f.summary)
    return got


@pytest.mark.parametrize("name", sorted(EXPECTED))
async def test_outcome(name, settings, server, drafts):  # noqa: F811
    e = EXPECTED[name]
    got = await run_both(
        settings,
        f"{server.base}/5f/{name}.html",
        {tt: x.get("answers") or {} for tt, x in e.items()},
    )
    for tt, x in e.items():
        f = got[tt]
        assert (f.outcome.value, instance_rows(f)) == (x["outcome"], x["rows"]), (
            tt,
            f.rationale,
            f.summary,
        )
        if "page_rows" in x:
            assert set(x["page_rows"]) <= set(f.rows), (tt, f.rows)
        if "no_page_rows" in x:
            assert not set(x["no_page_rows"]) & set(f.rows), (tt, f.rows)
        if "says" in x:
            assert x["says"] in f.summary, (tt, f.summary)
        if "walk" in x:  # row WK's evidence: fields reached of fields counted
            r, c = x["walk"]
            assert f"Walk: reached {r} of {c} fields" in f.rationale, f.rationale


@pytest.mark.parametrize(
    "test,row",
    [
        ("5.F", "M1"),
        ("5.F", "M5"),
        ("5.F", "M9"),
        ("5.G", "N1"),
        ("5.G", "N6"),
        ("5.G", "N7"),
        ("5.F", "M10"),
        ("5.G", "N9"),
    ],
)
def test_please_look_sentences_end_with_the_keys(test, row):
    """'Please look: load the page and <keys>' once cut the wrong part of
    'To see it, load the page and ...' and read '... and e page and tab'."""
    from tobi508.checks import t5f, t5g

    ps = t5f.PassE.model_construct(
        attempts=[t5f.AttemptE(form="form1", kind=1, keys="Tab 2 times, press Enter")]
    )
    i = t5f.Inst5F(id="a1-f1", attempt=0, field=1, label="Name", kind="text")
    i.native = "Please fill out this field."
    if test == "5.F":
        text = t5f._sentence(t5f.State5F.model_construct(ps=ps, j={}), i, row)
    else:
        text = t5g._sentence(t5g.State5G.model_construct(ps=ps, j={}), i, row)
    assert text.endswith("load the page and tab 2 times, press Enter."), text


# ── 1.5.0: the wrong value, by the field's kind ──────────────────────────────


@pytest.mark.parametrize(
    ("info", "value"),
    [
        ({"type": "email"}, "test@"),
        ({"type": "text", "autocomplete": "email"}, "test@"),
        ({"type": "text", "label": "Your e-mail address"}, "test@"),
        ({"type": "tel"}, "123"),
        ({"type": "text", "name": "mobile"}, "123"),
        # a year: past the range, else before it, else far away
        (
            {"type": "number", "label": "Birth year", "min": "1900", "max": "2100"},
            "2101",
        ),
        ({"type": "text", "label": "Year of birth", "min": "1900"}, "1899"),
        ({"type": "text", "id": "byear"}, "abc"),  # "byear" is not the word year
        ({"type": "text", "label": "Year"}, "3000"),
        ({"type": "number", "max": "10"}, "11"),
        ({"type": "number", "min": "1"}, "0"),
        ({"type": "number"}, "abc"),
        ({"inputmode": "numeric", "label": "Quantity", "max": "5"}, "6"),
        # a person's name; a user name or a file name is not one
        ({"type": "text", "autocomplete": "name"}, "J@n3#"),
        ({"type": "text", "label": "First name"}, "J@n3#"),
        ({"type": "text", "name": "family_name"}, "J@n3#"),
        ({"type": "text", "label": "Full name"}, "J@n3#"),
        ({"type": "text", "label": "User name"}, "abc"),
        ({"type": "text", "label": "File name"}, "abc"),
        ({"type": "text", "label": "ZIP code"}, "abc"),
        ({}, "abc"),
        # cut to maxlength
        ({"type": "email", "maxlength": 3}, "tes"),
        ({"type": "text", "label": "Last name", "maxlength": 2}, "J@"),
    ],
)
def test_the_wrong_value_by_the_fields_kind(info, value):
    from tobi508.checks.t5f import wrong_value

    assert wrong_value(info) == value


async def test_a_site_search_with_filters_does_not_apply_to_5h(
    settings,
    server,
    drafts,  # noqa: F811
):
    """#137 step 30 (5.H 1.11.0): a site search with filters sets up no
    obligation and changes no stored data, whichever control sends it
    (round 3's search results page, NEEDS REVIEW before: the pressed control
    may not have sent it)."""
    got = await run_check(
        settings,
        f"{server.base}/5f/f36-search-with-filters.html",
        TestId.T5H,
        {"J1": {"choice": "not_consequential", "element": 1}},
    )
    assert got["finding"].outcome.value == "DNA", got["finding"].rows
