# The results service: a queue, a store and a dashboard on VAST (2026-11-30)

Agent-assisted results, not certified Trusted Tester results.

**Status: a plan, nothing built.** Roadmap step 46. What Abby decided on
2026-11-30 is marked "Decided"; everything else is a recommendation or an
open question, and says so.

## What it is

TOBI on VAST tests public NASA pages by itself, from a queue, and keeps
each page's latest result. Site developers look up their site's results
in a web page on VAST, with no MCP client and no run of their own. The MCP
server stays as it is for people who run their own tests.

**First users:** one or two NASA site teams, in a pilot.

## Decided (Abby, 2026-11-30)

- **A central list of domains** (Abby keeps it) is where scanning starts.
  Some have sitemaps; Abby can supply traffic from DAP.
- **Five tiers**, highest first (the queue, below).
- **Retest after 90 days, and only when the page has changed.** A page
  that is the same as at its last scan is not tested again (what "the
  same" means is the hash section, below: not settled).
- **A new TOBI or spec version does not requeue pages.** Each result shows
  the versions it ran on. An admin can rerun a domain on the current
  version (tier 1).
- **Reading is open; doing anything needs sign-in.** The dashboard, the
  live status page (step 41) and every stored result can be read without
  signing in: the pages are public, and VAST is reachable only from NASA's
  network. Requesting a scan, running tests (the MCP server, as today),
  recording an answer and every admin action need sign-in (the OIDC
  sign-in already built, `access.py`). Everyone signed in has the same
  basic rights: request URLs within a per-domain cap. Every request is
  logged with who made it, so the rights can change once the logs show a
  need. A site team member cannot be told from any other NASA person, and
  that is accepted for now.
- **Admins:** Abby for now; a NAMS group later.
- **A person's answer is kept with the evidence it was given on** (its
  content hash and the spec version, as part H of
  [the plan after the code review](2026-11-12-coverage-second-look-thin-agent.md)
  planned), not as a second copy of the report. A new run that sees the
  same evidence keeps the answer; when the page or the spec changed, the
  answer is shown as out of date and goes back to a person. This replaces
  the idea of keeping "the latest run plus the last human-verified run".
- **A Trusted Tester's SCRT file is a record of its own.** One uploaded,
  or saved from the review page under the tester's name, is kept as it is,
  with its date, and never carried forward or changed by a later run.
  So each page has three things: the latest TOBI result, people's answers
  by evidence, and its latest certified SCRT file. Where a newer TOBI run
  disagrees with that file, the page says so (`compare.py` already
  compares two files test by test).
- **9.A-9.C wait for two pages of the same template** (the tested page and
  at least one other), the minimum 9.A's spec uses today ("one is
  enough"). It may go up later.
- **A domain never passes.** The dashboard reports how many of its tested
  pages have known failures, which have open questions only, and which had
  no failures found in the tests TOBI runs, always out of the pages tested
  (and the pages known, where a sitemap gives them).
- **The MVP display is the pre-SCRT viewer** (`/viewer`), with its
  screenshots, read-only. People's answers in the dashboard come later
  (step 18).
- **Abby's UI mockups explore the full service, not the MVP** (eight
  wireframes, 2026-11-30: Sites, Site, Page, Result, Scans and uploads,
  Review and certify, Profile, Admin; kept outside the repository). The
  MVP is a subset (the dashboard, below).

## The parts

One engine, three roles, all in this repository:

- **The engine:** today's pipeline, checks and specs, unchanged. All
  outcome logic stays here (principle 2).
- **Workers:** take the next page from the queue and run it, as an MCP
  call does today (`pipeline.run_tt_tests`). The scheduler is one more
  caller, not a second way of deciding.
- **The web side:** the dashboard, the request form, the admin actions,
  and MCP tools that read stored results.

