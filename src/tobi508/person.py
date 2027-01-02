"""TOBI's results in words for a person with no LLM agent (#182).

A finding's summary is written once, for the calling agent to relay, so it
names tool inputs (`other_pages`, `no_time_limit=true`) and tools. Someone
using the `tobi508 test` command has options instead. Only the wording for
the screen changes: the saved report keeps every sentence as it was decided,
and no outcome is decided here.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from tobi508.models import MORE

# What an agent's text says, and what a person types or reads instead.
_WORDS = (
    (MORE, ""),
    ("; follow it with tobi_run_status", ""),
    ("one call checks", "one run checks"),
    ("more than one call allows", "more than one run allows"),
    ("(the call will take", "(the run will take"),
    ("(the call can then take", "(the run can then take"),
    ("call again", "run it again"),
)
# With no agent there is no assistant to tell.
_TELL = re.compile(
    r" ?(?:If you (?:disagree|can see a focus indicator we missed), tell your "
    r"assistant|Tell your assistant what happened|If the page documents a way out "
    r"that we missed, tell your assistant the key and it will check it)\."
)
_TESTS = re.compile(r'\btests \["([\d.A-Z]+)"\]')
_OPTIONS = (
    (re.compile(r"\bno_time_limit=true\b"), "--no-time-limit"),
    (re.compile(r"\bother_pages\b"), "--other-pages"),
)


def printable(text: str) -> str:
    """`text` on one line with no control or direction-changing characters.
    Names and quotes in it come from the tested page, which could otherwise
    move a terminal's cursor, recolor it or reorder what a person reads."""
    text = re.sub(r"\s+", " ", text)
    return "".join(
        c for c in text if unicodedata.category(c) not in ("Cc", "Cf", "Cs")
    ).strip()


def for_person(text: str) -> str:
    """A sentence of a result with the command's options in place of the
    tools' inputs, safe to print."""
    for old, new in _WORDS:
        text = text.replace(old, new)
    text = _TELL.sub("", text)
    text = _TESTS.sub(r"--tests \1", text)
    for pattern, new in _OPTIONS:
        text = pattern.sub(new, text)
    return printable(text)


def command(call: dict[str, Any]) -> str:
    """A follow-up call (Report.follow_up_calls) as the options to add to
    `tobi508 test <the same address>`. The address is left out: it comes from
    outside TOBI, and a shell would read characters in it."""
    parts = []
    if call.get("tests"):
        ids = [str(getattr(t, "value", t)) for t in call["tests"]]
        parts.append("--tests " + " ".join(ids))
    if call.get("no_time_limit"):
        parts.append("--no-time-limit")
    return " ".join(parts)
