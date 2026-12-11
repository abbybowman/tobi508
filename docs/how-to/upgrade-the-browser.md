# How to upgrade the browser (Playwright and its Chromium)

TOBI drives the Chromium build that its exact Playwright pin ships. A new
Playwright release brings a new Chromium, and with it Chrome's security
fixes, so the pin moves once a month (the roadmap's "Browser upgrade"
row), not once a year. Dependabot opens the pull request each month
(`.github/dependabot.yml`, Playwright only, labelled "browser upgrade");
its CI runs the suite and builds the image, and the steps below finish it. Each upgrade is one issue, one branch and one
draft pull request. The first one, 1.63.0 to 1.65.2 (Chrome 153 to 159),
is [#142](https://github.com/abbybowman/tobi508/issues/142).

A different browser can move an outcome, never on purpose. The point of
the steps below is that every moved outcome is seen, explained and
approved before it ships.

## 1. Find the release and read its notes

- The latest release: `curl -s https://pypi.org/pypi/playwright/json`
  (`info.version`). Take the newest patch release (1.65.2, not 1.65.0:
  the patch moved Chromium from 158 to 159).
- Read every release note between the pin and it:
  [playwright.dev/python/docs/release-notes](https://playwright.dev/python/docs/release-notes)
  has the minor releases; the
  [GitHub releases](https://github.com/microsoft/playwright-python/releases)
  also have the patches and their browser rolls. Write down each breaking
  or behavior change that touches what TOBI uses: `route_from_har` and
  HAR recording, frames, CDP sessions, the keyboard, screenshots,
  visibility and inert elements (the walk and 4.A), accessible names,
  the proxy option (the egress proxy), launch arguments and the sandbox,
  the headless shell and full Chromium, Chrome for Testing, Linux
  support for Debian bookworm (the image's base).
- Write the browser version the notes give, then check it (step 3): the
  notes have been wrong or silent before.

## 2. Bump

On a new branch from `main`:

```bash
sed -i 's/"playwright==OLD"/"playwright==NEW"/' pyproject.toml
uv lock --upgrade-package playwright
uv sync --group dev
```

That is all that names a version. The `Dockerfile` and both CI workflows
(`ci.yml`, `time-budget.yml`) run `uv run playwright install --with-deps
chromium`, so they install the browser the locked package names; check
that this is still so (`grep -rn "playwright install" Dockerfile
.github`). Read the CI image build too: a new driver can need a system
library the slim Debian base lacks (1.65.2's Node.js needed `libatomic1`,
now installed in the `Dockerfile`; the suite on Ubuntu did not show it). `tests/test_tools.py` reads the pin from `pyproject.toml`, so
no test names a version either.

## 3. Install the new browser where the tests will find it

```bash
uv run playwright install chromium chromium-headless-shell
```

**In a Claude Code cloud container** the preinstalled browser is not
Playwright's own build: in November 2026 its `chromium-1243` folder (the
name 1.63.0 looks for) held Chrome 157, then 158 (#142). Install each
Playwright's browser into a scratch folder and point every command at it:

```bash
PLAYWRIGHT_BROWSERS_PATH=<scratch>/pw-NEW uv run playwright install chromium chromium-headless-shell
PLAYWRIGHT_BROWSERS_PATH=<scratch>/pw-NEW uv run pytest ...
```

Check the version you got: a run's `report.json` records it
(`versions.browser`), or launch it once and print `browser.version`
for both the headless shell and `channel="chromium"`.

## 4. Run the suite on both browsers

Run the full suite on the old pin (a `git worktree` of `main` with its
own `uv sync`, and the old Playwright's browser in its own scratch
folder) and on the new one, one at a time (two suites at once overload
4 CPUs and make load-sensitive tests flaky), one line per test in a log
(`CONTRIBUTING.md`, "Tests"). Run the V-checks (`tests/browser/`) with them; they
are in the suite. For every test that differs, say which it is:

- **The browser changed** (a fact): the test asserted what one Chrome
  does. Record the new fact where the test says it, naming the browser
  versions (4.C's f10 is the pattern: it names the order it expects per
  Chrome version and asserts the rule 4.C relies on on both), and add it
  to `specs/rules/_browser-checks.md` if a rule depends on it.
- **The tool broke** (a bug): fix it, with a test that fails before.

Rerun any failure alone before believing it (`-n0 -k <name>`).

## 5. Compare outcomes, not only tests

Rerun every built test on all three rounds' frozen pages on the new
browser and on the old pin, the same way
(`docs/how-to/work-an-issue.md`, "The rerun, at the end": ask a maintainer for
the archives and check their hashes). Judge off: the open questions go to
fresh Sonnet agents that see only their packet folder, as #137's rerun
did, so a moved cell is the browser's and not the judge's. Keep the
results local, not committed; summarize them in the pull request.

Run it as small restartable units, one round and one browser per command
(`judging.py scan` on a scratch round folder skips finished pages), and
keep apply (which can replay pages) apart from scans, so no two browsers
share the machine. Copy each packet to a neutral folder name before an
agent sees it, so the agent cannot tell which browser it came from.

Then sort the moved cells by cause, because answers vary more than
browsers do:

1. Compare rules-only outcomes (each run's `report.json` before any
   answer). Only these can be the browser.
2. Run each cell that moved there 3 times on each browser, only its tests
   (`run_tt_tests` with those tests). Same answer every time on each side
   and different between them: the browser. Different answers on one
   side: timing, not the upgrade.
3. Every other moved cell moved only through the answers: two agents on
   the same questions. Check that both sides asked the same questions.

Show a maintainer every cell that moved, beside the key and its comment: old
outcome, new outcome, the rows that decided it, and which of the three
causes it is. **No upgrade merges with a new PASS where a key fails.**

## 6. Record

In the same pull request:

- the upgrade's issue: any browser fact that changed, with both
  versions (and `docs/solutions/browser-specific-results.md` only where
  a fact there is now wrong);
- `specs/rules/_browser-checks.md`: a V-check that now reads differently;
- `docs/SECURITY-CONTROLS.md`: anything about the launch or sandbox that changed;
- the "last upgrade" date and versions, in the upgrade's issue.

Every report already records Playwright and the browser version
(`versions.playwright`, `versions.browser`), so results from two
browsers are never mixed up.

## The first upgrade, measured (1.63.0 to 1.65.2, 2026-11-30, #142)

- Release notes 1.64.0 to 1.65.2: hidden iframes' elements count as
  hidden (1.64.0); actions wait for an element to be not inert, proxy
  credentials answer only the proxy, unrendered text leaves accessible
  names, `cdp_session.send()` takes a timeout (1.65.0); Chromium 159 in
  1.65.2. Nothing on HAR replay, the keyboard, screenshots, the headless
  shell or the sandbox. TOBI uses `is_visible` twice (an iframe element,
  4.A; a moving region in a frame) and one `.click()` (19.A, after Enter),
  and passes the proxy without credentials.
- Full suite, `-n 6`, 4 CPUs, one browser at a time: Chrome 153 1760
  passed, 1 failed; Chrome 159 1760 passed, 1 failed. Each failure was a
  different test (a grid cell on 153; 3.A f08 on 159, DOES NOT APPLY for
  NOT TESTED), and each passed alone, and under load 16 times on both
  browsers: load, not the browser. ACT and DHS agreement identical.
  The 15 V-check tests in `tests/browser/` passed on both.
- One browser fact moved: 4.C f10, where Tab starts after a modal dialog
  closes (Chrome 157). The test now names the order per version and
  asserts M3's rule on every version (V16 in `_browser-checks.md`).
- The rerun, 31 pages on each browser, judge off: no cell on either
  browser is a PASS or DOES NOT APPLY where a key fails. Rules-only, 10
  cells moved; the repeats show 8 are the browser, all to NEEDS REVIEW
  (2.C and 2.D on three svs pages; 2.B and 3.A on nasa.gov/careers), and
  2 timing. 8 more moved only through the answers. The details:
  `docs/solutions/browser-specific-results.md`.
- Cost: about 6 hours of scans (10 minutes a page), 132 packet agents at
  roughly 100k Sonnet tokens each (13M in all), which hit a 5-hour usage
  limit once. The rules-only comparison alone costs no tokens and shows
  every browser move; a cheaper upgrade could run the packets only for
  pages whose rules-only outcomes or questions differ.

## Who approves

A maintainer, on the pull request, who sees the release notes' list, the suite on
both browsers with each difference named, and every moved cell. A moved
cell that removes a FAIL a key confirms, or turns a NEEDS REVIEW into a
PASS, needs the maintainer's yes on that cell (`CONTRIBUTING.md`, "Rules for every change").