Workers and the web side should be separate processes, so a browser that
breaks (#162) does not take the dashboard down.

**Recommendation, not decided: one package.** The store, the scheduler and
the dashboard are turned on by settings, as hosted sign-in and the server
judge are today (`AUTH=oidc`, `JUDGE_BACKEND`); their dependencies, if
heavy, go in an optional extra (`tobi508[service]`) and an image tag of
their own. Two packages would invite two copies of the outcome logic. An
agency that forks the repository gets both.

## The queue

| Tier | Who | What | Order within the tier |
| --- | --- | --- | --- |
| 1 | Admin | Any URL on a listed domain, put first; rerun a domain on the current version | First come, first served |
| 2 | Trusted Tester (the role in the [pivot plan](2026-11-07-server-judge-pivot.md), "Who") | Requested URLs | First come, first served |
| 3 | Anyone signed in (requests are never open) | Requested URLs, within a cap per domain | Domains take turns, so one large request cannot starve the rest |
| 4 | Refresh | Pages tested 90 days ago or more that have changed | Oldest first, weighted by traffic |
| 5 | Discovery | Filling coverage when tiers 1-4 are empty | Below |

- **Tier 3 always comes before tier 4** (Decided) until the data shows a
  need for a share.
- **Discovery:** each domain has a coverage target: its home page, its top
  pages by DAP traffic, and a sample from its sitemap spread across its
  templates (below), not only its busiest pages. A domain with no sitemap
  falls back to DAP's page list.
- **Politeness:** one page at a time per host, with a pause between pages.
- **Every URL** goes through the allowlist and the egress proxy as now.
  Only a domain on the central list can be queued.

**Discovery reads sitemaps: a seventh exception to principle 5, for
Abby's approval.** A sitemap is page content, and here it chooses URLs to
visit, which principle 5 forbids outside its six approved exceptions.
19.A's suggested pages already read a site map, so there is a precedent,
but discovery needs an exception of its own, with limits like the
others: only a domain on the central list, a sitemap at the address the
domain's robots.txt names or `/sitemap.xml`, URLs on that domain's host
only, the allowlist on every hop, at most a set number of URLs taken from
it per domain, and the XML read with `defusedxml` (below). Until it is
approved, discovery uses DAP's page lists only. Once approved, it goes in
`src/tobi508/CLAUDE.md` and `docs/security-controls.md` with the other six.

**robots.txt** (open): whether TOBI follows it on NASA's own sites. Python
reads it without a new dependency (`urllib.robotparser`); some sites
refuse every bot by default.

**Capacity, a rough figure:** round 2's ten pages took 66 minutes in all
(`how-to/how-long-a-run-takes.md`), so about 18 pages an hour and 400 a day
with two runs at once (`MAX_CONCURRENT_RUNS`). Arithmetic, not measured on
a pod running all day. The queue is deciding how to spend about 400 runs a
day, which is why the tiers and the change check matter.

## Is the page the same as last time?

**What TOBI hashes today** (read from the code 2026-11-30; not measured):

| Hash | What it covers | Used for | As a change check |
| --- | --- | --- | --- |
| `pagecache.sha256` | The whole recording file (the HAR, zipped) | Reading a recording once per server session | Not usable: a HAR records when each request was made and each response's headers (dates, cookies), so two recordings of an unchanged page always differ |
| `capture.document_sha` | The main document's bytes only | Telling an alias or a copy of the tested page (19.A, 9.A-9.C) | Misses a change in the site's CSS or JavaScript, which can change focus, menus and keys while the document stays the same |
| `site.template_fingerprint` | The page's labelled regions | Recorded as `kinship` in 9.A's evidence "for a later site-wide store" | Not a change check; and labelled regions do not separate templates (below) |

The risk runs one way: a check that says "unchanged" when the page did
change leaves an old result on the dashboard, a PASS included.

**Recommendation, no new method:** use the same reading `document_sha`
uses, over the main document and every script and stylesheet the
recording holds (one hash over their bodies, in URL order). Images are
left out until a test that reads them is built (7.x, 13.C). Before relying
on it, measure it on the three rounds' sites: two loads the same day, and
loads days apart. If the document itself differs on most loads (tokens,
timestamps), decide then whether to strip those parts or retest at 90 days
whether or not the page changed. The dashboard always shows when a page
was tested.

## Templates

9.A-9.C must know which pages to compare. Today the caller names the other
pages, and 9.A leaves out a page from "another part of the site" (fewer
than 2 shared navigation components, `site.shared_nav_items`,
`NAV_SHARED_MIN`; 9.A 1.10.0).

[Measured on rounds 1 to 3](2026-11-22-templates-measured.md): shared
navigation items separate templates (one template's pages share 4 to 48,
a microsite and its main site 0 or 1); labelled regions do not.

- After a page is tested, the store keeps its navigation components (9.B
  reads them already). Pages of a domain are grouped by what they share
  and labelled as templates.
- An admin or a Trusted Tester can rename, merge or split a group.
- Which pages 9.A-9.C compare is outcome logic, so the grouping rule
  belongs in the specs (9.A's "Which other pages are compared"), and the
  store's label is evidence the spec reads. A spec change, for Abby's
  approval.
- The same labels drive discovery's sample across templates.

## The site pass

Replaces the roadmap's "Testing a batch of pages" (Abby, 2026-11-15). The
batch is a domain, not a call.

- Every test except 9.A-9.C and 19.A decides from the page alone, when
  the page is tested.
- 9.A-9.C for a page decide once its template has two tested pages.
  When a domain gains a tested page, they are decided again for that page
  and for the pages of its template, from stored recordings: no new loads.
  Each page's report is updated in place, the same step #154
  (`base_run_id`) builds for one run.
- 19.A uses what the domain's pages, site map and suggested pages have
  already loaded (`pagecache.py` already reads a page once a session);
  one site map read serves every page of the domain. 19.A's own limits on
  what it may load (`src/tobi508/CLAUDE.md`) stay as they are.

## The store

Step 17, redesigned around domains and pages rather than callers' runs:

- domains, their templates, and their pages (address, last change hash,
  last tested, traffic);
- each page's latest report and pre-SCRT file, with the recording and the
  screenshots it shows, kept while it is shown (a pre-SCRT file carries
  pictures only up to `scrt.MAX_IMAGE_BYTES`, 4 MB in all, and points to
  the run's evidence past that);
- people's answers by evidence hash and spec version, with who, their
  role and when;
- Trusted Testers' SCRT files, each with its tester and date;
- where each result came from: a queued run on VAST, or a scan someone
  ran with their own MCP client and published (below);
- the queue and its requests, with who asked and when;
- in the full service: pinned sites, flags on results, requests for the
  Trusted Tester role, withdrawn runs with their reason;
- one writer per page (part H's one writer per run).

**A published local scan is "local, unverified" (Decided, Abby
2026-11-30).** The mockups show a scan run with a person's own MCP client
published to the service. Its files are written on the person's machine,
so its outcomes and versions cannot be checked: they may have been edited,
and even unedited they may come from an older TOBI or a changed spec, a
different Chrome (#142: focus after a dialog closes differs by version),
the calling agent as judge rather than the server's, or a different copy
of the page (staging, signed in, another day). Signing the files would not
help: the key would sit on the same machine.

- It is shown at once, marked "local, unverified", and never counted in a
  domain's numbers.
- **A public page:** the upload also queues the page (tier 3). VAST's own
  run replaces the local result when it finishes. Deciding again from the
  uploaded recording was weighed and not chosen: a run's time is mostly
  the replay, not the load, so it would save VAST little (inferred from
  `how-to/how-long-a-run-takes.md`, not measured per step).
- **A page that is not public** (staging, localhost, internal): it stays
  "local, unverified" until TOBI can test such pages itself. Later, once
  the service is running and hardened, TOBI may scan internal pages from
  inside NASA's network (pivot plan, decision 5: public pages only until a
  NASA security POC agrees), and its run would then replace the local
  result in the same way.
- A Trusted Tester's SCRT upload is not a local scan: it is the tester's
  own record, under their name and approved role, and is kept as such.

**Recommendation, not decided:** SQLite and run folders on a persistent
volume while there is one replica; a database server only if VAST offers
one and a second replica is needed.

## The dashboard

- An index: domains, then their pages, each with its latest outcome
  counts, the date tested and the versions.
- A page opens the pre-SCRT viewer with its stored file. Today the viewer
  opens only a file the person picks and its policy blocks every request
  (`routes.VIEWER_CSP`); loading a stored file is a change to a security
  control, recorded in docs/security-controls.md in the same change.
- The domain counts above; never a domain PASS, never "compliant".
- The viewer's compare drop zone already shows two files side by side: a
  page's result over time.

**The MVP, from the mockups:** Sites (the domains and their counts), Site
(its pages), Page (its results and history), a result opened in the
pre-SCRT viewer, and Scans (request a scan, the queue). **Later:** Review
and certify (step 18), SCRT uploads, the Trusted Tester role request,
flags, pins and the Admin page past the domain list.

**Fix advice** ("How to fix it", for a developer or a content editor).
TOBI writes none today: `tobi_explain` gives each test's WCAG criterion and
the W3C Understanding links (`explain._fix_line`), each finding has its
own plain sentence, and the calling agent is told to write the advice from
those ("based on the WCAG Understanding page linked below rather than
memory"). Advice for a read report is planned as a tool of its own
([SCRT plan](2026-11-02-scrt-io.md)). With no calling agent, the dashboard
has only what TOBI gives (Decided, Abby 2026-11-30):

- **MVP:** the finding's sentence, the WCAG criterion, its Understanding
  page and the W3C techniques it links. No model, nothing new to trust.
- **Lasting:** advice written once per failing rule row, beside the row's
  own sentence, in a developer's and a content editor's version: reviewed
  once, the same for everyone, no model call per failure. It lives in the
  checks' message tables (as 5.G's sentences do), not in the specs, since
  it decides no outcome.
- **With it, a prompt to copy** into the person's own LLM assistant, which
  can read their code: a fixed template, the same for any model, holding
  the finding, the place on the page, the advice and the links, and asking
  for the fix and how to check it (rerun TOBI). The finding quotes text
  from the page (names, labels), and the assistant it is pasted into can
  change the person's code, so the template marks that text as quoted
  data, never instructions, and keeps each quote short (part H's 80
  characters). The Scans mockup's "Copy prompt to run it in Claude
  locally" is the same idea for running a scan.
- A judge model writing advice for each failure was weighed and not
  chosen: a model call per failing result, and advice nobody reviewed.

## Dependencies

Few new ones. Starlette, uvicorn, Pydantic and httpx are locked already
(through FastMCP), and SQLite comes with Python. Each new one is pinned
in `uv.lock`; files served to browsers are vendored with their SHA-256 in
`third_party/PROVENANCE.json`, as ANDI is (principle 4). Versions and how
well each is kept up were not checked on 2026-11-30: check both before
adding one.

| Piece | Choice | New |
| --- | --- | --- |
| Queue and runner | A table in SQLite; a worker loop takes the next item (tier, then the domain's turn, then age) and calls the pipeline, as `jobs.py` does | None |
| Refresh and discovery | The same loop, when tiers 1-3 are empty | None |
| Store | SQLite and run folders on the volume; table changes as numbered SQL files | None |
| Sitemaps | `defusedxml`: a sitemap is untrusted, and Python's own XML reader can be made to fill memory by a small file | One |
| DAP traffic | A CSV from Abby, or DAP's API through httpx | None |
| Dashboard pages | `jinja2` (Pallets), HTML built on the server with escaping on; plain tables and forms, no script framework; sorting by links; served by the Starlette app TOBI already runs | One |
| Look | USWDS (public domain, tested for accessibility), vendored; or NASA's own design system if web modernization asks for it | Vendored files |
| Forms | SameSite cookies and a check that each form comes from TOBI's own origin (`starlette-csrf` if that is rather not written by hand) | None |
| A person's answer (step 18) | `webauthn` (py_webauthn, Duo Labs) | One, later |
| Supply chain | `pip-audit` (PyPA) on `uv.lock` in CI, if CI does not run such a check already | Dev only |

**Not chosen:** Celery, RQ and Dramatiq (each needs Redis or RabbitMQ, a
second server to run and secure); Huey and Procrastinate (lighter, but
none models the tiers, one page at a time per host, domains taking turns
or the site pass waiting for a template's second page, so that logic
would be ours anyway); APScheduler (jobs by the clock; the queue works
when it is idle); SQLAlchemy and Alembic (only if the store moves to a
database server).

## Before it can be built

In order:

1. **The server judge on VAST** (a gateway for the model). A queued run
   has no calling agent, so without the judge every open question stays
   NEEDS REVIEW.
2. **Step 17, the store**, as above.
3. **#162 and #151:** a queue that never stops cannot need a restart when
   a browser breaks, and must hold up under load.
4. **#154 and the site pass.**
5. **Step 12b's rest:** TOBI's own namespace and storage volume, sign-in
   limited to a group, images released through VAST's Forgejo; every
   report records the image build, without which results over time cannot
   be compared.
6. **Step 18** before the dashboard takes people's answers.
7. **Step 41** reads from the store, so it grows into the dashboard.

## Open questions

- **VAST:** does its Keycloak include every NASA PIV holder, or only
  people registered with VAST? Can NAMS groups arrive there as groups?
  (Abby to ask.)
- **The security POC:** scanning many sites from VAST on a schedule goes
  past decision 5 of the pivot plan and needs the ATO noted in docs/security-controls.md.
- **The sitemap exception** to principle 5 (the queue, above), and
  whether TOBI follows robots.txt.
- **Internal pages from inside NASA's network:** later, after hardening
  and the security POC's agreement (pivot plan, decision 5).
- **The per-domain cap** for tier 3, and the pause between pages of one
  host.
- **The change check:** measured as above before tier 4 (refresh) is
  built.
- **Packaging and storage:** the two recommendations above.
