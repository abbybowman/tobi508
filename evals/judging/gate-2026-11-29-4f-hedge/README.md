# Rerun 2026-11-29-4f-hedge: round 1's Artemis III, 4.F 1.20.0 to 1.21.0

Agent-assisted results, not certified Trusted Tester results. A development
rerun of one frozen page; it never replaces the round's blind score.

Round 1 p06 (https://www.nasa.gov/mission/artemis-iii/, key Pass for 4.A
and 4.F) alone, every test, the server judge (CLI route), Chromium 158,
from the freeze copy gate 2026-11-28-135h used. After #164 its 4.F was
still FAIL (`../gate-2026-11-28-135h/README.md`, the rerun after the fixes).
Each run below replaced the one before in `round1/`.

| Code | 4.F | Why |
| --- | --- | --- |
| #164 (4.F 1.19.0) | FAIL | J1 on the page order: the YouTube player's controls and the footer's columns, "but I am not certain" |
| 1.20.0 (hedged answers unsure) | FAIL | J1 on the same order, this time with no hedge |
| 1.21.0 rubric (columns; a player's own order unsure) | FAIL | the page order now unsure (M9), but r2 "News & Events": the slide-in opened with the menu and took focus, S6, J1 does not preserve |
| 1.21.0 with the pop-up check against the region the button names (and 4.A 1.24.0) | **NEEDS REVIEW** | o1 unsure: "the video player controls order ... is a case careful testers differ on, and the footer navigation columns look like column order"; r7 M1 (the slide-in) |

4.A: NEEDS REVIEW throughout (an embedded frame not read, u1 M16).
Judge eval for the rubric: run 49 (`judge-eval-4f/`, `../../README.md`).
