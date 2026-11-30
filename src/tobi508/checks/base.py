"""What every TT check module provides, and the context a run gives it.

One module per TT test (e.g. checks/t4c.py), registered in checks/__init__.py.
A check never decides an outcome outside its rules spec (CLAUDE.md principle
2): `evaluate` applies the spec's rows to the evidence, and nothing else does.

Adding a check (4.D, 4.E, 4.F and 5.D were built this way; copy t4e.py, the
smallest, t5d.py for a form test, or t9b.py for a multi-page test):
  1. Research first (CLAUDE.md): the TT text, W3C Understanding and its
     techniques, ACT rules and DHS's verdicts, the ICT Testing Baseline
     test and its Baseline Alignment cases; read the vendored pages before
     writing rules (5.D's TC10.C-3-fail-2 changed a rule). Then draft
     specs/rules/<id>-<name>.md from _template.md at 0.1.0: only what the TT
     PDF asks a tester to do; reuse the walk, walk extras and the existing
     collectors (observe.py, ctx.replay, stop.control) before adding passes;
     one plain sentence per row; cite the sources; mark OPEN only what they
     leave open.
  2. Ask Abby the open points as multiple-choice questions; write each
     answer into the rule it decides. No decision log.
  3. Fixtures: vendored ACT cases first (tests/fixtures/act/sync_act.py),
     custom pages in tests/fixtures/<id>/ only for gaps; expected outcomes
     in the test file or manifest, never in a page. Rows no page triggers
     reliably get unit tests on hand-built state.
  4. Write checks/t<id>.py: a Check below, walk extras as StepHooks, rows
     as engine.Row tables copied from the spec. While the spec is a draft,
     register it only in tests/drafts.py (a draft gives no outcome from the
     server); move it to checks/__init__.py at 1.0.0. Run it with
     tests/harness.py run_check(). Use ctx.replay for replays and
     ctx.out_of_time() before each one; a page whose items exceed a cap the
     check declares (`cap`) is refused at the first load.
     A test that compares pages sets `uses_pages = True` and reads
     `site.site_read(ctx)` (each page once, cached) and `ctx.pages`;
     without other pages it is not performed and costs nothing (9.A-9.C).
     Open questions: link files as run:// (never run-folder paths), put
     evidence several questions share in shared_inputs(state), and give the
     agent what its rubric asks about (an eval found a rubric judged on half
     the evidence).
  5. Run the judge eval on the fixtures that ask questions (evals/README.md):
     one fresh agent answers them from the tool output alone. Fix every
     mismatch in the question or its evidence before trusting the rows.
  6. When fixtures pass, make the spec match the code exactly (every row
     the code has, the spec has), set spec_version 1.0.0, move
     <id>-build-tasks.md's V-checks to specs/rules/_browser-checks.md and
     what is left to docs/ROADMAP.md, delete the file, and add any lesson
     that cost time to docs/solutions/.
  7. Give it a time budget in config.TEST_BUDGETS_DEFAULT (about twice
     its longest collect on real pages, at least 60 s), and an AFTER entry
     below if it reads evidence another test's replays leave.
  8. The pipeline, tools, report, explain prompt and resume path need no
     changes; the tool description lists the new test from the registry.
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel

from tobi508.models import Finding, OpenQuestion, Report, TestId
from tobi508.traverse import NewPage, ReplayPlan, Session, replay
from tobi508.walk import ExtraFactory, KeyboardWalk


@dataclass
class PageRef:
    """Another page of the same site (9.A-9.C): a fresh load of its own HAR
    per call to `new_page`."""

    n: int  # 1-based, in the caller's order
    url: str
    final_url: str
    new_page: NewPage
    har_sha: str | None = None  # its recording's SHA-256 (pagecache reads)
    # Its document is the tested page's, byte for byte (K-01): not compared.
    same_content_as_tested: bool = False
    # 19.A's alias check (1.20.0): its document is the tested page's, byte for
    # byte, at another address. Not enough alone: the drawn text decides.
    same_document: bool = False
    # Its recording, for a page recorded during the run (19.A's search).
    har: Path | None = None


# Each test's own time for collecting its evidence (roadmap step 6c; the
# numbers are settings, config.TEST_BUDGETS_DEFAULT, provisional until step
# 9). A test gets its budget or `test_budget_share` of what is left of the
# run, whichever is smaller, so no test can take the rest of the run.


def element_name(
    name: str | None, role: str | None, limit: int = 60, unnamed: str = "element"
) -> str:
    """An element as people read it in summaries and place lines: '"Search"
    (button)', or 'an unnamed button' when it has no accessible name (agent
    debrief, 2026-11-23: a CSS path means nothing to a person; the sentence's
    key steps say where it is). Wording only."""
    role = (role or "").strip()
    role = role if role not in ("generic", "none") else ""
    text = re.sub(r"\s+", " ", (name or "")).strip()
    if not text:
        return f"an unnamed {role or unnamed}"
    text = text if len(text) <= limit else text[: limit - 3] + "..."
    return f'"{text}"' + (f" ({role})" if role else "")


def budget_s(settings: Any, test_id: str) -> int:
    return settings.test_budgets_s.get(test_id, settings.test_budget_default_s)


def time_for(settings: Any, test_id: str, left_s: float) -> float:
    """Seconds this test may take now, with `left_s` left of the run."""
    share = settings.test_budget_share * left_s
    return max(0.0, min(budget_s(settings, test_id), share))


def out_of_budget_reason(seconds: float) -> str:
    return (
        f"This test ran out of its time ({seconds:.0f} s) before it finished, "
        "so a person needs to check it. The tests after it still ran."
    )


# Tests whose collect must come after others' in one call, because those
# replays give it evidence (labels.read_revealed: fields 5.D reveals are read
# for 5.A-5.C). The run order is otherwise cheapest budget first
# (pipeline.run_order). 4.A after 4.D only saves time (it reuses pass W's
# arrows), with the same outcome. (4.F's pass R, which 4.A and 5.A-5.C also
# read, moved onto the shared walk in 4.F 1.16.0.)
AFTER: dict[str, tuple[str, ...]] = {
    "4.A": ("4.D",),
    "5.A": ("5.D",),
    "5.B": ("5.D",),
    "5.C": ("5.D",),
}


# What a check records when the run's time limit cut work short (one wording
# for every check; RunContext.out_of_time).
OUT_OF_TIME_MSG = "The run time limit was reached before every check finished."
# The same, when the test's own budget ended first.
OUT_OF_BUDGET_MSG = "This test's own time ran out before it finished."


@dataclass
class RunContext:
    """What a check may use while collecting evidence for one page."""

    new_page: NewPage  # a fresh load of the recorded page per call
    quiet_ms: int  # settle rule quiet window
    deadline: float  # time.monotonic() limit for the whole run
    shots: Path  # screenshot folder
    rel: Path  # run folder (evidence paths are relative to it)
    plan: ReplayPlan | None = None  # from the walk, once it has run
    timed_out: bool = False  # a check stopped work for the run limit
    # The run is not held to the run limit (no_time_limit): caps that exist
    # only to fit the limit (5.D, 5.F fields) are lifted. The deadline is
    # then MAX_RUN_S, a safety stop, not a run limit.
    no_time_limit: bool = False
    # Evidence one check collects for another in the same call (5.F's error
    # pass, which 5.G reads): keyed by the collector's name.
    cache: dict[str, Any] = field(default_factory=dict)
    third_party: Path | None = None  # vendored ANDI (andi.install_andi_routes)
    selected: frozenset[str] = frozenset()  # TT test IDs in this call ("5.A")
    requested_url: str = ""  # the URL the caller gave, before redirects (19.A)
    # Other pages of the same site the caller named (empty: none given). Only
    # recorded when a selected check compares pages (`uses_pages`).
    pages: list[PageRef] = field(default_factory=list)
    # Record one more live page on the tested page's host (19.A's site search
    # only; CLAUDE.md). Returns its PageRef; raises ValueError if refused.
    # None when resuming (no live loads then).
    record_live: Any = None
    # A fresh load with pass T's hooks (motion.MOTION_INIT_JS) before page
    # scripts, for 2.A-2.D (motion.collect). None when not available.
    open_motion: NewPage | None = None
    motion_browser: str = ""  # what runs those loads, for the evidence
    # 3.A's flash capture load: pass T's browser at 1024 x 768, with the
    # page's clock paused before page scripts (flashcap.py). None when not
    # available.
    open_flash: NewPage | None = None
    # 2.C's clock check load (motion.timer_check): pass T's browser, the
    # page's clock paused before page scripts, a timer hook added after it.
    # None when not available.
    open_clock: NewPage | None = None
    # 5.D's fill loads (#167): a fresh load with cause.CAUSE_JS before page
    # scripts, which notes who moved focus (the page by itself, or the
    # action). None when not available (5.D then reads no causes).
    open_traced: NewPage | None = None
    # Content pass T found still changing, which the settle rule stops
    # waiting on once pass T ends (pipeline.SettleIgnore; T1 (b)).
    settle_ignore: Any = None
    # The test now collecting stops starting work here (its budget, step 6c;
    # the pipeline sets it before each collect). It never marks the run as
    # timed out.
    test_deadline: float = math.inf

    def out_of_time(self, record: list[str] | None = None) -> bool:
        """Past the checks' deadline (4.C spec section 2, Run limits). Use it
        before every replay; a True answer is recorded, so the result says
        the run limit cut something short. Pass the check's own `incomplete`
        list as `record` and the reason is added to it too (E-07): a check
        that skips work for lack of time must not PASS (spec G3)."""
        now = time.monotonic()
        if now > self.deadline:
            self.timed_out = True
            if record is not None and OUT_OF_TIME_MSG not in record:
                record.append(OUT_OF_TIME_MSG)
            return True
        if now > self.test_deadline:
            if record is not None and OUT_OF_BUDGET_MSG not in record:
                record.append(OUT_OF_BUDGET_MSG)
            return True
        return False

    def time_reason(self) -> str:
        """Which limit `out_of_time` met, in the words of a "not measured"
        note: the run's, or the test's own."""
        if time.monotonic() > self.deadline:
            return "the run reached its time limit"
        return "this test's own time ran out"

    async def replay(
        self, keys: list[str], shots: bool = False, hooks: list | None = None
    ) -> Session:
        """A fresh load with `keys` pressed. Use it for every replay to a walk
        stop: prefix presses the walk saw quiet skip the quiet window, and the
        replay is redone fully settled if focus does not end where the walk
        had it (traverse.replay; 4.C spec section 2)."""
        return await replay(
            self.new_page,
            self.quiet_ms,
            keys,
            self.plan,
            self.shots if shots else None,
            self.rel if shots else None,
            hooks,
        )


class Check(Protocol):
    test_id: ClassVar[TestId]
    state_type: ClassVar[type[BaseModel]]
    uses_walk: ClassVar[bool]  # needs the shared keyboard walk
    # Optional `uses_reveal = True`: reads what the page's menus, tabs and
    # sections show when opened (reveal.py, once per call, before collect);
    # its spec declares guards `reveal` (and `reveal-content` while the keyboard
    # walk does not go through opened content).
    # Plain words for users: what the tool does for this test automatically,
    # and what it leaves to a person (explain.py shows it before a run).
    about: ClassVar[str]

    def walk_extras(self) -> list[ExtraFactory]:
        """Per-step evidence this check needs from the shared walk (empty for
        most checks). The pipeline passes the union, deduplicated by hook
        name, so running other checks alone collects none of it."""
        ...

    async def collect(
        self, ctx: RunContext, walk: KeyboardWalk | None
    ) -> BaseModel: ...

    def evaluate(self, state: Any, evidence_refs: list[str]) -> Finding: ...

    def questions(self, state: Any, evidence_refs: list[str]) -> list[OpenQuestion]: ...

    async def resume(self, ctx: RunContext, state: Any, report: Report) -> list[str]:
        """Apply answers in force to the state (pressing keys if needed).
        Returns error messages."""
        ...

    # Optional: `follow_up(state, report) -> dict | None`, the tool call that
    # would let this test decide (19.A: the same page with the pages it
    # suggests). next_steps.follow_ups names it in the result's next_step; it never
    # makes the call itself (post-round 1 fix 18).
