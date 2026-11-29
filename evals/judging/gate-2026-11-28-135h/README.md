# Gate 2026-11-28-135h, #135: every test, all three rounds

Agent-assisted results, not certified Trusted Tester results. A development
rerun on the rounds' frozen pages; it never replaces any round's blind score.

## What ran

This branch at `42d842d` (4.A 1.22.0, 4.C 1.21.0, 4.D 1.14.0, 4.E 1.11.0,
4.F 1.18.0, 5.A to 5.D for H-08): a form behind a plain button opened as a
menu is (H-08), S7 for a group of like items in no reading order (the tag
cloud), 4.C and 4.E counting the onward Tabs, and 4.A's J1 shown opened
content open. `evals/apijudge_gate.py run --date 2026-11-28-135h --round
3|1|2 --types <gate 9c's 22 types> --frozen-mode replay --frozen-dir <copy>`,
every test, the server judge (CLI route, `claude-sonnet-5-5`), Chromium
158.0.8127.36 (not the pinned 153, #142), Playwright 1.63.0, ANDI 29.2.2,
one round at a time, nothing else using a browser beside it. Nothing was
loaded live. Round 3 ran in two jobs (`round3/run.json`'s note).

Freezes: the copies gate 2026-11-23-135e used (round 1 and round 2, #138's
copies; round 3, #138's copy with #134's p07 and p08 recordings), from the
Drive folder Abby gave on 2026-11-28, each checked against its
`SHA256SUMS.txt`.

Scored against gate 2026-11-17-9c with `compare.py`; every moved cell with
its rows is in `moved.md`. Gate 9c is the reference #135 has used since
step 15, so cells moved by #134, #136 and #138 (merged since) are moved
here too: 9.B, 19.A and most 4.D moves are theirs.

| Round | Agree | False FAIL | Missed FAIL | NEEDS REVIEW | Other |
| --- | --- | --- | --- | --- | --- |
| 1 | 79 → 85 | 3 → 5 | 0 → 0 | 71 → 63 | 0 → 0 |
| 2 | 131 → 140 | 9 → 6 | 0 → 0 | 79 → 72 | 1 → 2 |
| 3 | 121 → 158 | 6 → 4 | 0 → 1 | 88 → 50 | 5 → 7 |

No PASS where a key fails. One DOES NOT APPLY where a key fails (round 3
p08 9.A, below; not #135's tests).

## What #135 moved

- **Round 3:** 4.A PASS on p01 to p06 and 4.F PASS on p01, p02, p06, p07
  (key Pass), from NEEDS REVIEW; **p08 4.F FAIL with S7** (the forum's tag
  cloud; key Fail, "seems random"); p09 4.A FAIL (key Fail); p09 4.C and
  4.E PASS (the SDE "All" menu counted with the onward Tabs; key Pass);
  p04 4.F false FAIL to NEEDS REVIEW. Against the key: p09 4.F FAIL (S6,
  option a, as at 135e).
- **Round 2:** 4.F PASS on p01, p02 (was a false FAIL), p04, p06, p07, p10
  (key Pass); 4.A PASS on p02; p01 4.A FAIL now on the tooltip rows (M11),
  which the round's adjudications count as a validated catch; 4.D false
  FAIL to NEEDS REVIEW on p06 and p08; p02 5.D PASS (key Pass); p09 5.D
  PASS (adjudicated). Against the key, three, each traced:
  - **p07 4.A FAIL (fixed, rerun below):** the page's two videos get a new
    id on each load (`#html5_media_<random>`), so each of its seven
    Download buttons listed them again "inside what Download opens", and
    J1 failed those copies. 4.A 1.23.0: only what a trigger opened gives it
    candidates (fixture F53).
  - **p09 4.F FAIL:** the reveal guard held it at 9c; now J1 is asked and
    answers "does not preserve" on two S3 jumps in the WorldWide Telescope
    frame's pop-up text. A judge answer on a frame's order, close to
    #137 step 37 (frames pictured alone). Not changed here.
  - **p01 5.D FAIL:** the "Filters" panel is read now (guard RC held it);
    after Space on a filter checkbox the card feed redraws and focus falls
    to the page. #137 step 35b's pattern ("the same field drawn again is
    not a move"); not changed here.
- **Round 1:** 4.C and 4.E PASS on p04, 4.C on p05, 4.A on p08 and p09,
  4.D on p02 and p03 (key Pass); p07 4.F PASS to NEEDS REVIEW (the judge unsure on S3, as at
  135e). Against the key, two, both on p06 (Artemis III), both fixed:
  - **4.F and 4.A FAIL:** NASA's "Was this page helpful?" slide-in opens
    5 s after load, sets `aria-modal="true"`, takes focus and keeps Tab
    inside it. Walks past 5 s read it: 4.F raised S6 after the header
    menus, and 4.A listed the Landing Systems panel's link as out of reach.
    4.A 1.23.0 and 4.F 1.19.0: a walk a pop-up took over holds that trigger
    for a person (fixtures F52 and F49, each FAIL on the code before).

## Other moves (not #135's tests)

- Round 3 p08 9.A **DOES NOT APPLY (key Fail, "no skip link")**, and 9.B,
  9.C DOES NOT APPLY (key Pass): the forum page compared with other pages
  of another part of the site. It was NEEDS REVIEW at 9c and moved between
  pages from run to run on this branch (p09 in a discarded first run). #138
  (site tests) territory: reported in #135's comment for a follow-up issue.
- Round 3 p02 and p04 5.B agree to NEEDS REVIEW: the header's search field
  is hidden until its magnifier is pressed; J1's picture shows the bar
  closed and the judge answered unsure. Safe direction; a follow-up (picture
  a field a plain opener shows, open).
- Round 2 p03 and p06 9.C PASS to NEEDS REVIEW: the judge unsure whether
  "Go to this page" links do the same thing (9.C unchanged on this branch).
- Round 2 p08 3.A DOES NOT APPLY to NOT TESTED (key DNA): flashing found on
  this replay (3.A unchanged on this branch; p07's was already so at 9c).
- Unmoved false FAILs: round 1 p01 5.D, p02 5.C, p05 5.B; round 2 p08 and
  p09 5.B, p10 5.A; round 3 p07 and p08 5.A, p02 5.D. #137's steps.

## Rerun after the fixes (`../gate-2026-11-28-135h-fix/`)

Round 1 p06 and round 2 p07 alone, at `5fb5747`'s fixes plus F53's
(4.A 1.23.0, 4.F 1.19.0), same freezes, same judge.

- **Round 2 p07 4.A: FAIL to NEEDS REVIEW** (the page's own videos once,
  J1 unsure on them as at 9c). 4.F, 4.C, 4.E PASS.
- **Round 1 p06 4.A: FAIL to NEEDS REVIEW.** 4.F's pop-up triggers are M1
  ("a pop-up that the page opened by itself took keyboard focus"), **but
  4.F is still FAIL**, now by J1 on the page order: the YouTube player's
  controls ("Play video" before "Hide player controls"). Gate 9c answered
  preserves (PASS), 135e and this gate's round 1 unsure, this rerun does
  not preserve, with a reason that trails off mid-thought. An unstable
  answer from before this branch; a rule question for Abby (is a video
  player's own control order one widget's, as F16's overlay is the page's?).
