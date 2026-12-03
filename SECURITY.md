# Security Policy

tobi508 is an MCP server that drives a real Chrome browser to web pages
an agent names, records them, and tests the recordings against parts of the
DHS Trusted Tester 5.1.3 process. That makes two things its main risks: the
pages it visits (where the browser may go, and what their content may try to
make an agent do) and what it keeps (recordings, screenshots, reports).

> **Draft for review (2026-11-05).** Replaces the GSA starter template's
> policy. Items marked **[TO CONFIRM]** need a decision before this is final.

## Reporting a vulnerability

**[TO CONFIRM: the reporting route.]** The template pointed to GSA's
Vulnerability Disclosure Policy, which covers software GSA develops. This
project is developed at NASA for the GSA MCP hackathon, so it should
probably point to NASA's policy, or to a named project contact until it is
released.

Please do not open a public issue for a vulnerability. Include the version
(commit), how you ran the server (stdio or HTTP, operating system, browser),
and the steps to reproduce.

When testing, avoid privacy violations, disruption of production systems
and destruction or manipulation of data; use an exploit only as far as
needed to confirm a vulnerability; and keep the details confidential until
the vulnerability is fixed. Point the server only at pages you are allowed
to test: it loads real agency sites.

## Supported versions

Pre-release. Only `main` is supported; there are no tagged releases yet.

## Status: local use; hosted sign-in verified on a VAST dev environment, not yet deployed for others

The server runs on the user's own machine, over stdio by default. Without
sign-in its HTTP transport listens on loopback only (127.0.0.1 or ::1; any
other host is refused at start) and checks the Host and Origin headers on
every request. Hosted sign-in exists (`AUTH=oidc`: an OIDC proxy, a group
gate, runs private to the person who made them, audit lines) and is tested
against a stand-in provider and, on every image build, by a sign-in
through a real Keycloak behind TLS (`scripts/smoke_hosted.py`). On
2026-11-18 it signed in through VAST's Keycloak and NASA's sign-in at a
VAST dev environment, with Claude Code and the smoke test (one person;
the second-person check runs in CI). Do not host the server for others
until the items under "Before a hosted deployment" are done.

## What the server does to stay safe

**Where the browser may go**
- **Navigation allowlist** (default `.gov` and `.mil`), enforced on every
  top-level navigation and every redirect hop. `file://` only with
  `DEV_MODE=true`.
- **Connection-time address checks** (`egress.py`). Chrome's only route out
  is a local proxy that resolves each host once, refuses the connection if
  any answer is not a public unicast address (internal hosts, cloud metadata
  services, loopback) or the port is not 80 or 443, and connects to the
  address it checked. A second DNS answer (rebinding) is never used. TLS
  stays end to end. If the proxy is down, nothing gets through.
- **The caller chooses the pages, never the page.** Other pages of the same
  site come only from the caller and must be on the tested page's host,
  before and after redirects. No other URL found on a page is visited.
  The approved exceptions, each with its limits in `CLAUDE.md` (principle
  5): 19.A may run the site's own search at most twice (a GET form on the
  same host, allowlisted, every hop checked; the second term is the page's
  heading in quotation marks or, since 1.21.0, the name the site's menus
  give the page), load at most 10 suggested pages (its site map, parent,
  child, previous and next, related and home pages), at most 5 pages the
  search's results list (1.21.0, #138, 2026-11-22: the one case where the
  search's results choose pages to load), and at most 3 suspected aliases,
  each on the tested page's host before and after redirects, allowlisted,
  its own HAR, never following their links; a key combination that page text names as a way to
  stop moving content or audio may be pressed once on a replay; and the
  recorder saves scripts that recorded scripts name (same host as the
  script, allowlisted, at most 300 files, 10 MB each and 24 MB in all, 5
  levels deep, 40 s; raised from 150 files, 3 MB, 12 MB and 3 levels on
  2026-11-20, #134 step 25: round 3's community pages load a 6.9 MB and a
  5.6 MB file when used, about 163 files in all, 4 levels deep).
