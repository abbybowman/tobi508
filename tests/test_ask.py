"""Open questions in words for a person (ask.py, #184)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tobi508 import ask, checks
from tobi508.models import OpenQuestion, TestId
from tobi508.person import for_person

# Question ids as the checks write them: f"4.D-{inst.id}-J1", "5.H-J1".
_IDS = re.compile(r'question_id=f?"(\d+\.[A-H])-(?:[^"]*-)?(J\d)"')


def _question(key: str, **kw) -> OpenQuestion:
    test, j = key.split("-")[:2]
    kw = {"instance": "c1", "question": "For a model", "rubric": "R", "input": {}} | kw
    return OpenQuestion(
        question_id=f"{test}-c1-{j}", test_id=TestId(test), kind="choice", **kw
    )


def test_every_question_a_check_asks_has_words_for_a_person():
    source = "".join(
        p.read_text("utf-8") for p in Path(checks.__file__).parent.glob("t*.py")
    )
    asked = {"-".join(m) for m in _IDS.findall(source)}
    asked |= {"5.F-J0", "5.G-J0"}  # 5.F writes both, as f"{t}-…-J0"
    asked |= {"9.C-J1", "9.C-J2"}  # 9.C writes both, as f"9.C-…-{tag}"
    assert len(asked) > 25
    assert asked == {re.sub("-(buttons|after)$", "", k) for k in ask.ASKS}


@pytest.mark.parametrize("key", ask.ASKS)
def test_the_words_are_for_a_person(key):
    a = ask.ASKS[key]
    words = " ".join([a.question, *(x for pair in a.decide for x in pair)])
    assert a.question.endswith("?") and all(x.endswith(".") for _, x in a.decide)
    assert not re.search(r"input\.|shared_inputs|unsure|_|\bimage [A-D]\b", words)
    assert len(words) < 620, "too long to read at a glance"


def test_a_question_with_no_entry_keeps_its_own_words():
    a = ask.ask(_question("4.D-J9"))
    assert (a.question, a.decide) == ("For a model", (("Note:", "R"),))


def test_places_that_share_a_question_each_get_their_own_evidence():
    parts = [
        {"kind": "radio button", "announced": {"name (ANDI)": n}, "visible": [n]}
        for n in ("Standard", "Express")
    ]
    given = {"components": parts, "heading_over_them": "Delivery speed"}
    q = _question(
        "5.C-J1", input=given, also_instances=["c2"], evidence_paths=["x.png"]
    )
    assert ask.facts(q, 1) == [
        ("Screen readers announce", '"Express"'),
        ("Text near it on the page", '"Express"'),
        ("Heading above", '"Delivery speed"'),
    ]
    assert ask.pictures(q, 1) == []  # x.png may be the other one's
    items = [{"number": 1, "image": None}, {"number": 3, "image": "b.png"}]
    q = _question("5.B-J1", input={"items": items})
    assert ask.pictures(q, 2) == ["b.png"] and ask.pictures(q, 0) == []


def test_recorded_text_is_short_and_on_one_line():
    q = _question("2.A-J2", input={"text": "a\n\u202eb " + "x" * 1000})
    [(_, text)] = ask.facts(q)
    assert text.startswith('"a b xxx') and len(text) < ask.LONGEST + 5


@pytest.mark.parametrize(
    "before, after",
    [
        (
            'A question about whether people can see a label for "ZIP" is still open.',
            '"ZIP"',
        ),
        (
            "An error appeared for X; a question about it is still open. See it.",
            "An error appeared for X. See it.",
        ),
        (
            "X changes slightly when it gets focus, but we could not decide whether "
            "that shows where focus is. Please look: load the page and press Tab.",
            "TOBI could not tell whether X shows a focus indicator. To see it, load "
            "the page and press Tab.",
        ),
        (
            "X works with a mouse but can't be reached with the keyboard; please "
            "check whether something else on the page does the same thing.",
            "X works with a mouse but can't be reached with the keyboard.",
        ),
        (
            "We could not tell whether the error for X says how to fix it. Please "
            "look: load the page and press Tab.",
            "An error appeared for X. To see it, load the page and press Tab.",
        ),
        ("The page timed out.", "The page timed out."),
    ],
)
def test_a_place_does_not_say_again_that_it_is_undecided(before, after):
    assert ask.without_the_question(before) == after


def test_a_summary_does_not_say_that_a_question_is_open():
    text = "The page mentions holding or timing; a question about it is still open."
    assert ask.without_open(text) == "The page mentions holding or timing."
    assert (
        ask.without_open(
            "Sent. A question about which button sends the form is "
            "still open (asked under 5.F)."
        )
        == "Sent."
    )


def test_an_icon_fonts_character_is_not_a_name():
    def q(name):
        return _question("4.D-J1", input={"element": {"name": name}})

    assert ask.element(q("\uf279")) == "" and ask.element(q("Menu")) == '"Menu"'


def test_no_sentence_tells_a_person_without_an_agent_to_tell_it():
    """Every ending the checks use is one that person.for_person takes off."""
    source = "".join(
        p.read_text("utf-8") for p in Path(checks.__file__).parent.glob("t*.py")
    )
    used = re.findall(r"(?:If you [^.\"{}]*, t|T)ell your assistant[^.\"{}]*\.", source)
    assert len(used) > 20
    used.append(
        "If the page documents a way out that we missed, tell your assistant the key "
        "and it will check it."  # 4.C's, over two lines there
    )
    assert {for_person("Found. " + x) for x in used} == {"Found."}


def test_9c_j2_shows_what_each_control_did():
    """Every 9.C question has words for a person; J2's say what appeared."""
    q = _question(
        "9.C-p1-shown-J2",
        input={
            "here": [{"n": 1, "role": "button", "appeared": "Soup recipe"}],
            "there": [{"n": 1, "role": "button", "appeared": "Cake recipe"}],
        },
    )
    assert "same thing" in ask.ask(q).question
    assert ask.facts(q) == [
        ("Here", 'a button that shows "Soup recipe"'),
        ("There", 'a button that shows "Cake recipe"'),
    ]
