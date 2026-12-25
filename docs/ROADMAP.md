# Roadmap

The order of the work: one line per item. It is not where the detail
lives. An item filed as a GitHub issue keeps its scope, cells, decisions
and progress in the issue; its row here is only its step, a few words and
the link, and the row is deleted when the issue closes. An item with no
issue says what it is in a sentence or two and links its plan, if it has
one. A decision goes into the spec, `AGENTS.md` or `docs/solutions/`,
not here. A plan in `docs/plans/` that is built is deleted (git keeps
it); point what cited it at what is current.

## Where things stand

- **22 TT tests are built:** 2.A-2.D, 3.A, 4.A-4.F, 5.A-5.D, 5.F-5.H,
  9.A-9.C and 19.A. Status per test and the known wrong outcomes:
  [README](../README.md); what each cannot do:
  [KNOWN-LIMITS.md](KNOWN-LIMITS.md); every scored run on real pages:
  [evals/README.md](../evals/README.md).
- **Direction** ([plan](plans/2026-11-07-server-judge-pivot.md)): the
  server judges, a person reviews, the client agent explains, as a
  hosted service on VAST ([guide](how-to/deploy-on-vast.md)).

## Next

In this order. One thread at a time per row, so no two threads share a
test. **One numbering:** the step number is the only name a piece of work
has. A row filed as an issue is worked as
[how-to/work-an-issue.md](how-to/work-an-issue.md) says.

