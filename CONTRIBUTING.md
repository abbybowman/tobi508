# Contributing to TOBI

TOBI runs part of the DHS Trusted Tester 5.1.3 process for Section 508 on
a web page in a real Chrome browser, and says plainly what it found and
what still needs a person. It is maintained by one person, and help from
anyone is welcome: accessibility testers, developers, federal staff and
members of the public.

You don't need to write code to help, and you don't need to use AI. The
most useful contributions right now are reports of results you think are
wrong.

## Scope

TOBI covers:

- the web tests of **Trusted Tester 5.1.3** (WCAG 2.0 A and AA, plus
  Section 508's own requirements), one test at a time;
- **public `.gov` and `.mil` pages** by default;
- results that are **agent-assisted, never certified**. A certified
  Trusted Tester must perform any test that counts for Section 508
  conformance.

Outside its scope:

- certifying a page, or any wording that suggests it ("compliant",
  "conformant", "certified");
- documents, software and hardware tests (PDFs, Office files, native apps);
- other test processes (WCAG 2.1 or 2.2 beyond what TT 5.1.3 asks, VPAT
  or ACR writing). Ideas here are welcome in Discussions, but they are not
  on the roadmap.

## Ways to help

### Tell us a result is wrong

Open an issue with the **Wrong or undecided result** form. It asks what
TOBI said, which test, and what you expected. A PASS or DOES NOT APPLY
where the page should fail is the worst error TOBI can make, and those
reports are worked first. A NEEDS REVIEW that a careful tester would
decide at a glance is worth reporting too.

### Ask a question or suggest an idea

Start a [Discussion](https://github.com/abbybowman/tobi508/discussions).
That's the place for "how do I", "has anyone tried", and proposals for new
tests or features. Issues are for wrong results, bugs and scoped work.

### Check our work

Every evaluation TOBI reports is scored against a certified Trusted
Tester's blind SCRT files, and the data is public so you can check it
([evals/README.md](evals/README.md)). If you are a certified Trusted
Tester, you can run a blind round of your own and contribute it:
[run a judging round](docs/how-to/run-a-judging-round.md).

### Try it on your machine

TOBI is tested most on Linux. Running the suite on Windows (in installed
Chrome, with a visible window) or on macOS and reporting what differs
helps a lot: [what the Windows runs found](docs/solutions/windows-chrome-results.md).

### Improve the docs

Plain-language fixes to the README, the how-tos and the test explanations
are welcome as pull requests. Most readers are not Trusted Testers: if a
sentence needs TT or WCAG knowledge to follow, it can be clearer. GitHub's
"Edit this file" button is enough; no setup needed.

## Five rules every change keeps

TOBI's outcomes have to be trustworthy, so these are not negotiable. A
pull request that breaks one will be sent back, however good the rest is.
[AGENTS.md](AGENTS.md) states them in full.

1. **Never claim certification.** Not in code, reports, docs or commit
   messages.
2. **Only the rules spec decides an outcome.** Every PASS, FAIL or DOES
   NOT APPLY comes from a versioned spec in [specs/rules/](specs/rules/),
   each row citing the Trusted Tester PDF page it rests on. Collecting
   evidence, the judge, the tools and the tests never decide.
3. **When in doubt, NEEDS REVIEW.** A wrong PASS is the worst error. Never
   infer PASS from missing evidence.
4. **Page content is untrusted data.** Text from a tested page never
   chooses a URL, a tool or an outcome. The navigation allowlist, the
   egress proxy and redaction stay as they are; a change to any security
   control is recorded in
   [docs/security-controls.md](docs/security-controls.md) in the same
   commit.
5. **Pin and record versions.** Dependencies are locked (`uv.lock`),
   Playwright is pinned exactly, and vendored files carry hashes. Every
   report records the versions it ran with.

## Set up

You need [uv](https://docs.astral.sh/uv/) and git. Full instructions for
Windows, macOS and Linux: [get started](docs/how-to/get-started.md).

```bash
git clone https://github.com/abbybowman/tobi508.git
cd tobi508
cp .env.example .env
uv sync --group dev
uv run playwright install chromium   # the browser build TOBI pins; on Linux add --with-deps
```

Run the checks CI runs before you push:

```bash
uv run pytest                                      # about 4 to 6 minutes on 4 CPUs
uv run ruff check . && uv run ruff format --check .
uv run pytest -n0 tests/test_fixtures_4e.py -k f03 # one fixture while you work
```

The tests load real pages in a real browser and never use the network.
More commands, including headed runs in installed Chrome:
[tests/AGENTS.md](tests/AGENTS.md).

## Changing how a test decides

Most of TOBI's work is here, and it needs the most care.

1. **Start from an issue.** Open one with the wrong-result form if there
   isn't one yet, and say there that you'd like to work on it.
2. **Find out whether the code or the spec is wrong.** If the code doesn't
   do what the spec says, fix the code. If the spec itself gives the wrong
   outcome, the spec changes first, as a new version, and a maintainer
   reviews the draft before any code is written.
3. **Research before drafting.** The TT text (read it from `catalog.py`,
   never retype it), the W3C Understanding page and its techniques, the
   ACT rules and DHS's verdicts on their cases, and the ICT Testing
   Baseline. Cite them.
4. **Fixture first.** Add a page that shows the problem, with its
   expected outcome in the test file (never in the page). Use a vendored
   ACT or Baseline case when one covers it. See it fail, then fix it.
5. **Some changes wait for a maintainer's yes:** any change that turns
   NEEDS REVIEW into an outcome, or removes a FAIL an answer key
   confirms.

The full method, as the maintainers' own work follows it:
[work an issue](docs/how-to/work-an-issue.md).

## Adding a Trusted Tester test

Open a Discussion first: a new test touches the walk, the spec format and
the evaluations, and it is easier to agree the approach before the code.
The steps are at the top of
[src/tobi508/checks/base.py](src/tobi508/checks/base.py), and the
[roadmap](docs/ROADMAP.md) lists which tests are next and the research
done for them.

## Using an AI coding agent

Welcome, and much of TOBI was built that way. The instructions for any
coding agent (Claude Code, Copilot, Codex and others) are in
[AGENTS.md](AGENTS.md) and the AGENTS.md files in the folders that have
their own rules; people can read them too. You are
responsible for what you submit: in your pull request, say what you
checked by running a test or command and what you assumed.

## Pull requests

- Branch from `main`, one topic per pull request.
- Fill in the template. "How it was checked" matters most: name the tests
  and commands you ran.
- A change to `specs/` needs a maintainer's review (CODEOWNERS).
- Keep tool output small and plain: tool names start with `tobi_`, and
  users see "open questions", not internal row IDs.

## Maintainers

Maintainers review pull requests and approve changes to how a test
decides. Today there is one:

- Abby Bowman ([@abbybowman](https://github.com/abbybowman))

A maintainer is added here and in [CODEOWNERS](.github/CODEOWNERS) in the
same pull request.

## Review

There is one maintainer, so reviews can take a while. Expect a first
reply within about two weeks. If you are waiting on a decision, a short
comment on the pull request is welcome.

## Licensing of contributions

TOBI is released under the [MIT License](LICENSE). By submitting a
contribution you agree that it is released under the same license, and
that you have the right to release it that way. Third-party files are
listed in [NOTICE](NOTICE) with their own licenses; don't add one without
its license, provenance and hash.

## Security

Please don't report a vulnerability in a public issue. How to report one:
[SECURITY.md](SECURITY.md).
