# Gate 2027-01-01-223, #223: 4.A, 4.C to 4.F, 5.A to 5.D, all three rounds

Agent-assisted results, not certified Trusted Tester results. A development
rerun on the rounds' frozen pages; it never replaces any round's blind score.

**What ran.** The nine tests whose specs #223 changes, at `020dea0`, on the 29
frozen pages, replay mode, nothing loaded live, with the server judge (CLI
route, `claude-sonnet-5-5`), two or three jobs at a time. Chromium
159.0.8154.112, Playwright 1.65.2. Freezes, from the Drive folder Abby gave on
2027-01-01: rounds 1 and 2, #138's copies; round 3, #138's copy with #134's p07
and p08 recordings (`34e95dbc…`, `26cb20bb…`), each checked against its
recorded hashes. The 14 pages with a moved cell then ran once on `main`
(`102eef1`) with the same judge, browser and freezes.

**Scores** (`compare-roundN.json`; every moved cell beside its key and comment
in `moved.md`):

| Round | Agree | NEEDS REVIEW | False FAIL |
| --- | --- | --- | --- |
| 1 | 38 | 42 | 1 |
| 2 | 56 | 32 | 2 |
| 3 | 68 | 21 | 1 |
| All | 162 | 95 | 4 |

- **No PASS or DOES NOT APPLY where a key fails.** The four false FAILs are
  gate 142's: round 1 p02 5.C, round 2 p06 4.A and p07 4.D, round 3 p09 4.F.
- **The new rows decided no cell.** No page had a tab panel (S8) or opened
  content (S9) that M10 takes. Three pages have tab lists where Tab goes
  through the other tabs first (round 1 p04 and p06, round 2 p08): PASS rows,
  now with the best-practice sentence.
- **19 outcomes differ from gate 142**, which packets to separate agents
  answered. This run's judge is the server's, so most of them compare two
  judges. Round 3 p08 4.F is now FAIL, as its key (the tag cloud, S7).

**Is a move this branch's?** 12 outcomes differ between the branch and `main`.

- **4.F, the judge unsure of the page order** (round 1 p05, round 2 p01,
  round 3 p02, p04, p07). 4.D's and 4.F's questions share a request, and 4.D's
  now carry image E, so it could have been the branch. Three more runs of each
  page on each side (4.D, 4.E, 4.F): "preserves" in 7 of 15 on both sides;
  unsure 7 (branch) and 6 (`main`); "does not preserve" 1 and 2. 4.D's and
  4.E's outcomes were the same on both sides in every run. No effect seen;
  15 runs a side would not show a small one. The answers vary from run to run
  on `main` too: four of these pages got both a PASS and a FAIL or NEEDS
  REVIEW there.
- **Round 1 p04 4.F:** NASA's pop-up opens on one fresh load in ten (the page's
  own `randomChance` 0.1) and takes focus. Eleven menus are opened on a load
  each, so about 7 runs in 10 meet it at least once. It did in 3 of 4 runs here
  and 0 of 4 on `main`; once it was during the first Tab walk, before any code
  #223 changed. Round 1 p01 4.C moved the other way, by the same pop-up.
- **Round 2 p01:** 4.A ran out of its 300 s on `main`. 4.E: the walk misses one
  link on some runs (1 of 3 on each side when repeated).
- **Round 3 5.A and 5.B (p01, p03, p04):** the judge on whether a magnifier icon
  labels the search field. #223 changes no code or question of these tests.

Reports, recordings and the repeats stay local.
