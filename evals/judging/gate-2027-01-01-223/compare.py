"""Gate 2027-01-01-223 (#223): 4.A, 4.C to 4.F and 5.A to 5.D with the server
judge on all three rounds' frozen pages, each moved cell beside the key, its
comment, gate 2026-11-30-142 and the same page run on `main` the same day.

    uv run python evals/judging/gate-2027-01-01-223/compare.py BRANCH_DIR MAIN_DIR

The reports stay local, so their folders are arguments (`roundN/r1/results/`
in each). Writes `compare-roundN.json` (`sides.real`: this run's cells, scored
by each round's own scorer through gate 2026-11-17's helpers) and `moved.md`.
The comparison decides nothing. Agent-assisted results, not certified Trusted
Tester results.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
JUD = HERE.parent
BEFORE = JUD / "gate-2026-11-30-142"
NOTE = "Agent-assisted results, not certified Trusted Tester results."
TESTS = {"4.A", "4.C", "4.D", "4.E", "4.F", "5.A", "5.B", "5.C", "5.D"}

_spec = importlib.util.spec_from_file_location(
    "g17", JUD / "gate-2026-11-17" / "compare.py"
)
g17 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g17)


def side(folder: Path, rnd: int) -> dict[tuple[str, str], dict]:
    """This folder's scored cells for TESTS, with the rows that decided them."""
    results = folder / f"round{rnd}" / "r1" / "results"
    if not results.is_dir():
        return {}
    rows = g17._rows(results)
    out = {}
    for r in g17.g16.side(g17._dirs(results), g17.KEYS[rnd]):
        k = (r["page"], r["test"])
        if r["test"] in TESTS:
            out[k] = {**r, "rows": rows.get(k, [])}
    return out


def _cell(r: dict | None) -> str:
    if r is None:
        return "not run"
    return f"{r['tool'] or 'Needs Review'} ({' '.join(r.get('rows', [])[-3:])})"


def main() -> None:
    branch, main_dir = Path(sys.argv[1]), Path(sys.argv[2])
    md = [f"# Moved cells, {HERE.name}", "", NOTE, ""]
    for rnd in (1, 2, 3):
        new, other = side(branch, rnd), side(main_dir, rnd)
        base = json.loads((BEFORE / f"compare-round{rnd}.json").read_text("utf-8"))
        old = {(r["page"], r["test"]): r for r in base["sides"]["real"]}
        notes = g17._comments(g17.KEYS[rnd])
        results = branch / f"round{rnd}" / "r1" / "results"
        live = g17._live(results)
        tally = Counter(n["verdict"] for n in new.values())
        (HERE / f"compare-round{rnd}.json").write_text(
            json.dumps(
                {
                    "round": rnd,
                    "note": NOTE,
                    "baseline": BEFORE.name,
                    "live": live,
                    "tally": dict(sorted(tally.items())),
                    "sides": {"real": [new[k] for k in sorted(new)]},
                    "main": [other[k] for k in sorted(other)],
                },
                indent=1,
            )
            + "\n",
            "utf-8",
        )
        md += [
            f"## Round {rnd}",
            "",
            f"Loaded live: {'; '.join(live) or 'none'}. "
            + ", ".join(f"{v} {c}" for v, c in sorted(tally.items()))
            + ".",
            "",
            "| Page | Test | Key | Key's comment | Gate 142 | `main` | This branch |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for k, n in sorted(new.items()):
            sides = [x for x in (old.get(k), other.get(k)) if x]
            if all(x["tool"] == n["tool"] for x in sides):
                continue
            c = notes.get(k, "").replace("|", "/").replace("\n", " ")
            md.append(
                f"| {k[0]} | {k[1]} | {n['key']} | {c} | {_cell(old.get(k))} "
                f"| {_cell(other.get(k))} | {_cell(n)} |"
            )
        md.append("")
    (HERE / "moved.md").write_text("\n".join(md).rstrip() + "\n", "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
