# Gate 2026-12-28-137, #137: 5.D 1.17.0, all three rounds

Agent-assisted results, not certified Trusted Tester results. A development
rerun on the rounds' frozen pages; it never replaces any round's blind score.

**What ran.** 5.D alone, at `8217720` (after PR #216's review fixes), on the
29 frozen pages, replay mode, nothing loaded live, judge off, the rounds side
by side. Chromium 159.0.8154.112, Playwright 1.65.2 (an older build than the
one that Playwright pins). Freezes: rounds 1 and 2, #138's copies; round 3,
#138's copy with #134's p07 and p08 recordings (`34e95dbc…`, `26cb20bb…`),
each file checked against its `SHA256SUMS.txt`. One fresh Sonnet agent
answered the first questions of the five pages that asked any.

**Scores** (`scores-5d.json`: each page beside its key, its adjudication and
gate 2026-11-30-142's outcome):

| Round | Agree | NEEDS REVIEW | Disagree |
| --- | --- | --- | --- |
| 1 | 1 | 8 | 0 |
| 2 | 5 | 5 | 0 |
| 3 | 6 | 4 | 0 |
| All | 12 | 17 | 0 |

- **One outcome moved from gate 142:** round 1 p01 (Spot the Station), FAIL to
  NEEDS REVIEW (M16; the recording lacks the panel's page). Key: Pass.
- No PASS or DOES NOT APPLY where the key, as adjudicated, says Fail.
- **M16 with nothing visibly changed (new in 1.17.0) decided no field** on any
  page. Every field with an unanswered request also changed focus or content,
  or went to another address.
- Round 2 p03 (search) has two follow-up questions left open; the page fails on
  other fields whatever they say. Key: Fail.
- Reports, recordings and packets stay local.
