# Results are for the browser that ran them

**Chrome tabs to scroll containers.** Since Chrome 130 a scrollable element
with no focusable content is in the Tab order (checked in Chromium 153 on
ACT 0ssw9k: Tab reaches the `<section>`). ACT's rule is browser-neutral and
calls those pages failures; for a Chrome keyboard user they are not. Abby's
rule: report what this browser does, and never claim it for others (each
4.A summary names the browser version). Firefox is a roadmap item, not a
setting: focus reading uses CDP.

**A federal test page that is broken in Chrome.** Baseline Alignment case
TC01.A-2-fail-1 (hold Space for 3 seconds) loads jQuery from cdnjs with a
wrong SRI hash (`1H2T9w…`; the real file's sha384 is `1H217gw…`, checked
against cdnjs on 2026-10-31). Chrome blocks the script, so the timed
behaviour never runs and 4.B gives NEEDS REVIEW where Baseline expects FAIL.
The page is vendored unchanged; `tests/fixtures/4b/f01` is a working copy of
the same behaviour for the FAIL path. Before trusting a published test case,
load it in the browser and confirm its behaviour actually happens.

**Tests never use the network.** `tests/conftest.py` maps cdnjs to
NOTFOUND (`--host-resolver-rules`), which gives the same result as the SRI
block: no jQuery.

## Chrome 153 to 159 (Playwright 1.63.0 to 1.65.2, #142, 2026-11-30)

All three rounds' frozen pages were rerun on both browsers, every built
test, judge off, the open questions answered by fresh Sonnet agents that
saw only their packet. Rules-only outcomes (before any answer) were
compared first, then the cells that moved were run 3 times on each
browser, to tell the browser from run-to-run timing.

- **Tab after Escape closes a modal dialog** starts from the top of the
  page in Chrome 153 (and 156), and from where the dialog was in Chrome
  157 and later. 4.C's M3 holds on both (4.C V16, fixture f10).
- **A timer longer than the watch (2.C, 2.D).** svs.gsfc.nasa.gov's pages
  set a 148.678 s timer. When pass T runs the page's clock past it, the
  screen does not change in Chrome 153 (DOES NOT APPLY) and does change in
  Chrome 159 (NEEDS REVIEW, A2). 3 of 3 runs on each browser; round 2
  p02, p03 and p04; the key is DOES NOT APPLY, so 159 is more cautious.
- **An image pass T never saw (2.B, 3.A).** On www.nasa.gov/careers/
  Chrome 159 never shows one image (`women_of_nasa.jpg`) during pass T,
  though the recording holds it, so guard CN holds 2.B and 3.A at NEEDS
  REVIEW where Chrome 153 gives DOES NOT APPLY. 3 of 3 runs on each
  browser. Not keyed.
- **Not the browser:** svs 5340's 3.A gives NOT TESTED, DOES NOT APPLY or
  NEEDS REVIEW from run to run on either browser (KNOWN-LIMITS); svs
  5144's 2.B was DOES NOT APPLY once on 159 and NEEDS REVIEW in 3 of 3
  repeats on each.
- **Answers vary more than browsers do.** Every other moved cell moved
  only after the answers: two agents answering the same questions on the
  same page differently (round 1 p03's 5.A and 5.B; p05's 4.D, "yes" five
  times against "no" five times). Compare rules-only outcomes first, or a
  moved cell will be blamed on the browser.
