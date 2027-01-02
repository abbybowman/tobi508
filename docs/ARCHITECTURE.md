# How TOBI is built

A map of the code for a first-time reader, and the rules for code that loads pages, shapes tool output or keeps time. The principles every change keeps are in [CONTRIBUTING.md](../CONTRIBUTING.md); what each test decides is in [specs/rules/](../specs/rules/).

## One call, end to end

1. **An MCP tool is called** (`tools/run_tt_tests.py`). Inputs are Pydantic
   models (`models.py`); the URL is checked against the allowlist
   (`policy.py`, `browser.NavigationGuard`) before anything loads.
2. **The page is recorded once** (`capture.py`) in a fresh Chrome context
   (`browser.py`). Every browser connection goes through a local proxy that
   refuses private and cloud-metadata addresses (`egress.py`). Every later
   step replays this recording, never the live page.
3. **Shared evidence is collected once:** the page's inventory (`count.py`),
   the keyboard walk, Tab and Shift+Tab (`walk.py`, `traverse.py`), menus and
   panels opened (`reveal.py`), a watch for motion and sound (`motion.py`;
   what it records is in `motion_models.py`),
   form fields (`forms.py`), labels through ANDI (`labels.py`, `andi.py`),
   and other pages of the same site (`site.py`).
4. **Each test's check decides** (`checks/t<id>.py`, one per Trusted Tester
   test, e.g. `checks/t4c.py` for 4.C No keyboard trap). It applies the rows
   of its rules spec, first match wins (`engine.py`). Outcome logic lives
   only here and in the spec.
5. **Open questions go to a judge** (`judgment.py`): the server's own pinned
   model (`apijudge.py`, prompt in `judge_prompt.md`) when one is configured,
   otherwise, or when that model cannot be reached, the calling agent through
   `tobi_answer_questions`. Answers are
   facts for a rule, never outcomes; the check decides again.
6. **The result is written** (`pipeline.py` orchestrates steps 2 to 6): a
   short tool result (one line per finding, the questions, pictures attached
   by `inline.py`), cut to fit the client by `result_view.py` and ending with
   the agent's next step and to-do list from `next_steps.py`; the full
   report as a `run://` resource (`resources/`); and a pre-SCRT file in
   DHS's report rows (`scrt.py`). A run longer than one call continues as a
   job (`jobs.py`).

## Where things live

