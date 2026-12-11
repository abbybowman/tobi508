# Security Policy

tobi508 is an MCP server that drives a real Chrome browser to web pages an agent names, records them, and tests the recordings against parts of the DHS Trusted Tester 5.1.3 process. That makes two things its main risks: the pages it visits (where the browser may go, and what their content may try to make an agent do) and what it keeps (recordings, screenshots, reports).

## Reporting a vulnerability

Please don't report a vulnerability in a public issue, discussion or pull request. Report it privately through GitHub instead:

1. Go to the repository's **Security** tab and choose **Report a vulnerability**, or open [the report form](https://github.com/abbybowman/tobi508/security/advisories/new) directly.
2. Describe the problem and include the version (commit), how you ran the server (stdio or HTTP, operating system, browser), and the steps to reproduce.

Only you and the maintainers can see the report. We'll work with you on it there, and credit you in the advisory when a fix is published, unless you'd rather not be named.

When testing, avoid privacy violations, disruption of production systems and destruction or manipulation of data; use an exploit only as far as needed to confirm a vulnerability; and keep the details confidential until the vulnerability is fixed. Point the server only at pages you are allowed to test: it loads real agency sites.

## Supported versions

Pre-release. Only `main` is supported; there are no tagged releases yet.

## How the server is kept safe

The browser goes only to `.gov` and `.mil` pages (every redirect hop checked) through a proxy that refuses internal addresses; page content is treated as untrusted data and never chooses a URL, a tool or an outcome, outside six narrow, listed exceptions; with hosted sign-in, runs are private to the person who made them. The controls, what hosting for others still needs and the known gaps are in [docs/SECURITY-CONTROLS.md](docs/SECURITY-CONTROLS.md).
