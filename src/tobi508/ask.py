"""The open questions of a run in words for a person (#184).

A question in a report is written for the LLM that may answer it: it names
inputs and choices, and its rubric covers every case the evals met. `ask`
gives a person the same question in plain words, with what makes the place pass
or fail, and `facts` the text TOBI recorded that the answer depends on.

Each entry says what the test's rules spec does with that answer, so it is
versioned with the spec: specs/rules/asks.lock records each test's words and the
spec_version they were checked against (`lock_text`). The LLM's own wording
stays in report.json and is not used here, so nothing in this file can change
an answer or an outcome.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from tobi508.models import Answer, OpenQuestion
from tobi508.person import printable

LONGEST = 300  # of a recorded text, in characters


@dataclass(frozen=True)
class Ask:
    question: str
    # How to decide: ("Passes if", "its words say …").
    decide: tuple[tuple[str, str], ...]


PASS, FAIL, DNA = "Passes if", "Fails if", "Does not apply if"
YES, NO, NOTE = "Yes if", "No if", "Note:"

_STOP_TEXT = (
    (YES, "it names a key, a button or a setting that does this."),
    (NO, "it says nothing about that."),
)
_STOP_CONTROL = Ask(
    "Would someone looking at the page recognize this control as a way to pause, "
    "stop or hide the moving content?",
    (
        (
            YES,
            "its name or icon says pause, stop, hide, play/pause or slower, and it is "
            "in view with the content or at the top of the page.",
        ),
        (
            FAIL,
            'it says something else ("Menu", "Next"), or has no name or icon that '
            "people can see.",
        ),
    ),
)
_MARKED_WRONG = Ask(
    "Does the field's new look mark it as wrong?",
    (
        (
            FAIL,
            "it does (a red or warning-colored border, background or icon), because "
            "no text explains the error.",
        ),
        (
            DNA,
            "the new look is green or neutral: then the field shows no error.",
        ),
    ),
)
_SAY_WHAT_CHANGED = (
    (PASS, "its own words say what changed."),
    (
        FAIL,
        "it says nothing about the change, or shows the new content without saying "
        "that it changed.",
    ),
)
_CONTEXT_FAIL = (
    "it covers most of the page or its main content, makes the rest of the page "
    "unusable, or asks people to act before they go on"
)

ASKS = {
    "2.A-J2": Ask(
        "Does this text tell people how to pause, stop, mute or turn down the sound?",
        _STOP_TEXT,
    ),
    "2.B-J1": Ask(
        "Would this content lose its meaning or its use if it did not move?",
        (
            (
                DNA,
                "movement is the point (a game, a simulation, a demonstration of "
                "movement), or it is a loading indicator shown only while nothing can "
                "be used yet.",
            ),
            (
                "Applies if",
                "it is decoration, a carousel, a ticker, a banner, a background video "
                "or an animated image.",
            ),
        ),
    ),
    "2.B-J2": _STOP_CONTROL,
    "2.B-J3": Ask(
        "Does this text tell people how to pause, stop, hide or slow the moving "
        "content?",
        _STOP_TEXT,
    ),
    "2.C-J1": _STOP_CONTROL,
    "2.C-J2": Ask(
        "Does this text tell people how to pause, stop, hide or slow the changing "
        "content?",
        _STOP_TEXT,
    ),
    "2.D-J1": Ask(
        "The page changed by itself and moved focus here. Would someone hearing this "
        "text know what changed?",
        _SAY_WHAT_CHANGED,
    ),
    "2.D-J2": Ask(
        "The page changed by itself and a dialog opened. Does the dialog say what "
        "changed?",
        _SAY_WHAT_CHANGED,
    ),
    "4.A-J1": Ask(
        "Can a keyboard user do the same thing another way on this page?",
        (
            (
                PASS,
                "something the keyboard does reach plainly does the same job: a second "
                "button, a link with the same purpose, a field where Enter does it.",
            ),
            (
                FAIL,
                "nothing the keyboard reaches does that job. A link to another page "
                "that might offer it does not count.",
            ),
        ),
    ),
    "4.A-J2": Ask(
        "Do people need the information in this tooltip?",
        (
            (
                PASS,
                "it repeats what the page or the element's name already says, or is "
                "decoration.",
            ),
            (
                FAIL,
                "people need it and the page and the element's name do not give it: "
                "instructions or a format for a field, the only label of an icon, what "
                "an abbreviation means.",
            ),
        ),
    ),
    "4.B-J1": Ask(
        "Does the page tell keyboard users to hold a key down for a time, or to press "
        "a key several times quickly?",
        (
            (
                PASS,
                'its words are not about keys ("hold your card up to the camera", '
                '"apply quickly").',
            ),
            (
                FAIL,
                "it does, and nothing else on the page does the same thing with a "
                "normal key press.",
            ),
        ),
    ),
    "4.B-J2": Ask(
        "Can people do the same thing on this page with a normal key press?",
        (
            (PASS, "something else the keyboard reaches plainly does the same job."),
            (FAIL, "nothing else the keyboard reaches does that job."),
        ),
    ),
    "4.C-J1": Ask(
        "Does the page name a key that gets keyboard focus out of here?",
        (
            (
                PASS,
                "text people can see names a key for leaving this part of the page, "
                "and that key works.",
            ),
            (
                FAIL,
                "it names no such key, and nothing else gets keyboard focus out. A "
                "list of shortcuts with no key for leaving does not count.",
            ),
        ),
    ),
    "4.C-J2": Ask(
        "Does this part of the page ask people to enter or choose something before "
        "they can go on?",
        (
            (
                YES,
                "it has a consent box, a required field, or an age or location "
                "question. Answer it, then check that the keyboard can leave.",
            ),
            (
                FAIL,
                "it asks for nothing (a menu, a carousel, a media player, a toolbar, a "
                "text editor) and the keyboard cannot leave it.",
            ),
        ),
    ),
    "4.D-J1": Ask(
        "When keyboard focus is on this element, can you see that it is?",
        (
            (
                PASS,
                "something on the element or touching it visibly changes: an outline, "
                "a border, an underline, a color, an added icon.",
            ),
            (
                FAIL,
                "you would not notice any change, or the only change is somewhere else "
                "on the page, such as a slideshow.",
            ),
        ),
    ),
    "4.E-J1": Ask(
        "Does the dialog take over the page?",
        (
            (
                PASS,
                "it only adds something and leaves the page usable: a tooltip, a hint, "
                "a list of suggestions, a small panel beside the element.",
            ),
            (FAIL, _CONTEXT_FAIL + "."),
        ),
    ),
    "4.F-J1": Ask(
        "Does keyboard focus move in an order that makes sense for reading and using "
        "the page?",
        (
            (
                PASS,
                "each part keeps its meaning and can be used, even in another order "
                "than drawn: one column after another, or cards in any order with "
                "each card's own parts together.",
            ),
            (
                FAIL,
                "Tab or Shift+Tab splits a group (address fields mixed with others), "
                "takes steps out of order, jumps between unrelated areas, reaches a "
                "menu's content far from its button, or goes through like items, such "
                "as tags, in no order you can follow.",
            ),
            (
                DNA,
                "the order cannot change what the items mean, as in a row of social "
                "media icons.",
            ),
        ),
    ),
    "5.A-J1": Ask(
        "Can people see a label or instructions for this field?",
        (
            (
                PASS,
                "words or a picture beside, above or inside the field go with it, "
                "whether they are accurate or not. A button beside a box counts.",
            ),
            (
                FAIL,
                "nothing people can see goes with it. Placeholder text does not count, "
                "because it disappears when people type. A question over a set of "
                "options does not count as the label of one option.",
            ),
            (
                NOTE,
                "testers differ on a drop-down whose only words are a prompt, such as "
                '"Select a state".',
            ),
        ),
    ),
    "5.B-J1": Ask(
        "Does each label make clear what to enter, or what the button does?",
        (
            (
                PASS,
                "the label says it, even in one word, or a heading or group label "
                "beside it does. A well-known icon counts, such as a magnifier on a "
                "search box.",
            ),
            (
                FAIL,
                'the label is unrelated or says nothing ("Field 1", "Info"), several '
                "fields have the same label with nothing to tell them apart, or the "
                "format a field needs appears only in an error message.",
            ),
        ),
    ),
    "5.C-J1": Ask(
        "Do screen readers announce what this is for, and every instruction shown "
        "with it?",
        (
            (
                PASS,
                "what is announced says what it is for and includes what is shown for "
                'it: "required", a format, the question that options answer.',
            ),
            (
                FAIL,
                "something shown for it is not announced, or what is announced does "
                'not say what it is for ("Field 1", "Click").',
            ),
        ),
    ),
    "5.C-J1-buttons": Ask(
        "Can a screen reader user tell which row each of these buttons acts on?",
        (
            (PASS, "what is announced for each button tells them apart."),
            (FAIL, 'they all sound the same (such as "X" or "Remove").'),
        ),
    ),
    "5.D-J1": Ask(
        "Does the page say that this will happen, before people reach the field?",
        (
            (PASS, "text before the field says what will happen when it changes."),
            (FAIL, "no text says so, or the text only labels the field."),
        ),
    ),
    # With J2, which decides first: rows M11 and M12.
    "5.D-J1-after": Ask(
        "If the change takes over the page: does the page say that this will happen, "
        "before people reach the field?",
        (
            (
                NOTE,
                "skip this when the change only adds something. The place then passes, "
                "whatever the page says.",
            ),
            (PASS, "text before the field says what will happen when it changes."),
            (FAIL, "no text says so, or the text only labels the field."),
        ),
    ),
    "5.D-J2": Ask(
        "Does the change take over the page?",
        (
            (
                PASS,
                "it only adds something related: more fields, a hint, a message, a "
                "total that updates.",
            ),
            (
                FAIL,
                _CONTEXT_FAIL + ", or replaces the main content, and no text before "
                "the field says that this will happen.",
            ),
        ),
    ),
    "5.D-J3": Ask(
        "What happens when this field gets a value that it accepts?",
        (
            (
                NOTE,
                "TOBI's value was refused. Enter a made-up one that fits the "
                "instructions, and leave the field.",
            ),
            (
                FAIL,
                "the page then changes, moves focus or opens something, and no text "
                "before the field says so.",
            ),
        ),
    ),
    "5.F-J0": Ask(
        "Which button sends this form, or goes to the next step?",
        (
            (
                NOTE,
                "press it with one field wrong or empty. The page should say in text "
                "which field is wrong and what is wrong with it.",
            ),
        ),
    ),
    "5.F-J1": Ask(
        "Does the error message say which field is wrong, and what is wrong with it?",
        (
            (
                PASS,
                'it names the field and says what is wrong ("is required"), and '
                "the page draws attention to it.",
            ),
            (
                FAIL,
                'it does not say which field ("Please fix the errors below"), or does '
                "not say what is wrong.",
            ),
            (DNA, "the message is not about this field."),
        ),
    ),
    "5.F-J2": _MARKED_WRONG,
    "5.G-J0": Ask(
        "Which button sends this form, or goes to the next step?",
        (
            (
                NOTE,
                "press it with one field wrong or empty. The page should say how to "
                "fix the error.",
            ),
        ),
    ),
    "5.G-J1": Ask(
        "Does the page say how to fix the error?",
        (
            (
                PASS,
                "the message or the field's instructions say what to enter (\"must be "
                '5 digits", "is required" for an empty field) or suggest a value.',
            ),
            (FAIL, 'they say only that the value is wrong ("Invalid entry").'),
            (
                DNA,
                "no correction could be known, as for a wrong account number, or the "
                "message is not about this field.",
            ),
        ),
    ),
    "5.G-J2": _MARKED_WRONG,
    "5.H-J1": Ask(
        "Does this page have a form of more than one step that makes a payment or a "
        "legal agreement, changes or deletes saved data, or submits test answers?",
        (
            (
                DNA,
                "it has no such form (a search, a sign-up, a contact form and a login "
                "are not), or the form is all on one page and sent at once.",
            ),
            (
                "Applies if",
                "it does. People must then be able to check, correct or undo what they "
                "send.",
            ),
        ),
    ),
    "5.H-J2": Ask(
        "Can people check, correct or undo what they send with this form?",
        (
            (
                PASS,
                "it shows their entries with a way to change them, asks them to "
                "confirm before it sends, or lets them cancel or undo afterwards.",
            ),
            (FAIL, "it does none of these."),
        ),
    ),
    "9.A-J1": Ask(
        "Does this text name a keyboard shortcut that skips the repeated content at "
        "the top of the page?",
        (
            (PASS, "it does, and the shortcut works."),
            (
                FAIL,
                "the keys it names do something else, or it only talks about "
                "keyboards.",
            ),
        ),
    ),
    "9.A-J2": Ask(
        "Is everything this skips repeated on the site's other pages?",
        (
            (
                YES,
                "it is navigation, a banner, breadcrumbs, a section menu, a site "
                "search or a page header, even if its words differ from page to page.",
            ),
            (NO, "it includes content that belongs to this page only."),
        ),
    ),
    "9.C-J1": Ask(
        "These do the same thing on two pages. Are they named the same way?",
        (
            (
                PASS,
                "they use the same words, or a pattern that changes only with the page "
                '("Chapter 2", "Chapter 3").',
            ),
            (
                FAIL,
                'they use different words for the same thing ("Sign in", "Log in"), or '
                "one has no name.",
            ),
            (DNA, "they do different things."),
        ),
    ),
    "9.C-J2": Ask(
        "TOBI used these controls on both pages. Does one here do the same thing as "
        "one there?",
        (
            (
                YES,
                "they do the same thing to the same kind of item, even if the items "
                "differ: a button that opens a recipe on each page. Their names must "
                "then match.",
            ),
            (NO, "they show different things, such as two menus with other links."),
        ),
    ),
    "19.A-J1": Ask(
        "Is this page a step in a process that people complete in order, or the "
        "result of one?",
        (
            (
                DNA,
                "it is: a checkout step, a review page, a confirmation, search "
                "results.",
            ),
            (
                "Applies if",
                "people can open it directly, even if it holds a form. There must then "
                "be more than one way to find it.",
            ),
        ),
    ),
}


def _key(q: OpenQuestion) -> str:
    key = f"{q.test_id.value}-{q.question_id.rsplit('-', 1)[-1]}"
    if key == "5.C-J1":
        kinds = {c.get("kind") for c in q.input.get("components") or []}
        if kinds == {"button"}:
            return key + "-buttons"
    return key


def ask(q: OpenQuestion) -> Ask:
    """The question for a person; the LLM's own wording when there is none."""
    found = ASKS.get(_key(q))
    return found or Ask(printable(q.question), ((NOTE, printable(q.rubric)),))


