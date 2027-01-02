"""9.C reads what a control's code says before it clicks anything (spec
9c-consistent-identification.md section 2, *Read*): what it reads, what it
must leave to a click, and that a difference in names never rests on a read
that a click would contradict. No judge runs here."""

import pytest

from .harness import run_tests
from .test_9c_functions import asked, read

# Every control of v10-reads.html: the result its code gives. Any control not
# listed has to be clicked.
READ = {
    "r-panel": ("R1", ["Opening hours", "Map (127.0.0.1/9x/map.html)"]),
    "r-tab-on": ("R1", ["Ferry times"]),
    "r-tab-off": ("R1", ["Bridge times"]),
    "r-drop": ("R2", ["Small file", "Large file"]),
    "r-tip": ("R3", ["Open", "until noon"]),
    "r-slide": ("R4", ["Second slide"]),
    "r-odd-id": ("R1", ["Odd id"]),
    "r-bar": ("R1", ["Share to"]),
    "r-copy": ("R5", ["https://example.test/a"]),
    "r-copy-jq": ("R5", ["https://example.test/b"]),
}


async def test_what_the_code_says(settings, server):
    st, _ = await read(settings, server, "v10-reads", "v1-panel")
    got, traps = {}, set()
    for c in st.pages[0].comps:
        if not c.css.startswith(("#r-", "#n-")):
            continue
        if c.read is None:
            traps.add(c.css)
            continue
        shown = c.read.get("shows") or [what for _, what in c.read["did"]]
        got[c.css[1:]] = (
            c.read["rule"],
            [x.replace(f":{server.base.rpartition(':')[2]}", "") for x in shown],
        )
    assert got == READ
    assert len(traps) == 15 and all(x.startswith("#n-") for x in traps), traps


# case -> (tested page, other page, asked about, clicks, page outcome)
FLOW = {
    "same-name": ("v1-panel", "v3-panel-c", set(), 0, "PASS"),
    # Names differ: both are clicked before anything rests on the code.
    "renamed": ("v1-panel", "v2-panel-b", {("Topics", "Subjects")}, 2, "NEEDS_REVIEW"),
    "copy-renamed": (
        "v8-copy-attr",
        "v9-copy-attr-b",
        {("Copy link", "Get address")},
        2,
        "NEEDS_REVIEW",
    ),
    # Three menus under one id, as on nasa.gov: each has its own content.
    "one-id-three-menus": (
        "v4-menus",
        "v5-menus-b",
        {("Careers", "Work with us")},
        2,
        "NEEDS_REVIEW",
    ),
    # Two lists of different files: what the code says is enough to ask J2.
    "two-lists-to-judge": (
        "u50-files",
        "u51-files-renamed",
        set(),
        0,
        "NEEDS_REVIEW",
    ),
    # Its code says that it opens the other page's list; it prints.
    "code-is-wrong": ("v6-prints", "v2-panel-b", set(), None, "PASS"),
    # What it shows is not on the page before the click.
    "from-the-server": (
        "v7-from-server",
        "v2-panel-b",
        {("Topics", "Subjects")},
        2,
        "NEEDS_REVIEW",
    ),
}


async def test_one_repeated_button_is_one_entry_for_the_judge(settings, server):
    """Each card's button opens its own file; J2 sees the button once."""
    st, report = await read(settings, server, "v11-each-file", "v12-each-file-b")
    (q,) = report.open_questions
    assert q.question_id.endswith("-J2") and st.clicks == 0
    assert [len(q.input[side]) for side in ("here", "there")] == [1, 1]
    # ... and that it stands on each card, each for its own file.
    (here,) = q.input["here"]
    assert here["copies_on_page"] == 3
    assert here["other_copies_show"] == ["Deck plan 2 (PDF)", "Deck plan 3 (PDF)"]


@pytest.mark.parametrize(
    ("here", "there", "answer", "outcome", "row"),
    [
        # On three cards of each page: "none" is not enough for a PASS.
        ("v11-each-file", "v12-each-file-b", {"choice": "none"}, "NEEDS_REVIEW", "L3r"),
        ("v11-each-file", "v13-each-person", {"choice": "none"}, "NEEDS_REVIEW", "L3r"),
        # J2 paired them: its answer stands.
        (
            "v11-each-file",
            "v12-each-file-b",
            {"choice": "pairs", "same_pairs": [[1, 1]]},
            "FAIL",
            "C4",
        ),
        # Repeated on one page only, or on neither: "none" stands.
        ("v11-each-file", "u51-files-renamed", {"choice": "none"}, "PASS", "G5"),
        ("u50-files", "u52-projects", {"choice": "none"}, "PASS", "G5"),
    ],
)
async def test_a_button_on_every_card_is_never_passed_on_none(
    here, there, answer, outcome, row, settings, server
):
    got = await run_tests(
        settings,
        f"{server.base}/9x/{here}.html",
        ["9.C"],
        {"9.C": {"J2": answer, "J1": {"choice": "inconsistent"}}},
        other_pages=[f"{server.base}/9x/{there}.html"],
    )
    f = got["9.C"]
    assert f.outcome.value == outcome, f.rows
    assert row in {r.rpartition(":")[2] for r in f.rows}, f.rows


@pytest.mark.parametrize("case", sorted(FLOW))
async def test_read_then_click(case, settings, server):
    here, there, ask, clicks, outcome = FLOW[case]
    st, report = await read(settings, server, here, there)
    assert asked(st) == (ask, set())
    if clicks is not None:
        assert st.clicks == clicks
    (f,) = report.findings
    assert f.outcome.value == outcome, f.rows
