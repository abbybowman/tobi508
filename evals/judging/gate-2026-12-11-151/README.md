# Gate 2026-12-11-151, #151: 2.A to 2.D and 3.A after 3.A 1.5.0

Agent-assisted results, not certified Trusted Tester results. A development
rerun on the rounds' frozen pages; it never replaces any round's blind score.

**What ran.** 2.A, 2.B, 2.C, 2.D and 3.A on the 29 frozen pages of rounds
1 to 3 (round 1 `round1-frozen.zip`, round 2 its 12 parts rejoined, round 3
`round3-frozen-2026-11-16b.zip`, each checked against its recorded hashes),
replay mode, judge on for these types, Chrome 159 (Playwright 1.65.2), on
branch `fix-3a-flash-under-load` (`evals/apijudge_gate.py run --round N
--frozen-mode replay --frozen-dir D`). `roundN/run.json` records each run;
the reports stay local (results local, scores only).

**What is here.** `compare.py` scores each round with its own keys (gate
2026-11-16's helpers) and lists every cell that moved from gate
2026-11-17-9c, with gate 2026-11-30-142 beside it: `compare-roundN.json`,
`compare.md`. Round 1's keys hold no answer for these tests, so its cells
are compared by the tool's outcome alone.

**Repeats and controls**, to tell this branch's change from run-to-run
variance (3 runs each, same frozen pages; `run.json` in each folder):

| Folder | Code | Pages, tests | Outcomes |
| --- | --- | --- | --- |
| `round2-5340` | this branch | round 2 p08 (5340), 3.A | NOT TESTED 3 of 3 (A2) |
| `round2-5340-main` | `main` (3.A 1.4.1) | the same | NOT TESTED 3 of 3 (A2) |
| `round1-2c-branch` | this branch | round 1 p01, p05; 2.C, 2.D | p01 NEEDS REVIEW 3 of 3; p05 DOES NOT APPLY 1, NEEDS REVIEW 2 |
| `round1-2c-main` | `main` | the same | p01 NEEDS REVIEW 3 of 3; p05 DOES NOT APPLY 2, NEEDS REVIEW 1 |

**What moved from gate 9c, and why.** No cell is a PASS or DOES NOT APPLY
where a key fails. Round 3: nothing moved.

- Round 2 p08 (svs.gsfc.nasa.gov/5340), 3.A: DOES NOT APPLY (A4) → NOT
  TESTED (A2), key Does Not Apply. The stepped capture measures 7.5 flashes
  a second over 49,120 px at the bottom left in the first 0.4 s: a dialog's
  entrance (Tailwind `animate-in`, keyframes `enter`, 150 ms) whose lines of
  text slide past. `main` gives the same, 3 runs of 3, triggered by the
  screencast alone; gates 9c and 142 gave DOES NOT APPLY where Chrome sent
  the screencast no frames during it (#151's cause). Since 1.5.0 the
  animation is read as it starts, so the stepped capture runs every time:
  the outcome no longer depends on the screencast. Whether a slide-in of
  text counts as flashing is open (a question for the flash analysis, not
  for this change).
- Round 2 p02, p03, p04 (svs.gsfc.nasa.gov help, search and galleries), 2.C and 2.D: DOES NOT APPLY →
  NEEDS REVIEW (2.C A2), as in gate 142: the clock check's screen changed
  when the page's clock ran past its 150 s timer. Not this branch's change.
- Round 1 p05 (nasa.gov/missions), 2.C and 2.D: DOES NOT APPLY → NEEDS
  REVIEW (A2), same reason, 148 s timer. Varies from run to run on `main`
  and this branch alike (table above).
- Round 1 p01 (nasa.gov/spot-the-station), 2.D: NEEDS REVIEW → FAIL (N5),
  2.C still NEEDS REVIEW (A5, G3). In this run the ESA ISS tracker's
  seconds counter (`#secs`, in a frame) started counting during the watch
  (from 2.46 s); in the 6 repeats above it did not. Timing of the frame's
  load, not this branch's change; the key has no answer.
