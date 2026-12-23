"""Gate 2026-12-23-171 (#171): 2.C and 2.D, rules only, on all three rounds'
frozen pages after the clock check's screenshots finish animations, each cell
beside gates 2026-11-17-9c, 2026-11-30-142 and 2026-12-11-151.

    uv run python evals/judging/gate-2026-12-23-171/compare.py

Writes `compare-roundN.json` (`sides.real`: this run's cells, scored by each
round's own scorer and keys through gate 2026-11-16's helpers; `moved`: every
cell whose tool outcome or verdict differs from gate 9c or gate 151, with
142's beside it) and `compare.md`. Round 1's keys hold no answer for these tests, so its
cells are all `not_scored` and are compared by the tool's outcome alone. The
comparison decides nothing. Agent-assisted results,
not certified Trusted Tester results.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

JUD = REPO / "evals" / "judging"
TESTS = {"2.C", "2.D"}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


g9c = _load("g9c", JUD / "gate-2026-11-17-9c" / "compare.py")


def cells(rows: list[dict]) -> dict[tuple[str, str], dict]:
    return {(r["page"], r["test"]): r for r in rows if r["test"] in TESTS}


def main() -> None:
    md = [
        "# Gate 2026-12-23-171: 2.C and 2.D beside gates 9c, 142 and 151",
        "",
        "Agent-assisted results, not certified Trusted Tester results. A development",
        "rerun on the rounds' frozen pages; it never replaces any round's blind score.",
        "",
    ]
    for rnd in (1, 2, 3):
        dirs = sorted(
            p
            for p in (HERE / f"round{rnd}" / "r1" / "results").iterdir()
            if (p / "report.json").is_file()
        )
        real = [r for r in g9c.g16.side(dirs, g9c.KEYS[rnd]) if r["test"] in TESTS]
        base = cells(
            json.loads(
                (JUD / "gate-2026-11-17-9c" / f"compare-round{rnd}.json").read_text()
            )["sides"]["real"]
        )
        b142 = cells(
            json.loads(
                (JUD / "gate-2026-11-30-142" / f"compare-round{rnd}.json").read_text()
            )["sides"]["real"]
        )
        b151 = cells(
            json.loads(
                (JUD / "gate-2026-12-11-151" / f"compare-round{rnd}.json").read_text()
            )["sides"]["real"]
        )
        now = cells(real)
        moved = []
        for k, r in sorted(now.items()):
            o = base.get(k)
            u = b151.get(k, {})
            pair = (r["tool"], r["verdict"])
            if o and (
                (o["tool"], o["verdict"]) != pair
                or (u and (u["tool"], u["verdict"]) != pair)
            ):
                t = b142.get(k, {})
                moved.append(
                    {
                        "page": k[0],
                        "test": k[1],
                        "key": r["key"],
                        "9c": [o["tool"], o["verdict"]],
                        "142": [t.get("tool"), t.get("verdict")],
                        "151": [u.get("tool"), u.get("verdict")],
                        "now": [r["tool"], r["verdict"]],
                        "rows": r["rows"],
                        "judge_decided": r["judge_decided"],
                    }
                )
        per = g9c.per_test(real)
        then = g9c.per_test(list(base.values()))
        out = {
            "round": rnd,
            "note": "Agent-assisted results, not certified Trusted Tester results.",
            "baseline": "gate-2026-11-17-9c",
            "per_test": {
                t: {"now": dict(per[t]), "9c": dict(then.get(t, {}))}
                for t in sorted(per)
            },
            "moved": moved,
            "sides": {"real": real},
        }
        (HERE / f"compare-round{rnd}.json").write_text(json.dumps(out, indent=1) + "\n")
        md += [
            f"## Round {rnd}",
            "",
            "| Test | This run | Gate 9c |",
            "| --- | --- | --- |",
        ]
        md += [
            f"| {t} | {g9c.fmt(per[t])} | {g9c.fmt(then.get(t))} |" for t in sorted(per)
        ] or ["| (no cell scored: the keys hold no answer for these tests) | | |"]
        md += ["", f"Moved from gate 9c or 151: {len(moved)}", ""]
        if moved:
            md += [
                "| Page | Test | Key | 9c | 142 | 151 | Now | Rows |",
                "| --- | --- | --- | --- | --- | --- | --- | --- |",
            ]
            j = " / ".join
            md += [
                f"| {m['page']} | {m['test']} | {m['key']} | {j(map(str, m['9c']))}"
                f" | {j(map(str, m['142']))} | {j(map(str, m['151']))}"
                f" | {j(map(str, m['now']))}"
                f" | {' '.join(m['rows'] or [])} |"
                for m in moved
            ]
            md.append("")
    (HERE / "compare.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