def asks(questions: Iterable[OpenQuestion]) -> tuple[Ask, ...]:
    """What to ask about one place, each question once, in the order a person
    settles them, whatever order the check asked them in."""
    found = {_key(q): q for q in questions}
    first = ["5.D-J2", "5.D-J1"]
    keys = sorted(found, key=lambda k: (first.index(k) if k in first else 9, k))
    both = set(first) <= set(found)
    return tuple(
        dict.fromkeys(
            ASKS["5.D-J1-after"] if both and k == "5.D-J1" else ask(found[k])
            for k in keys
        )
    )


def named(a: Ask, q: OpenQuestion) -> Ask:
    """The question with its element's name, when it has one."""
    name = element(q)
    text = a.question.replace("this element", name) if name else a.question
    return replace(a, question=text)


def settled_by_another(q: OpenQuestion, answers: dict[str, Answer]) -> set[int]:
    """Which of the places of `q` (0 for its first) no longer need it: 5.D's J1
    does not count once J2 says that the change only adds content (row M11)."""
    if _key(q) != "5.D-J1":
        return set()
    done = set()
    for n, i in enumerate((q.instance, *q.also_instances)):
        a = answers.get(f"5.D-{i}-J2")
        if a and a.choice and a.choice.choice == "content_only":
            done.add(n)
    return done


