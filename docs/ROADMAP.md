# Roadmap

What is left to build, and the one place that says what is scheduled when.
A living list, not a log: delete an item once it is built, and put any
decision it needed into the spec, CLAUDE.md or `docs/solutions/` where it
belongs. Plans in `docs/plans/` hold the detail of an item; they do not
keep their own schedule.

## Where things stand (2026-11-17)

- **22 TT tests are built:** 2.A-2.D, 3.A, 4.A-4.F, 5.A-5.D, 5.F-5.H,
  9.A-9.C and 19.A. The [README](../README.md) has a status per test
  and the wrong outcomes known today; what each cannot do is in
  [KNOWN-LIMITS.md](KNOWN-LIMITS.md).
- **Direction** ([plan](plans/2026-11-07-server-judge-pivot.md)): the
  server judges, a person reviews, the client agent explains, as a
  hosted service on VAST. The server's judge answers every open
  question type in our runs: a type left off goes to the calling
  agent, which is less consistent, not to nobody.
- **On real pages** ([evals/README.md](../evals/README.md)), three
  sites, each scored against Abby's blind SCRT files:

  | Run | Decided of scored | Agree | PASS or DNA where the key fails | FAIL or DNA where it passes |
  | --- | --- | --- | --- | --- |
  | Round 3, blind (science.data.nasa.gov, 2026-11-16) | 149 of 220 | 118 | 3 | 28 |
  | Round 2's pages, rerun (svs.gsfc.nasa.gov, step 9b) | 134 of 220 | 122 | 0 | 12 |
  | Round 1's pages, rerun (www.nasa.gov, step 9b) | 76 of 153 | 74 | 0 | 2 |

  Rounds 1 and 2 were blind rounds earlier; a later run on a round's
  frozen pages is a development rerun and never replaces its blind
  score. On round 2's pages, decided cells went 68 (Nov 13) to 91 to
  134, with no unsafe error since Nov 13.
- **What round 3 showed** ([plan](plans/2026-11-16-after-round3.md)):
  its four application pages hold 41 of its 102 wrong or undecided
  cells (the tool read them before they had drawn themselves), and
  its three unsafe cells have two causes, both small to make safe
  (steps 21 and 22).
- **Hosting:** sign-in, run ownership and audit lines are built, and
  the built image passes a smoke test in CI behind a real Keycloak
  ([guide](how-to/deploy-on-vast.md)). On VAST (2026-11-17) the image
  runs in a dev environment and ran a live page there through Claude
  Code over an ssh tunnel; the dev URL's gateway is measured; sign-in
  there works (the smoke test passed, 2026-11-18). Without a gateway for the judge,
  a hosted server leaves open questions to the calling agent.
- Earlier steps and their notes: [archive](archive/).

## Now

**One numbering.** A step number in this file is the only name a piece of
work has; plans keep their own cause numbers inside themselves. A row
filed as a GitHub issue starts from the issue's own prompt and
[how-to/work-an-issue.md](how-to/work-an-issue.md); the other steps' prompts
are in [reviews/2026-11-11-code-review-fixing.md](reviews/2026-11-11-code-review-fixing.md).