- **An identical document is the tested page again only at its own
  address** (host and path, apart from the query string; #134 step 26,
  2026-11-20). An application can send one document for every address, so
  19.A no longer takes a suspected alias (`index.html`, `www.`) as the
  tested page on its document alone, and 9.A to 9.C and 19.A compare pages
  at different paths. This narrows what counts as a match; it opens no
  request. Since 19.A 1.20.0 (#138, 2026-11-22) an alias with the tested
  page's document is the tested page when its page as drawn also shares at
  least 90% of its text; the alias, already loaded under the alias rules,
  is read once more from its own recording for that text, and its links
  are still not read. No new request.
- **Tests run on a recording.** Each page is recorded once (HAR) and tested
  from the replay, so the tests' key presses and form entries never reach
  the live site. 5.F–5.H submit forms with wrong values only into the
  replay.
- **ANDI is served from the repository.** It is never loaded from ssa.gov;
  other www.ssa.gov requests are aborted. The page's
  Content-Security-Policy is bypassed in the test browser so that ANDI's
  injected script runs (`BYPASS_CSP`, on by default; the report records
  it). The browser only ever shows the recording.

**Page content is untrusted**
- Text from tested pages (DOM, accessible names, URLs, titles, screenshots,
  recordings) may contain instructions aimed at the agent reading the
  results. Tool descriptions and results mark page-derived evidence as
  untrusted, and page content never chooses a URL to visit, a tool to call
  or an outcome. The one exception: a key combination a page names as the
  way to stop moving content or audio may be pressed once, in a fresh
  replay, to confirm what an open question found (modifiers plus one key,
  never a key the browser itself uses).
- The test fixtures include pages with planted instructions to check this.

**What it keeps and what it says**
- **Errors and logs are redacted** (`redact.py`): tool errors, the result's
  `errors` and the run log keep a URL's scheme, host, port and path only (no
  query string, fragment or credentials), one line per error, no stack
  traces, request headers or page text. The web server's access log keeps
  each request's path and status without its query string, where the
  sign-in callback carries a one-time code. `tests/test_leakage.py` seeds
  secrets and checks they do not appear.
- **Run folders** (`runs/<run_id>/`) hold the report, recordings and
  screenshots of the tested pages, including the full tested URL. They are
  deleted after `RUN_TTL_HOURS` (default 24). Evidence is served only as
  `run://` resources with validated run IDs, never as file paths. Test only
  pages whose content you may store; a recording of a signed-in page can
  hold personal data. **[TO CONFIRM: whether runs/ needs an access or
  retention rule beyond the 24 h deletion on NASA machines.]**
- **The demo's live log is the exception, off by default** (`livelog.py`,
  `LIVE_LOG`). When on, `/live` shows every caller's MCP calls with their
  full arguments and responses (page text, pictures, answers) and each
  run's steps, from memory, to whoever holds `LIVE_LOG_TOKEN`. It is a plain
  HTTP route, not behind sign-in (as `/health` is); without the setting and
  the token every `/live` path answers 404, and only GET is answered. The
  token travels in the address's fragment and a header, never a query
  string. Values are shown as text under a strict Content-Security-Policy
  (`tests/test_livelog.py`, `tests/test_access_signin.py`). Turn it on for a
  demo, then off.
- **The admin routes** (`admin.py`, 2026-11-20): `GET /admin/jobs`
  and `POST /admin/jobs/{job_id}/cancel` let the person running the server
  list and cancel every caller's runs with `tobi508-admin`, from inside the
  server's container (`podman exec`, `kubectl exec`). They answer only a
  request with the token the server writes at each start to
  `ADMIN_TOKEN_FILE` (the container's temp directory, mode 600, replaced
  on restart) and with no proxy header (a request through the gateway or
  ingress always has one); anything else is 404. The command calls the
  server on loopback and ignores HTTP proxy settings. A listing shows each
  run's address without its query string, the signed-in subject who
  started it and its progress line, never page content; each cancel writes
  an audit line (`admin.cancel`). A caller's own `tobi_cancel_run` reaches
  only their runs, as `tobi_run_status` does (`tests/test_cancel.py`).
- **The viewer** (`GET /viewer`) is open without sign-in, as `/health` is.
  It is a static page that holds no data: the person picks a saved file and
  it is read in their own browser. Its Content-Security-Policy (in the file
  and as a header, with `frame-ancestors 'none'`) blocks every request,
  so it cannot reach `/mcp`, `/live` or anywhere else
  (`tests/test_prescrt_viewer.py`).