| Area | Files |
| --- | --- |
| MCP surface | `app.py` (server), `tools/` (one file per tool), `resources/`, `prompts/`, `routes.py` (HTTP-only routes) |
| Command line | `cli.py` (`tobi508` starts the server; `tobi508 test <url>` runs the same pipeline with no agent; `tobi508 results`), `runview.py` (what to show a person about a run, apart from how it looks), `resultspage.py` (it as a local, read-only page in SCRT's style, an app of its own), `runmarkdown.py` (it as Markdown), `ask.py` (each open question in words for a person; a new or changed judge question needs its entry here changed too; its words are versioned with the spec, `specs/rules/asks.lock`), `person.py` (a result's wording for a person instead of an agent) |
| Inputs, outputs, settings | `models.py`, `config.py` |
| Browser and safety | `browser.py`, `policy.py`, `egress.py`, `capture.py`, `redact.py`, `access.py` (hosted sign-in) |
| Evidence collectors | `walk.py`, `traverse.py`, `observe.py`, `codesays.py` (what a control's own code says using it does, 9.C), `press.py` (one control on a load of its own, 9.C), `reveal.py`, `count.py`, `motion.py` (pass T, the watch; its page script in `motion_init.js`), `motion_models.py` (what pass T records), `motion_media.py` (sound and animated images decoded from the recording), `motion_pictures.py` (crops and states of moving regions), `mechanism.py`, `flash.py`, `flashcap.py`, `forms.py`, `cause.py` (who moved focus: the page by itself or the action; 5.D), `labels.py`, `andi.py`, `site.py`, `hidden.py`, `jslib.py` |
| Decisions | `checks/` (one module per test), `engine.py` (rule tables), `rules.py` (loads specs), `catalog.py` (the Trusted Tester text) |
| Judging | `judgment.py`, `apijudge.py`, `judge_prompt.md` |
| Output | `pipeline.py` (runs the tests), `result_view.py` (fits the tool result to the client's size limit), `next_steps.py` (the agent's next step, to-do list and follow-up calls), `scrt.py`, `compare.py`, `explain.py`, `inline.py`, `runlog.py`, `versions.py` |
| Runs and hosting | `jobs.py` (runs longer than one call; cancelling one), `admin.py` (the admin's `tobi508-admin` command and routes: list and cancel every caller's runs from inside the container), `progress.py` (its progress line in three parts: reading steps, then tests, done of total, then finishing), `pagecache.py` (other pages recorded once a session), `frozen.py` (recorded pages for evaluations), `livelog.py` and `livepage.py` (a demo log, off by default) |

Outside `src/tobi508/`: `specs/rules/` (one versioned rules spec per test,
citing the Trusted Tester PDF in `specs/sources/`), `tests/` (unit tests and
fixture pages, including vendored W3C ACT and Section 508 Baseline cases),
`evals/` (the judge eval, the agent eval and the scored rounds against a
certified tester's blind reports), `third_party/` (ANDI, jQuery and SCRT,
pinned by hash).

## Rules for the code

### Pages and URLs

- A page that is never tested (not allowed, cannot load, bad input) is a tool error (`ToolError`, isError), not a finding, and leaves no run folder.
- **Other pages of the same site** (`other_pages`; 9.A-9.C, 19.A) come only from the caller: allowlisted, on the tested page's host before and after redirects, each its own HAR. Never follow the tested page's links. A run of 9.A-9.C with neither `other_pages` nor `no_other_pages=true` is refused before anything loads, so the agent asks the user first (`tools/run_tt_tests._check_other_pages`).
- **Names for people.** Results, explanations and report reads give each test a `name` (`catalog.display_name`: "Keyboard access (WCAG 2.1.1 Keyboard; TT 4.A)"); agents are told to lead with it, not the ID.
- **Frozen pages** (`FROZEN_PAGES_DIR`, evals only) are a server setting, never a tool input. In "replay" mode every page a run loads comes from the folder, and a URL with no recording is a tool error, never fetched live. In "tested_frozen" mode (the agent eval) the tested page must come from the folder, and other pages of its host (other pages, 19.A's search) load live under the usual rules.
- Replays of pages with cross-site iframes run in full Chromium, never the headless shell (`docs/solutions/full-chromium-iframes.md`).
- How the browser is kept safe, and the six cases where page content may shape a request: [SECURITY-CONTROLS.md](SECURITY-CONTROLS.md).

### Tools and their output

- One tool per file in `tools/`, registered in `tools/__init__.py`. Tools are broad and outcome-based, not one per step:
  - `tobi_run_tt_tests`: run tests on a page.
  - `tobi_run_status`: wait for a run its call left running; with no `job_id`, list the work left across the session's runs; with `finish=true`, also make the follow-up calls the server may make itself.
  - `tobi_cancel_run`: stop one of the caller's own runs (queued or running), on the user's word or for a duplicate; nothing is kept. The server's admin cancels anyone's from inside the container (`admin.py`, `tobi508-admin`), never through MCP.
  - `tobi_answer_questions`: record the calling agent's answers to open questions, when the server has no judge model of its own or its judge could not be reached (`pipeline._judge_phase` leaves them open).
  - `tobi_explain`: a test's explanation, or a run's full findings, from `explain.py`, which the `explain` prompt shares (agents cannot call prompts and seldom read resources; results keep one line per finding). After a run it is brief by default: results, summaries and fix links first, up to 8 places that are not PASS (`Instance.outcome`) in plain words (`Instance.plain`, the check's own sentence, with how to reach it; no spec codes), the rest counted, and the summary without the sentences the places repeat; `detail="full"` adds every place as recorded, the TT text and the rule trail.
  - `tobi_read_report`: read an SCRT or pre-SCRT file and list what changed against another.
- Tool inputs are Pydantic-validated with precise descriptions. The implemented-test list in `tobi_run_tt_tests`' description and its default come from `checks.REGISTRY`; never hardcode them. A description says what the tool is for and what it returns; step-by-step instructions for the agent go in the result's `next_step` and to-do list.
- Planned (`docs/plans/2026-11-02-scrt-io.md`): `verify_fix` (an option on `tobi_run_tt_tests` that takes a saved report), merging a partial SCRT file, TT review and export, and fix advice for a read report (its own optional tool). Other guidance goes in resources or a prompt, not a tool.
- **Keep tool output small.**
  - The full report is a `run://` resource (`report_uri`), never inline.
  - Evidence several questions share goes once in `shared_inputs` (questions name their keys in `shared`); a question and rubric several questions share go once in `question_texts`.
  - A long summary or row list is shortened (the report keeps it whole).
  - Screenshots and files in a question are `run://` links, never run-folder paths. The pictures a result's open questions name are also attached to it, downscaled and capped (`inline.py`): without them an agent answered a visual question wrongly and sure.

### Hosting, time and concurrency

- Hosted deployment is the target; stdio is fine for now. Build nothing that only works locally: evidence must be reachable without the server's file paths, and run state is short-lived (results belong in the user's codebase: the client reads `pre_scrt_uri` and `report_uri` and saves both before `expires_at`). One exception: the command line (`tobi508 test`, `tobi508 results`) is for a person testing on their own computer. Keep what is local to it in `cli.py` and `resultspage.py` (the server, its key, the run folder's path). What to show about a run is in `runview.py` and `ask.py`, which a hosted page can use as they are once it can give them a run's files.
- One tool call returns within `CALL_WAIT_S` (default 45 s, under common MCP client timeouts and HTTP proxies). A run not done by then goes on as a job (`jobs.py`) and `tobi_run_status` waits for it again; each still-running result carries a progress line in three parts (reading the page, testing, finishing), done of total with a percentage that covers only the part it names (`progress.py`).
- By default a run is not held to a time limit (`NO_TIME_LIMIT_DEFAULT`): it tests the whole page and stops only at `MAX_RUN_S` (default 1800 s), because agents never put the `no_time_limit` choice to the user.
- A caller passing `no_time_limit=false` gets `RUN_LIMIT_S` (default 600 s), plus `OTHER_PAGE_S` (default 20 s) for each other page it names, plus `MOVING_ALLOWANCE_S` (default 45 s) once pass T finds content that keeps changing by itself. `no_time_limit=true` also lifts the media store's caps.
- Each test has its own time for collecting its evidence: its budget (`TEST_BUDGETS_S`, defaults in `config.TEST_BUDGETS_DEFAULT`) or `TEST_BUDGET_SHARE` (half) of what is left of the run, whichever is smaller. Past it the test is NEEDS REVIEW, not performed ("ran out of its time"), and the tests after it still run; `ctx.out_of_time()` stops work a little before, without calling it the run's limit. Tests run cheapest budget first, after the tests whose replays they read (`checks.base.AFTER`). Each report records every test's budget, time given, seconds taken and whether it ran out (`test_times`). Work that never yields (numpy counting) runs off the event loop (`asyncio.to_thread`), or a budget cannot stop it.
- **One load for what only reads.** Opening a page is the largest part of a run's time, so a read that changes nothing shares a load: what 4.A, 4.B and 4.C need of the page as loaded is taken on the walk's first load before any key (`count.read_as_loaded`), and 9.C's ANDI read, which changes the page, comes last on the site read's load (`t9c.andi_after`). Anything that clicks, types, focuses, hovers, marks the page or times it from its load opens its own.
- At most `MAX_CONCURRENT_RUNS` (default 2) runs use a browser at once; a queued run's limit starts when it starts.

## Adding a Trusted Tester test

Follow the steps at the top of
[`checks/base.py`](../src/tobi508/checks/base.py): research, a draft spec,
fixtures, the check, a judge eval, then version 1.0.0. The tools, the
report and the description need no changes: the new test is listed from
the registry.