def element(q: OpenQuestion) -> str:
    """The name, in quotes, of the element 4.D asks about; "" when it has none
    a person could read (an icon font's character), or the question is another
    test's. From the page: escape it."""
    name = (q.input.get("element") or {}).get("name") or ""
    readable = _key(q) == "4.D-J1" and any(c.isalnum() for c in name)
    return _quoted(name) if readable else ""


# ── What TOBI recorded that the answer depends on ────────────────────────────


def _words(value: Any) -> str:
    """A recorded value as one short line; "" when there is nothing."""
    if isinstance(value, dict):
        value = [v for v in value.values() if isinstance(v, str) and v]
    if isinstance(value, (list, tuple)):
        value = "; ".join(dict.fromkeys(w for v in value if (w := _words(v))))
    text = printable(str(value)) if value else ""
    return text if len(text) <= LONGEST else text[:LONGEST].rstrip() + "…"


def _quoted(value: Any) -> str:
    text = _words(value)
    return f'"{text}"' if text else ""


def _named(side: Any) -> str:
    side = side or {}
    page, name = _words(side.get("page")), _quoted(side.get("name")) or "no name"
    note = _words(side.get("description"))
    return (
        f"{name} ({_words(side.get('role'))})"
        + (f", described as {note}" if note else "")
        + (f", on {page}" if page else "")
    )


