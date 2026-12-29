"""docs/KNOWN-LIMITS.md keeps its format, and the README's "Known wrong
outcomes" names the same tests."""

from __future__ import annotations

import importlib.util
import re

from tobi508.config import REPO_ROOT

DOC = (REPO_ROOT / "docs" / "KNOWN-LIMITS.md").read_text("utf-8")
WRONG = ["Tests", "Result", "When", "Seen on"]
LEFT = ["Tests", "When", "What to check", "Seen on"]
ROW_WORDS = 50
UNSEEN = "None recorded"
# "1.17.0", "step 35d", "#137 step": history belongs to git and the issue.
HISTORY = re.compile(r"\b\d+\.\d+\.\d+\b|\bsteps? \d+[a-z]?\b", re.I)


def _status_table():
    spec = importlib.util.spec_from_file_location(
        "status_table", REPO_ROOT / "evals" / "status_table.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _rows() -> list[tuple[list[str], list[str]]]:
    """Every table row with its table's header."""
    out, header = [], []
    for line in DOC.splitlines():
        if not line.startswith("|"):
            header = []
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not header:
            header = cells
        elif not set(line) <= set("|- "):
            out.append((header, cells))
    return out


def _ids(cell: str) -> set[str]:
    """The test ids in a cell: "4.A, 4.C to 4.E" is 4.A, 4.C, 4.D and 4.E."""
    ids = set()
    for n, a, b in re.findall(r"(\d+)\.([A-H])(?: to \1\.([A-H]))?", cell):
        ids |= {f"{n}.{chr(c)}" for c in range(ord(a), ord(b or a) + 1)}
    return ids


def test_every_row_fits_one_of_the_two_tables():
    rows = _rows()
    assert len(rows) > 20
    for header, cells in rows:
        assert header in (WRONG, LEFT), header
        assert len(cells) == len(header) and all(cells), cells
        assert _ids(cells[0]), cells


def test_rows_are_short_and_hold_no_history():
    for _, cells in _rows():
        text = re.sub(r"\]\([^)]*\)", "]", " ".join(cells))
        assert len(text.split()) <= ROW_WORDS, text
    assert not HISTORY.findall(DOC)


def test_readme_names_the_tests_with_a_wrong_pass_seen_on_a_page():
    seen = set()
    for header, (tests, result, *_, where) in _rows():
        if header != WRONG or where == UNSEEN or tests.startswith("Any"):
            continue
        if "PASS" in result or "DOES NOT APPLY" in result:
            seen |= _ids(tests)
    assert seen == _status_table().gap_tests()