| Step | Item | Detail |
| --- | --- | --- |
| 15 | 4.A, 4.D, 4.F and 5.D on what opens | [#135](https://github.com/abbybowman/tobi508/issues/135) (built; left: close it) |
| 29-37 | Forms | [#137](https://github.com/abbybowman/tobi508/issues/137) (built; left: Abby's NVDA check of round 1's `?search=artemis` filters, 5.C) |
| 45 | Browser upgrade, monthly | [#142](https://github.com/abbybowman/tobi508/issues/142), [upgrade-the-browser.md](how-to/upgrade-the-browser.md) |
| 48 | 2.C's clock check and CSS fades | [#171](https://github.com/abbybowman/tobi508/issues/171) |
| 50 | Chromium's sandbox | [#174](https://github.com/abbybowman/tobi508/issues/174) |
| 49 | 9.C repeated link names | [#172](https://github.com/abbybowman/tobi508/issues/172) |
| 51 | Tests and runs under load | [#151](https://github.com/abbybowman/tobi508/issues/151) |
| 40 | The judge on types that fail the gate | A judge FAIL on such a type is shown as "likely fails, a person should confirm", never handed to the calling agent. A rule change: Abby's decision first |
| 42 | Unsure says what would settle it | Every "unsure" judge answer names what would settle it (a missing picture, a rubric clause, a value), so it is a to-do for the evidence. A new answer field, no outcome rule; then the judge eval ([server-judge.md](solutions/server-judge.md), "Why the judge is unsure more often") |
| 14, 14b, 14c | Coverage | Every reading reports what it covered (14); a click past a trap's stops reaches 4.D and 4.E (14b); 4.A, 4.B and 4.F past a forward trap (14c; e.g. svs 5340, where Tab cycles in the embedded app). [Plan](plans/2026-11-12-coverage-second-look-thin-agent.md), part C |
| 16 | Meaning to the judge | 5.H's, 4.B's, 2.B's and 2.C's word lists become questions. [Plan](plans/2026-11-12-coverage-second-look-thin-agent.md), part E |
| 41 | Live status page | A read-only `/status` page, open without sign-in (Abby, 2026-11-17), showing each run the server holds as it goes and, when done, its outcomes and pre-SCRT file in the viewer. Build on the `/live` page's parts (`livepage.py`, strict CSP, `Job.progress`); grows into step 46's dashboard |
| 12b | Hosting on VAST, the rest | The token's groups and audience, so a group can limit who signs in; TOBI's own namespace and pod; the Forgejo mirror that releases each image ([guide](how-to/deploy-on-vast.md), sections 6a and 9) |
| 17, 18 | The service | The store, a thin MCP surface, one writer per run (17); a person's answer only from TOBI's own page (18). [Plan](plans/2026-11-12-coverage-second-look-thin-agent.md), parts G and H; redesigned for step 46 |
| 46 | The results service | A queue, a store and a dashboard on VAST for public NASA pages. [Plan](plans/2026-11-30-results-service.md) |
| 10b, 11, 19 | Measures | Round 4, a blind round, when Abby keys one (10b); the second look's trial (11), then as a guard (19; [plan](plans/2026-11-12-coverage-second-look-thin-agent.md), part F) |
| 20 | SCRT files | Review, merge, export ([plan](plans/2026-11-02-scrt-io.md), phases 2 and 3) |
| 43 | Other pages after a run | [#154](https://github.com/abbybowman/tobi508/issues/154) |

## Decisions waiting for Abby

- **Publishing the repository.** GSA asks for a GitHub repository;
  [SECURITY-CONTROLS.md](SECURITY-CONTROLS.md) says NASA's release review comes first.
- **The status table's thresholds** (step 10d shows the counts first).
- **Windows headed Chrome**, last run 2026-11-02: run it again, or state
  the limit.
- **Round 2's 4.D on svs 5340's OVERVIEW tab:** the tool FAILs it (no
  change with focus, identical pictures), the key passes it. Unconfirmed
  since round 2; if Abby's retest confirms, it goes in
  `round2/adjudications.json`.
- **Spec decisions left from the code review** (E-03, E-13, H-04, M-02,
  4.F's "order does not matter"), the settle rule, 2.B's random content,
  a second browser and AGENTS.md's lists: worded in
  [the archive](archive/2026-11-17-roadmap-before-the-last-day.md).
- **The two [TO CONFIRM] items:** the route for reporting a
  vulnerability (`SECURITY.md`: NASA's disclosure policy, or a named
  contact) and whether `runs/` needs an access rule
  ([SECURITY-CONTROLS.md](SECURITY-CONTROLS.md)).

## Later

- **9.C: links and icons in the pages' own content** that do the same
  thing under different names (pairing content links by place gave 83
  pairs on rounds 2 and 3, all different things, 2026-11-22). An icon
  pairs only once the ANDI read keeps the image's address.
- **4.E's dialogs on focus could read `cause.py`** (who moved focus; 5.D
  1.16.0, #167).
- **A list of the rules' judgment calls:** the calls the specs make where
  another Trusted Tester might reasonably differ, with the posture behind
  them, so an agency can fork the specs and change them (Abby, round 2).
- **The next tests: the visual-versus-code cluster** (10.x, 14.x, 15.A,
  18.A, 13.C; ANDI is the core evidence for most). Two decisions to make
  in the specs (13.C: ANDI compares contrast after rounding, so 4.495
  passes; 18.A: which windows, real browser zoom through our own
  extension, a second walk's time):
  [per test](research/2026-11-07-visual-cluster-per-test.md),
  [visual judgment](research/2026-11-07-visual-judgment-and-apijudge.md),
  [coverage map](research/2026-10-31-tt-coverage-map.md). Before 7.C and
  16.B, fix their `tt.json` steps from the printed pages (each repeats
  the previous test's "How to Test").
- **ANDI output beyond forms, and scanners.** Contrast and image output
  next (7.x, 13.C); axe-core or HTML_CodeSniffer, if used, vendored with
  hashes and run on their own fresh load; a clean scan never means PASS
  ([solutions/andi-output.md](solutions/andi-output.md)).
- **Section 508 Baseline Alignment cases** for each new test: vendor with
  `tests/fixtures/baseline/sync_baseline.py` and load each in Chrome
  first.
- **Testing a batch of pages:** the site pass of the results service
  (step 46), where the batch is a domain; with it 19.A can search wider
  and deeper, reusing what one page's check found (Abby, 2026-11-15).
- **A "test a page" prompt** for operators who are not Trusted Testers.
- **The local runner** (the pivot plan's decision 6): the browser on the
  user's machine for pages that are not public, the judge and the store
  on the host.
- **One watch on a paused clock** for 2.A-2.D and 3.A, in place of 6.5
  real seconds and two more loads; with it, 2.C's and 2.D's remaining
  timers and what starts after the watch
  ([plan](plans/2026-11-12-coverage-second-look-thin-agent.md), part J).
- **Deployment:** network-level egress rules behind the egress proxy;
  browser calls with no time limit of their own (headed runs stalled
  when the screen locked); two egress tests that installed Chrome on
  Windows never exercises
  ([solutions/windows-chrome-results.md](solutions/windows-chrome-results.md)).
- **Only if time matters again:** more shared replays (4.C's widget check
  with 4.D's pass W; 4.C reading 4.F's pass R; 5.D and 5.F both filling
  fields); merging fixture pages (a merged page keeps every FAIL tied to
  its own instance and row).

## Dropped

- A separate results service and dashboard on Databricks (2026-11-11:
  the store on VAST replaces it).
- OpenACR export (2026-11-11: ACRs are product level, not page level).
- The agent eval's wording judge, seeded faults, GPT, Gemini and Ask Sage
  routes and DHS training pages (2026-11-11: the server is the judge).