def _showed(c: dict[str, Any]) -> str:
    return f"a {_words(c.get('role'))} that shows {_quoted(c.get('appeared'))}"


def pictures(q: OpenQuestion, place: int) -> list[str]:
    """The question's pictures of one of its places. Places that share a
    question each have their own, or none."""
    if items := q.input.get("items"):
        mine = [x for x in items if x.get("number") == place + 1]
        return [x["image"] for x in mine if x.get("image")]
    return [] if q.also_instances else q.evidence_paths


def facts(q: OpenQuestion, place: int = 0) -> list[tuple[str, str]]:
    """Label and text about one of the question's places, from tested pages:
    whoever shows them must escape them."""
    i, key = q.input, _key(q)
    found: list[tuple[str, str]] = []
    if key in ("2.A-J2", "2.B-J3", "2.C-J2"):
        found = [("Text on the page", _quoted(i.get("text")))]
    elif key == "2.B-J1":
        found = [("What moves", _words(i.get("content")))]
    elif key == "5.H-J2":
        found = [("Shown after TOBI sent the form", _quoted(i.get("after_submit")))]
    elif key in ("2.B-J2", "2.C-J1"):
        found = [("The control", _quoted((i.get("mechanism") or {}).get("name")))]
    elif key == "2.D-J1":
        found = [("Text that got focus", _quoted(i.get("focused")))]
    elif key == "2.D-J2":
        d = i.get("dialog") or {}
        found = [("The dialog", _quoted([d.get("name"), d.get("text")]))]
    elif key == "4.A-J2":
        found = [("Tooltip", _quoted(i.get("title")))]
    elif key in ("4.B-J1", "9.A-J1"):
        found = [("Text on the page", _quoted(i.get("matches") or i.get("text")))]
    elif key.startswith("5.C-J1"):
        c = ((i.get("components") or [])[place : place + 1] or [i])[0]
        found = [
            ("Screen readers announce", _quoted(c.get("announced")) or "nothing"),
            ("Text near it on the page", _quoted(c.get("visible"))),
        ]
        over = i.get("heading_over_it") or i.get("heading_over_them")
        found.append(("Heading above", _quoted(over)))
    elif key == "5.D-J3":
        found = [("Value TOBI tried", _quoted(i.get("tried")))]
    elif key in ("5.F-J0", "5.G-J0"):
        names = [c.get("name") for c in i.get("controls") or []]
        found = [
            ("TOBI pressed", _quoted(i.get("pressed"))),
            ("Buttons in the form", _words(names)),
        ]
    elif key in ("5.F-J1", "5.G-J1"):
        errors = [e.get("text") for e in i.get("errors") or [] if isinstance(e, dict)]
        found = [("Message shown", _quoted(errors))]
        told = (i.get("instructions") or {}).get("description")
        found.append(("The field's instructions", _quoted(told)))
    elif key == "9.A-J2":
        skipped = [u.get("text") for u in i.get("skipped") or [] if isinstance(u, dict)]
        found = [("What it skips", _words(skipped))]
    elif key == "9.C-J1":
        found = [("Here", _named(i.get("here"))), ("There", _named(i.get("there")))]
    elif key == "9.C-J2":
        found = [
            (label, _words([_showed(c) for c in i.get(side) or []]))
            for label, side in (("Here", "here"), ("There", "there"))
        ]
    return [(label, text) for label, text in found if text]