- **The five rows filed as issues** (the first five of "Next" below):
  [#134](https://github.com/abbybowman/tobi508/issues/134) first; then [#135](https://github.com/abbybowman/tobi508/issues/135) and [#136](https://github.com/abbybowman/tobi508/issues/136) side by side; [#137](https://github.com/abbybowman/tobi508/issues/137) once [#135](https://github.com/abbybowman/tobi508/issues/135)'s 5.D change
  and [#134](https://github.com/abbybowman/tobi508/issues/134)'s step 35a are merged; [#138](https://github.com/abbybowman/tobi508/issues/138) once [#134](https://github.com/abbybowman/tobi508/issues/134)'s step 26 is merged.

## Next: after the demo

In this order. One thread at a time per row, so no two threads share a
test. Inside a row, a wrong outcome or a cell one step from unsafe
comes before turning NEEDS REVIEW into answers. A step marked
"approval" turns NEEDS REVIEW into an outcome and waits for Abby's yes
on the spec text; every row reruns its tests on all three sites'
frozen pages and shows Abby each moved cell. The first five rows are
GitHub issues, which hold their scope, cells and prompts. The detail of
steps 23 to 35 is in [the plan after round 3](plans/2026-11-16-after-round3.md);
of 14 to 20, in
[the plan after the code review](plans/2026-11-12-coverage-second-look-thin-agent.md)
and [the pivot plan](plans/2026-11-07-server-judge-pivot.md).

| Row | Steps | What |
| --- | --- | --- |
| Applications ([#134](https://github.com/abbybowman/tobi508/issues/134)) | 24, 25, 26, 35a, 35e | The app's own address change read as caused by focus (24); the freeze saves code loaded on use (25); every address serving one document (26, approval); controls with no form element (35a, approval); a press that navigates (35e, approval); the late-drawing guard. **Done:** built in [#143](https://github.com/abbybowman/tobi508/pull/143) (approved 2026-11-20); the code store's limits, the double read and the rerun on all three rounds ([gate 2026-11-20-134](../evals/judging/gate-2026-11-20-134/README.md): no PASS or DOES NOT APPLY where a key fails) in the second pull request |
| 4.A, 4.D, 4.F and 5.D on what opens ([#135](https://github.com/abbybowman/tobi508/issues/135)) | 27, then 15 | **27 done (2026-11-22, 4.D 1.11.0):** a change counts toward PASS only when confirmed both ways, against a before picture; otherwise J1 looks (the blog's "Image" links were the next link's ring). **15 for 4.D done (2026-11-23, 4.D 1.13.0;** 4.D 1.12.0 also fixed round 2's two 4.D false FAILs). **15 for 5.D done (2026-11-23, 5.D 1.13.0):** fields in opened content are filled; guard RC narrowed to `reveal-walk`. **15 for 4.A and 4.F done (2026-11-23, 4.A 1.21.0, 4.F 1.16.0):** opened content read from the shared walk with onward Tabs; a click-only menu executed first; a key that only scrolls has no effect; S6 where Tab reaches a menu late (option a). **H-08 done (2026-11-28; 4.A 1.22.0, 4.C 1.20.0, 4.D 1.14.0, 4.E 1.10.0, 4.F 1.17.0, 5.A-5.D):** a plain button that shows a form is found by guard CN's sweep and opened as a menu is. **Done 2026-11-28:** 4.F 1.18.0 (S7, a group of like items in no reading order: round 3's tag cloud); 4.A 1.22.0's J1 shows opened content open (judge eval runs 46-47); 4.C 1.21.0 and 4.E 1.11.0 count the onward Tabs. **Full rerun done (2026-11-29, [gate 2026-11-28-135h](../evals/judging/gate-2026-11-28-135h/README.md)):** no PASS where a key fails; its two new causes fixed (4.A 1.23.0, 4.F 1.19.0: a pop-up that takes over a walk; only what a trigger opened gives it candidates) |
| 4.A and 4.F ([#136](https://github.com/abbybowman/tobi508/issues/136)) | 28, 33, 32 | A hedged judge answer is "unsure" (28); 4.F's rubric, footer columns and dropdowns (33); 4.A's undecided signals (32, approval). **Built:** 28 (4.A 1.16.0, approved 2026-11-21: keys must do the click's, native controls a container listens round are executed, hedged alternatives are unsure); 33a, 33b (4.F 1.13.0); 33c (4.F 1.14.0, approved 2026-11-21); 32 (4.A 1.17.0, approved 2026-11-21, `HOVER_MAX` 160); after the rerun, a title that rewords the name is not essential (4.A 1.18.0) and a Tab loop's move back to its start is no order signal (4.F 1.15.0), Abby 2026-11-21; a scroll box inside a frame is placed on the page (4.F 1.15.1). A feed link's spelled-out title is not essential, and native radio groups are probed with the arrow keys (4.A 1.19.0, Abby 2026-11-22), also when a change makes the page leave (4.A 1.20.0). Round 2's home-page 4.A FAIL: the tool was right, the key's Pass a slip (Abby 2026-11-22, `round2/adjudications.json`) |
| Forms ([#137](https://github.com/abbybowman/tobi508/issues/137)) | 35b-d, 37, 29 (rest), 30 | The one-cell 5.B, 5.C and 5.D items (35b-d; 35b done, 5.D 1.15.0; 35c, 5.C 1.18.0; 35d, 5.A 1.18.0 and 5.B 1.16.0; 37 in 5.A 1.18.0 and 5.B 1.16.0; 29 and 30 in 5.A 1.18.0, 5.F 1.18.0, 5.G 1.13.0, 5.H 1.11.0; after the rerun, Abby 2026-11-29: a drop-down's prompt is unsure, 5.A 1.19.0, and a button that only shows and hides is not judged, 5.B 1.17.0); a frame's fields pictured in place (37); the search box in a panel (29, approval); forms with nothing to get wrong (30, approval); 5.D's wording after a retry (done, 5.D 1.15.0) |
| Site tests ([#138](https://github.com/abbybowman/tobi508/issues/138)) | 34, 19b | **Done** (rerun: `evals/judging/gate-2026-11-22-138/`). CILab's 19.A (done, 19.A 1.20.0: an alias by its document and drawn text; a row's items compared around the link); row W4 and the failed analytics script (done, 19.A 1.21.0: only a script that could draw the results; the search also by the menus' name, and the pages it lists checked); breadcrumbs a way of their own (done, 19.A 1.18.0); a results page reached with other search terms (done, 19.A 1.19.0); parts of a site: a microsite page is not compared with the main site's (done, 9.A 1.10.0, 9.B 1.10.0, 9.C 1.13.0); 9.B's navigation inside `main` (done, 9.B 1.11.0); reruns serving other pages from the freeze; 9.C pairs by function ([19b](https://github.com/abbybowman/tobi508/blob/f40981d/docs/archive/2026-11-17-roadmap-before-the-last-day.md#L316-L323); buttons and fields done, 9.C 1.14.0; links and icons moved to Later) |
| Browser upgrade, monthly ([#142](https://github.com/abbybowman/tobi508/issues/142)) | 45 | Move the Playwright pin to its latest release once a month (Dependabot opens the pull request), for Chrome's security fixes, as [upgrade-the-browser.md](how-to/upgrade-the-browser.md) says: read the release notes, bump, run the suite on both browsers and name each difference, rerun the three rounds and show Abby every moved cell; no upgrade merges with a new PASS where a key fails. **Last upgrade:** 1.63.0 (Chrome 153.0.8010.12) to 1.65.2 (Chrome 159.0.8154.6), #142, in progress. Also open: Chromium runs without its sandbox (#174) |
| 2.C clock check and CSS fades ([#171](https://github.com/abbybowman/tobi508/issues/171)) | 48 | Take the clock check's pictures with animations finished, as the other checks do; six svs cells NEEDS REVIEW to DOES NOT APPLY (approval) |
| Chromium's sandbox ([#174](https://github.com/abbybowman/tobi508/issues/174)) | 50 | Turn the sandbox on: testers' own machines first, then the container image, then VAST's pod profile if the image needs it; outcomes must not move |
| 9.C repeated link names ([#172](https://github.com/abbybowman/tobi508/issues/172)) | 49 | "Go to this page" on cards with their own destinations: consistent or different function? Abby's reading, then the rubric and the judge eval |
| The judge | 40 | For a question type that fails the gate, the judge's FAIL is shown as "likely fails, a person should confirm", never handed to the calling agent (a rule change; Abby's decision first) |
| Unsure says what would settle it | 42 | Every "unsure" judge answer says what would settle it (a picture the question lacks, a clause of the rubric, a value the input does not give), so each one is a to-do for the evidence, not a dead end. Why: in the 2026-11-19 compare the judge was unsure 69 times where the calling agent answered, and its reasons were mostly missing pictures (5.A, 5.B, 5.C, 4.F) or the page's markup against the picture (4.E); `docs/solutions/server-judge.md`, "Why the judge is unsure more often". A new field in the answer, no change to any outcome rule; run the judge eval (`evals/`) after the change, and compare the unsure answers' new field against the missing pictures |
| Coverage | 14, 14b, 14c | Every reading reports what it covered (14); a click past a trap's stops reach 4.D and 4.E (14b); 4.A, 4.B and 4.F past a forward trap (14c; an example, #142's rerun: on svs.gsfc.nasa.gov/5340 Tab forward cycles in the embedded app, so 4.A's J1 shows only those 27 of the walk's 59 steps and agents answer "no alternative"; 4.A and 4.C agree with the key's Fail there) |
| Meaning to the judge | 16 | 5.H's, 4.B's and 2.x's word lists become questions |
| Live status page | 41 | A read-only page on the server, open without sign-in, showing each run it holds as it goes (page, tests, progress) and, when done, its outcomes, with its pre-SCRT file opened in the viewer; a link to it in the tool's results. Runs the server still holds only; the lasting store is 17, and once it is built this page reads from it and grows into the results service's dashboard (step 46). Touches no test or spec, so it can run beside the rows above. Not the demo's live log (`/live`, #123: a token-gated log of every call's payload, off by default); build on its parts, under its own path (e.g. `/status`): the `Job.progress` hook, the text-only page under a strict CSP (`livepage.py`, `live/`), the outcome line, and its tests (POST refused, markup stays text, open while `/mcp` answers 401) |
| Hosting on VAST | 12b (rest) | Sign-in at the dev URL works (step 12b; the smoke test passed 2026-11-18). Left: the token's groups and audience, so a group can limit who signs in; a namespace and pod of TOBI's own from YAML for the cluster admins ([guide, sections 6a and 9](how-to/deploy-on-vast.md)); the Forgejo mirror that releases each image |
| The service | 17, 18 | The store, a thin MCP surface, one writer per run (17); a person's answer only from TOBI's own page (18). The store is redesigned around domains and pages for the results service (step 46) |
| The results service | 46 | TOBI tests public NASA pages from a queue on VAST (five tiers, from admin down to discovery by sitemap and DAP traffic), keeps each page's latest result, and shows it in a dashboard built on the pre-SCRT viewer, so site teams look up results without running their own. Template labels for 9.A-9.C, and the site pass in place of testing a batch. Prerequisites and open questions: [plan](plans/2026-11-30-results-service.md) |
| Measures | 10b, 11, 19 | Round 4, a blind round, when Abby keys one (10b); the second look's trial (11), then as a guard (19) |
| SCRT files | 20 | Review, merge, export ([plan](plans/2026-11-02-scrt-io.md)) |
| Changes the page makes on its own ([#167](https://github.com/abbybowman/tobi508/issues/167)) | 44 | 5.D blamed the search field for Artemis III's timed "Was this page helpful?" pop-up, which takes focus by itself (round 1 p06 in the #137 rerun; the site shows it on one load in ten). **Done for 5.D (2026-11-30, 5.D 1.16.0):** who made each `focus()` call is read (`cause.py`); a fill the page interrupts is done again on a fresh load (PASS when clean, M18 when interrupted again; Abby 2026-11-30); focus moved into a new layer by code that cannot be traced is M19; pass FO skips a menu walk a pop-up took over. The control replay was dropped (a 1-in-10 pop-up rarely shows in it). Left: 4.E's dialogs on focus could read `cause.py` too |
| Other pages after a run ([#154](https://github.com/abbybowman/tobi508/issues/154)) | 43 | `base_run_id`: run 9.A-9.C on a finished run's recording of the page and update its report and pre-SCRT file, so the agent can ask for other pages while the other tests run. Until then the agent asks first, and the server refuses 9.A-9.C with neither `other_pages` nor `no_other_pages=true` (2026-11-22, Abby) |

Also for a later watch on a paused clock (the plan's part J): 2.C and
2.D's remaining timers, and what starts after the 6.5 s watch.

## Decisions waiting for Abby

**Before the demo:**

- **VAST** (step 12b): sign-in at the dev URL works (2026-11-18; the
  smoke test passed there with one person). Next: the token's groups and
  audience, so a group can limit who signs in. Memory: a full run's
  programs take about 1 GB (cache aside), well within 4 GB; two runs at
  once not measured (the how-to, section 6b).
- **Publishing the repository.** GSA asks for a GitHub repository;
  SECURITY.md says NASA's release review comes first. Which comes
  first for the submission.
- **Windows headed Chrome** was last run on 2026-11-02: run it again
  before the scored run, or state the limit.
- **The status table's thresholds** (step 10d shows the counts first).

**After the demo:**

- **Round 3's questions** (top of
  [the plan](plans/2026-11-16-after-round3.md)): does native browser
  validation fail TT 5.F; three key cells (MySearchStory; the search
  page's 19.A, answered 2026-11-21: one page whatever its search
  terms; breadcrumbs as their own way in 19.A, answered and built in
  19.A 1.18.0).
- **The judge on types that fail the gate** (step 40). 4.B and 5.H
  meet both halves of the gate today; since 2026-11-18 the judge
  answers every type, so this decides how its FAILs on the others are
  shown.
- **Spec decisions left from the code review** (H-08, E-03, E-13,
  H-04, M-02, 4.F's "order does not matter"), the settle rule, 2.B's
  random content, a second browser, CLAUDE.md's lists, and
  SECURITY.md's two [TO CONFIRM] items: worded in
  [the archive](archive/2026-11-17-roadmap-before-the-last-day.md).

**Decided (Abby, 2026-11-17): VAST runs `:latest`** while TOBI is a
prototype, pulled at each restart, so it follows `main` (the guide,
section 9, "Updating"). A pinned, automatic update (a mirror of the
GitHub repository on VAST's Forgejo, recommended by the VAST admins,
whose workflow moves the deployment to each new build's commit tag;
the image is still built on GitHub, since VAST cannot build it) and
recording the image build in every report wait until after the demo.

**Decided (Abby, 2026-11-18): the server judge answers everything.**
With a gateway's URL and key set, the server's pinned model and prompt
answer every test's open questions (`JUDGE_BACKEND=auto`,
`JUDGE_TYPES=all`); without them, the calling agent does. The gate
(`evals/apijudge_gate.py`) was informative, not decisive, and a pinned
judge's answers, unsure ones included, are steadier than a calling
agent's, which were often not thorough. The gate keeps measuring it.
Step 40 (how a judge FAIL on a type that fails the gate is shown) is
still open: until it is decided, such a FAIL is an outcome like any
other.

**VAST hosting (2026-11-18):** the dev environment's URL is the
self-service host (20 GB, 4 GB of memory; a VAST admin), so TOBI is
hosted there, from Podman (the guide, section 6b); the YAML is for a
deployment beyond it. VAST's names are internal DNS only: Claude Code on
a NASA machine is the client, not claude.ai or Claude Desktop's cloud
connectors. VAST has no objection to the open status page (Abby).
The Keycloak client for the dev URL is minted; the admins recommend
VAST's `py_auth_boilerplate` as the reference for its sign-in, and later
a namespace and pod of TOBI's own from a Kubernetes file, and a mirror
on VAST's Forgejo whose workflows release each new image (the guide,
section 6a).

**Decided (Abby, 2026-11-17): the live status page is open.** The MCP
server keeps sign-in. A read-only page of what the server is running
and has just run (the URLs tested, progress, outcomes and the pre-SCRT
file in the viewer) may be read without it: the pages tested are
public, and VAST's domain is reachable only from NASA's network. It
starts, changes and answers nothing (step 41).

## Known limits, per test

Moved to [KNOWN-LIMITS.md](KNOWN-LIMITS.md) (2026-11-14).

## Later

- **9.C: links and icons in the pages' own content** that do the same
  thing under different names (left by #138's step 19b, which pairs
  buttons and fields; measured 2026-11-22: pairing content links by place
  gave 83 pairs on rounds 2 and 3, all different things). An icon pairs
  only once the ANDI read keeps the image's address.

- **The next tests: the visual-versus-code cluster** (10.x, 14.x, 15.A,
  18.A, 13.C; ANDI is the core evidence for most). Research, with two
  decisions to make in the specs (13.C: ANDI compares contrast after
  rounding, so 4.495 passes; 18.A: which windows, real browser zoom
  through our own extension, a second walk's time):
  [per test](research/2026-11-07-visual-cluster-per-test.md),
  [visual judgment](research/2026-11-07-visual-judgment-and-apijudge.md),
  [coverage map](research/2026-10-31-tt-coverage-map.md). Before 7.C and
  16.B, fix their `tt.json` steps from the printed pages (each repeats
  the previous test's "How to Test").
- **ANDI output beyond forms, and scanners.** Only ANDI's
  focusable-elements module runs today; contrast and image output are
  next (7.x, 13.C). axe-core or HTML_CodeSniffer, if used, are vendored
  with hashes and run on their own fresh load; a clean scan never means
  PASS ([solutions/andi-output.md](solutions/andi-output.md)).
- **Section 508 Baseline Alignment cases** for each new test: vendor with
  `tests/fixtures/baseline/sync_baseline.py` and load each in Chrome
  first.
- **Testing a batch of pages:** now the site pass of the results service
  (step 46, [plan](plans/2026-11-30-results-service.md)), where the batch
  is a domain. With it, 19.A can search more widely and deeply (a site
  map's sub-pages, more related pages, every page's previous and next)
  because what one page's check finds is reused for the others instead of
  loaded again (Abby, 2026-11-15).
- **A "test a page" prompt** for operators who are not Trusted Testers.
- **The local runner** (part J; the pivot plan's decision 6): the
  browser on the user's machine for pages that are not public, the
  judge and the store on the host.
- **One watch on a paused clock** for 2.A-2.D and 3.A (part J), in
  place of 6.5 real seconds and two more loads.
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
