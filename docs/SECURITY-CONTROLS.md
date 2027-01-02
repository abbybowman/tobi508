# Security controls

How tobi508 keeps the browser, the pages it visits and what it stores
safe: the controls, what hosting for others still needs, and the known
gaps. How to report a vulnerability is in [SECURITY.md](../SECURITY.md).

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
  Page content shapes a request only in the six cases listed under
  "Page content may shape a request only in these six cases" below.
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
  it). Any other change to how the browser treats a page's
  Content-Security-Policy needs a maintainer's approval. The browser only
  ever shows the recording.

**Page content is untrusted**
- Text from tested pages (DOM, accessible names, URLs, titles, screenshots,
  recordings) may contain instructions aimed at the agent reading the
  results. Tool descriptions and results mark page-derived evidence as
  untrusted, and page content never chooses a URL to visit, a tool to call
  or an outcome, except in the six cases below.
- `tobi508 test` prints names and quotes from the page to a terminal. It
  removes control and direction-changing characters first
  (`person.printable`), so a page cannot move the cursor, hide a line or
  reorder text (`tests/test_cli.py`). The command uses the same allowlist,
  egress proxy and recording as the tool.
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
- **The results page** (`tobi508 results`, `resultspage.py`, 2026-12-31)
  is a read-only app of its own, never a route of the MCP server. It
  listens on 127.0.0.1 only, refuses a Host header that is not this
  computer's (DNS rebinding), answers only GET, and does not start with
  `AUTH=oidc`. Its pages have no script and a Content-Security-Policy that
  allows none; every value is escaped. Of a run it serves only its PNG, JPEG
  and GIF pictures, `report.json` and `pre-scrt.json`, confined to the run's
  folder (`tests/test_resultspage.py`). It has no sign-in, but another
  user signed in to the same computer cannot open it: every request needs a
  random key, new at each start, that is in the address the command prints. The first request swaps it for an HttpOnly, SameSite cookie and
  takes it off the address. This protects one person's own computer; it is
  not a sign-in for a hosted page.
  `--format markdown` writes the same content to `results.md` in the run's
  folder, with page text escaped so that it cannot become a link, a picture,
  HTML or a GitHub mention. It also writes copies of the run's screenshots,
  with a border, to `results-pictures/` there; the originals do not change.
- **No secrets in the repository.** Keys (for example the agent eval's
  model API keys) go in environment variables or `.env`, which git ignores.

**Supply chain**
- Python dependencies are locked in `uv.lock`; Playwright is pinned
  exactly. ANDI and jQuery are vendored with SHA-256 hashes in
  `third_party/PROVENANCE.json`, checked by the test suite. The agent eval's
  Node tools are pinned with a lockfile.
- The container image runs as an unprivileged user.

## Page content may shape a request only in these six cases

Page content never chooses a URL to visit, a tool to call or an outcome (CONTRIBUTING.md, principle 5). These six exceptions are approved, each with exactly these limits. Adding a seventh, or widening one, is a change to a security control.

1. **19.A's live site search** is the only live request a page's content shapes. It runs only when the caller's pages show fewer than two kinds of way; at most two per run (the heading, then, only when that finds nothing, the name the site's navigation gives the page when it differs, else the heading in quotation marks); a GET form whose action passes the allowlist and is on the tested page's host (every redirect hop checked); each recorded as its own HAR. After each search, while fewer than two kinds are found, the first pages its results list (at most 5 a run, on the tested page's host, pages only) are checked as the suggested pages below are: the one case where the search's results choose pages to load.
2. **19.A's suggested pages**: the site map a page read links to, the tested page's parent (one level up, from its own address), up to 2 child pages (links on it under its own directory; none for a page at the site root), its previous and next pages (links on it so named, at most 2), up to 3 other links in its content, and the home page; on the tested page's host; at most 10. While fewer than two kinds of way are found, 19.A loads them itself, one at a time, and stops at two. Each is loaded exactly as a caller's other page is (`pipeline.capture_other`): allowlisted, on the tested page's host before and after redirects, its own HAR. One that cannot be loaded leaves 19.A at NEEDS REVIEW, never FAIL. No other URL found on a page is visited.
3. **19.A's suspected aliases**: while the pages read show fewer than two kinds of way, a link on another page the test read whose address differs from the tested page's only by a last segment named `index.*` or `default.*` (either way round), its scheme or a leading `www.`, on the same host, is loaded to see whether it is the tested page under another address: at most 3 a run, each loaded exactly as a caller's other page is (`pipeline.capture_other`: the allowlist on every hop, the tested page's host after redirects, its own HAR, the page cache). It is the same page when it ends at the tested page's address, or when its document is the tested page's byte for byte and the page as drawn shares at least 90% of its text (an identical document alone is not enough: an application can send one document for every address); any other one is "not verified" (NEEDS REVIEW), never a FAIL or a match. It is read only for its text; its links are never read or followed. A link that differs only by its query string is not an alias.
4. **A key combination that page text names** as a way to stop moving content or audio (2.A-2.C J2): on a fresh replay, modifiers plus one key, never one the browser itself uses, one combination per run, and only to confirm what J2 found.
5. **Scripts that recorded scripts name by a string literal** (code the page loads when it is used, so that a replay can run the page's handlers): relative to the script's own address, same host as that script, allowlisted, a script, at most 300 files, 10 MB each and 24 MB in all, 5 levels deep, 40 s, each saved in the recording's chunk store. One not saved is reported, and a test that presses keys or types cannot PASS while the recording lacks code the page loads (guard GU, in the spec's front matter `guards:`).
6. **A frame opened as a page of its own** (TT 12.D "test in new tab", for the tests that use ANDI): on a replay, never live, the address of a frame the tested page's replay showed (so its recording holds it), at most 10 a run (`NavigationGuard.allow_frame_page`); no other address.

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
