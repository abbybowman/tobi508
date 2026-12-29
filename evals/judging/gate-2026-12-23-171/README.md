# Gate 2026-12-23-171, #171: 2.C and 2.D after the clock check's screenshots finish animations

Agent-assisted results, not certified Trusted Tester results. A development
rerun on the rounds' frozen pages; it never replaces any round's blind score.

**What ran.** 2.C and 2.D, rules only (judge off, `--dry`; no question
decides these cells), on the 29 frozen pages of rounds 1 to 3, replay mode,
Chrome 159.0.8154.6 (Playwright 1.65.2), on branch `fix-2c-clock-fade`
(`evals/apijudge_gate.py run --round N --types 2.C,2.D --tests 2.C,2.D --dry
--frozen-mode replay --frozen-dir D`). Archives: round 1 `round1-frozen.zip`
and round 3 `round3-frozen-2026-11-16b.zip` match their `ARCHIVE.md` hashes
(round 3's 30 files also match `frozen-MANIFEST.sha256`); round 2's 12 parts
match `SHA256SUMS.txt`, its manifest and the rejoined zip match
`round2/results/ARCHIVE.md`. No page was loaded live. `roundN/run.json`
records each run; the reports stay local (scores only).

**What is here.** `compare.py` scores each round with its own keys and lists
every cell that differs from gate 2026-11-17-9c or gate 2026-12-11-151, with
gate 2026-11-30-142 beside it (`compare-roundN.json`, `compare.md`).
`moved.json` lists the cells that differ from gate 142, for 2.C and 2.D only;
`evals/status_table.py` lays it over gate 142 for round 2.

**What moved, and why.** No cell is a PASS or DOES NOT APPLY where a key
fails. Round 3: nothing moved.

- Round 2 p02, p03, p04 (svs.gsfc.nasa.gov help, search and galleries), 2.C
  and 2.D: NEEDS REVIEW (2.C A2, "the page's screen changed") in gates 142
  and 151 → DOES NOT APPLY (2.C A3), key Does Not Apply, as in gate 9c. Each
  page marks its current section's menu link active with Bootstrap's
  ScrollSpy, and Bootstrap fades the link's colour over 0.15 s; the clock
  check's first screenshot caught it mid-fade. Its screenshots now finish
  transitions first. Parse.ly's heartbeat (about 150 s) is the timer.
- Round 1 p05 (nasa.gov/missions), 2.C and 2.D: still NEEDS REVIEW (A2,
  the screen changed), not keyed. Not an animation: in 4 of 6 repeats the
  first screenshot was taken before Chrome drew a card's image (a 669 kB
  WebP the page's script adds; "3D Tissue Chips"), which later screenshots
  show. Its address does not change. A load race outside #171.
- Round 1 p01 (nasa.gov/spot-the-station), 2.D: FAIL in gate 151 → NEEDS
  REVIEW (A1, 2.C A2: polling about every 1.1 s), as in gates 9c and 142.
  Gate 151's FAIL was the frame-timing variance its README describes.