# ── A place's sentence, when its question follows ────────────────────────────

_REPEATS = (
    # "Changes slightly" may be the next element's focus ring, drawn close by.
    (
        re.compile(
            r"^(.*) changes slightly when it gets focus, but we could not decide "
            r"whether that shows where focus is\. Please look: "
        ),
        r"TOBI could not tell whether \1 shows a focus indicator. To see it, ",
    ),
    (re.compile(r"; a question about (?:it|a value it accepts) is still open"), ""),
    (
        re.compile(
            r"^A question about (?:whether people can see a label for|what screen "
            r"readers announce for) (.*) is still open\.$"
        ),
        r"\1",
    ),
    (
        re.compile(
            r"^We could not tell whether what screen readers announce for (.*) "
            r"includes everything shown next to it\. Please check it with a screen "
            r"reader\.$"
        ),
        r"\1",
    ),
    (
        re.compile(
            r"; please check whether (?:something else on the page does the same "
            r"thing(?: without timing)?|it matters)\.$"
        ),
        ".",
    ),
    (
        re.compile(
            r"^We could not decide whether (.*) lets keyboard users skip the repeated "
            r"content; a person should try it: "
        ),
        r"To try \1: ",
    ),
    (
        re.compile(
            r"^We could not tell whether (?:the error for (.*) says how to fix it|a "
            r"correct value for (.*) could be known)\. Please look: "
        ),
        r"An error appeared for \1\2. To see it, ",
    ),
    (
        re.compile(
            r"^We could not tell whether (.*) has a label people can see\. "
            r"Please look at it\.$"
        ),
        r"\1",
    ),
    (
        re.compile(
            r"^A person should check whether (.*) says what to enter or what the "
            r"button does\.$"
        ),
        r"\1",
    ),
    (
        re.compile(
            r"^Whether (.*) lands just after the repeated content is still an open "
            r"question\. To try it: "
        ),
        r"To try \1: ",
    ),
    (
        re.compile(
            r",? (?:but|and) we could not (?:decide|tell) whether [^.]*\. Please look: "
        ),
        ". To see it, ",
    ),
    (re.compile(r"; a person should try it: (?=load the page)"), ". To see it, "),
    (re.compile(r"Please look: (?=load the page)"), "To see it, "),
)


