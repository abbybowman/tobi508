# Gate 2026-11-30-142, #142: every test, all three rounds, Chrome 153 and 159

Agent-assisted results, not certified Trusted Tester results. A development
rerun on the rounds' frozen pages; it never replaces any round's blind score.

**What ran.** Every built test on the 31 frozen pages (round 1 and 2, #138's
copies; round 3, #138's copy with #134's p07 and p08 recordings, each file
checked against its `SHA256SUMS.txt`), replay mode, nothing loaded live,
judge off. Once on Chrome 153.0.8010.12 (Playwright 1.63.0) and once on
Chrome 159.0.8154.6 (Playwright 1.65.2), one round and one browser at a
time (`evals/judging.py scan`). Open questions went in packets to fresh
Sonnet agents (`claude-sonnet-5-5`), one per packet, under neutral folder
names so no agent knew the browser. On the 159 side every question was
answered (822, past `judging.py`'s three-round cap, Abby 2026-12-02); the
153 side kept the cap, so round 2's svs pages left questions open there.

**What is here.** `compare-roundN.json`: the 159 side's scored cells (the
round scorers' own functions, through gate 2026-11-17's helpers), the
README status table's source since 2026-12-02. The recordings, reports,
packets and the 153 side stay local (Abby: results local, scores only).

**What moved between browsers**, and why (rules-only outcomes first, then
3 runs of each moved cell on each browser):
`docs/solutions/browser-specific-results.md` and pull request #168. No cell
on either browser is a PASS or DOES NOT APPLY where a key fails.