- **No secrets in the repository.** Keys (for example the agent eval's
  model API keys) go in environment variables or `.env`, which git ignores.

**Supply chain**
- Python dependencies are locked in `uv.lock`; Playwright is pinned
  exactly. ANDI and jQuery are vendored with SHA-256 hashes in
  `third_party/PROVENANCE.json`, checked by the test suite. The agent eval's
  Node tools are pinned with a lockfile.
- The container image runs as an unprivileged user.

## Before a hosted deployment

Hosting is the target (see `docs/plans/2026-11-07-server-judge-pivot.md`).
Sign-in and per-user separation of runs are built
(`docs/plans/2026-11-06-hosted-auth.md`). Not done yet:
- a group (`REQUIRED_GROUPS`) so that only TOBI's users can sign in: in
  VAST's shared realm, without one, any VAST user can;
- network-level egress rules on the host, as a second layer behind the
  proxy;
- a retention rule for stored runs, and a store that outlives a restart;
- a person's answer accepted only from TOBI's own signed-in page (the page
  is not built; since 2026-11-12, code review A-05, every answer sent
  through MCP is recorded as the calling agent's, never a person's);
- NASA's security review and ATO for the hosting environment;
- NASA's software release review before the code is published.

## Known gaps

- **Chromium runs without its own sandbox, everywhere** (found
  2026-11-30, #142). TOBI never passes `--no-sandbox` itself, but
  Playwright adds it to every Chromium launch unless the launch sets
  `chromium_sandbox=True`, and `browser.launch_browser` does not. The
  check in Playwright's driver is `if (options.chromiumSandbox !== true)
  chromeArguments.push("--no-sandbox")`, with no test of the user, the
  operating system or the channel (read in 1.63.0 and 1.65.2). So the
  headless shell, full Chromium and a tester's installed Chrome
  (`BROWSER_CHANNEL=chrome`, Windows included) all run with it. Without
  the sandbox, a bug in Chromium's renderer that a page exploits runs
  with the server's own rights (its run folders, its environment's
  secrets, the egress proxy's port) instead of inside a locked-down
  process. What keeps the risk down today: the browser only shows
  recordings and allowlisted `.gov` and `.mil` pages, the egress proxy
  checks every connection, and the image runs as uid 1000 with every
  capability dropped. Where it runs:
  - *A Claude Code cloud container*: as root (uid 0). Verified
    (2026-11-30, a script that launches each browser and reads `ps`): the
    browser and its renderers carry `--no-sandbox`, and a launch with
    `chromium_sandbox=True` fails at once, since Chromium refuses its
    sandbox as root.
  - *The image* (`Dockerfile`, uid 1000) *and VAST*
    (`deploy/vast/tobi508.yaml`: `runAsNonRoot`, uid 1000,
    `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false`,
    all capabilities dropped): `--no-sandbox` on every launch, from the
    driver code above (verified by reading it; not run in the image,
    which needs a Docker daemon this container lacks). Assumed, not
    checked: that turning the sandbox on there fails too, because the
    runtime's default seccomp profile refuses the user namespaces
    Chromium's sandbox needs, and `no_new_privs` stops the setuid helper.
  - *A tester's own machine* (Windows, installed Chrome): `--no-sandbox`
    from the same code. Assumed: the sandbox would start there with no
    other change, since Chrome on Windows sandboxes without special
    rights.
  Not changed: turning it on is a launch-flag change, and in the image it
  may need a seccomp profile on VAST. Tracked in #174 (testers' machines first, then the image, then VAST if needed).
- In headed Chrome 156 on Windows, two egress tests do not exercise the
  guard (Chrome never sends the requests they check). Nothing leaked, and
  the default headless run exercises it (`docs/ROADMAP.md`).
- Some browser calls have no time limit; a headed run on a locked screen
  can stall. Hosted runs are headless.

## Changing a security control

Do not weaken the allowlist, the egress proxy, the redaction or the
untrusted-content rules to make a test pass. A change to any of them is
recorded in this file in the same commit.
