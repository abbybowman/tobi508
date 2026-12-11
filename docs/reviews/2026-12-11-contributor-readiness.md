# Contributor readiness (2026-12-11)

How ready TOBI is for outside contributions, compared with
[nasa/hds-core](https://github.com/nasa/hds-core), which has earned early
outside contributors. Read from both repositories and GitHub's community
profile on 2026-12-11; nothing here was measured by asking contributors.

## What hds-core does that works

- A **Scope** section first: what is in, what is out, where else to go.
- **Discussions for ideas and questions**, issues for bugs and scoped
  tasks; the issue chooser links to Discussions.
- A **no-setup path**: prose edits from GitHub's editor, with a list of
  what is safe to touch.
- A **pull request template** whose checklist matches CI.
- **AGENTS.md** (and Copilot instructions) as a map for any coding agent,
  pointing to the human docs.
- A stated **review time** and an honest note that there is one
  maintainer.
- A **licensing of contributions** section (inbound = outbound, CC0).

## Where TOBI stood, and what this change does

| Gap | Done here |
| --- | --- |
| No CONTRIBUTING.md (GitHub's community profile) | Added: scope, ways to help without code, the five rules, set up, changing a test's rules, adding a test, AI agents, pull requests, review, licensing |
| No pull request template | Added, with TOBI's checks: tests and ruff, outcomes only in specs, approval cases, security controls, no certification wording |
| Agent instructions only in `CLAUDE.md`, which agents other than Claude Code do not read | Every `CLAUDE.md` renamed `AGENTS.md`, which Claude Code (v2.1.277 and later) and other agents read |
| Discussions on, but not linked from the issue chooser | `config.yml` links Discussions and SECURITY.md |
| README's Contribute section sent developers to CLAUDE.md and the roadmap | Points to CONTRIBUTING.md and Discussions; leads with reporting wrong results |

## Left for Abby

1. **The license's copyright line.** `LICENSE` reads "Copyright (c) 2025
   Technology Transformation Services", carried over from GSA-TTS's
   hackathon template. TTS did not write TOBI. Who holds it (you, NASA, or
   no one if it is a U.S. Government work) is a question for NASA's
   release review, and it decides the license too: NASA's own open-source
   repositories use, for example, CC0 (hds-core) or Apache 2.0. Not
   changed here. CONTRIBUTING.md's licensing section follows whatever
   `LICENSE` says.
2. **A code of conduct.** hds-core has none; most projects that want
   outside contributors do (the Contributor Covenant is common). Adding
   one commits the maintainer to enforcing it.
3. **The review time** in CONTRIBUTING.md ("about two weeks") is a
   placeholder to confirm.
4. **Issues an outsider can pick up.** The "good first issue" label
   exists but no open issue has it. Every open issue today needs deep
   context or Abby's decision. Candidates to file small and label:
   plain-language passes on a test's explanation text; running the suite
   on macOS and writing up the differences; a fixture page for one entry
   of README's "Known wrong outcomes"; the template leftovers below.
5. **Shorthand outsiders meet.** Issues, the roadmap and commit messages
   use step numbers, gate names ("gate 9c") and row IDs ("M9", "guard
   RC"). They are precise for the project's own threads, but an outside
   reader can't follow them. A short glossary in `docs/` and a
   one-sentence plain summary at the top of each new issue would help.
6. **Repository settings:** add topics (`section508`, `accessibility`,
   `wcag`, `mcp`, `a11y-testing`) and a homepage; the description says
   "Chromium" where TOBI defaults to Chrome.
7. **A visible sign of life** for readers arriving after the awards: the
   README's "How well it works" is from 2026-11-18; refreshing it from the
   next full rerun, and a short "Status" line (active, what's next: no-AI
   mode, the review page, the results service) at the top of the README.

## Template leftovers worth cleaning (small)

- `.agents/skills/mcp-builder` and `mcp-eval`, and the comment about a
  "Phoenix evaluation harness" in `pyproject.toml`, come from the
  hackathon template and are not used.
- `main.py` at the root duplicates the `tobi508` command.