def without_the_question(sentence: str) -> str:
    """What was found at a place, without saying again that it is undecided."""
    for pattern, new in _REPEATS:
        sentence = pattern.sub(new, sentence)
    return sentence


_OPEN = re.compile(
    r"; a question about it is still open"
    r"| A judgment question about it is still open, so we could not decide yet\."
    r"| ?A question about which button sends the form is still open"
    r"(?: \(asked under 5\.F\))?\."
)


def without_open(summary: str) -> str:
    """A test's summary without saying that a question is open, when the
    questions follow it."""
    return _OPEN.sub("", summary)


# ── The words' version ───────────────────────────────────────────────────────

LOCK_NAME = "asks.lock"
LOCK_HEAD = (
    "# The words a person reads for each test's questions (src/tobi508/ask.py): the\n"
    "# spec_version they were checked against, and their SHA-256. Changing the words\n"
    "# takes a new spec_version; a new spec_version means reading the words again.\n"
    "# Then: uv run python -m tobi508.rules lock (tests/test_spec_versions.py)\n"
)


def words_sha256() -> dict[str, str]:
    """TT test ID -> the hash of everything ASKS says for that test."""
    words: dict[str, list[str]] = {}
    for key in sorted(ASKS):
        a = ASKS[key]
        text = [key, a.question, *(x for pair in a.decide for x in pair)]
        words.setdefault(key.split("-")[0], []).append("\n".join(text))
    return {
        t: hashlib.sha256("\n\n".join(w).encode("utf-8")).hexdigest()
        for t, w in words.items()
    }


def lock_text(rules_dir: Path) -> str:
    from tobi508.rules import load_specs

    versions = {t.value: s.spec_version for t, s in load_specs(rules_dir).items()}
    rows = [f"{t} {versions[t]} {sha}\n" for t, sha in sorted(words_sha256().items())]
    return LOCK_HEAD + "".join(rows)
