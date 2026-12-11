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

## How the server is kept safe

The browser goes only to `.gov` and `.mil` pages (every redirect hop
checked) through a proxy that refuses internal addresses; page content is
treated as untrusted data and never chooses a URL, a tool or an outcome;
with hosted sign-in, runs are private to the person who made them. The controls, what hosting
for others still needs and the known gaps are in
[docs/security-controls.md](docs/security-controls.md).
