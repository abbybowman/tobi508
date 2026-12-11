"""Opening everything, phase 2: a Tab walk through what each menu,
tab or section opened, made once per page on reveal.py's opening and shared
by the tests that read it (4.C for traps, 4.E for changes on focus, 4.D for
focus pictures, with its own walk extra on these loads; 4.D 1.13.0; 5.D for
the fields to fill, pass FO, 5.D 1.13.0). Facts
only; no outcome is decided here (CONTRIBUTING.md principle 2): the rows are in
the specs.

The *opened content* of a trigger is the elements that take keyboard focus
after it was opened and did not before (reveal.py's `new`, focusable ones).
From the opened state, with focus where the opening left it (the trigger, or
inside a dialog it opened), Tab is pressed with P1's
stuck and loop rules (4.C spec section 2) until focus reaches a stop that is
neither in the opened content nor the trigger (the walk *left* it), OUT, a
navigation or new page, a trap event, the cap (2 x opened elements + 3, at
most 60) or the run's deadline. The walk runs on the load reveal.py opened
the trigger in when nothing reads that load after it (no ANDI read for
5.A-5.C), and on a fresh load opened the same way otherwise: ANDI changes
the page, and Tab moves focus and often closes a menu, so neither can follow
the other on one load. Either way it is walked however it was opened (Enter,
or a click when Enter showed nothing), and the record says which.

*Onward* (4.A 1.21.0, 4.F 1.16.0, 4.C 1.21.0, 4.E 1.11.0; #135 step 15):
when the walk left before reaching everything that opened, and 4.A, 4.C,
4.E or 4.F runs, a fresh load opened
the same way is Tabbed from the opening with P1's rules until every opened
element is reached, focus is back on the trigger, the page's stops + 3
presses (at most ONWARD_MAX), or the deadline. Its steps are kept apart
(`onward`), so the walk 4.C, 4.E, 4.D and 5.D read is unchanged: round 3's
SDE "All" menu stays open when focus leaves it, and Tab reaches its options
after four other stops.
"""

from __future__ import annotations

import asyncio
import json
import time

from pydantic import BaseModel, Field

from tobi508.jslib import JSLIB
from tobi508.models import Step
from tobi508.traverse import Session, detect_p1_end, drive, settle

WALK_CAP_MAX = 60
ONWARD_MAX = 200


def stop_key(reveal_key: str) -> str:
    """reveal.py's element key ("chain|path") as a stop's `path_key`."""
    chain, _, path = reveal_key.partition("|")
    return f"{chain} >> {path}" if chain else path


class Walked(BaseModel):
    """One trigger's walk through what it opened."""

    by: str = ""  # how it was opened: "Enter" or "a click"
    same_load: bool = False  # walked on reveal.py's own load
    opened: list[str] = Field(default_factory=list)  # stop keys to reach
    # Shown by the opening but behind the modal dialog it opened: Tab is not
    # expected to reach them while the dialog is open (step 6g, Abby
    # 2026-11-15; as step 6d's walk coverage leaves out what a modal covers).
    behind_modal: list[str] = Field(default_factory=list)
    reached: list[str] = Field(default_factory=list)
    end: str = ""  # left | stuck | loop | navigation | cap | time | error
    trap: list[str] = Field(default_factory=list)  # stop keys of a trap event
    steps: list[Step] = Field(default_factory=list)
    error: str | None = None
    seconds: float = 0.0
    # Where the opening left focus, when that is an element.
    start: str | None = None
    # The opening left a modal dialog open (MODAL_FN; 4.F's dialog check).
    modal: bool = False
    # Where the opening left focus is inside a modal dialog, by the stop's
    # own reading (aria-modal or showModal; `diverted`).
    start_dialog: bool = False
    # Onward (module docstring): every Tab step from the opening, on a load
    # of its own, past where the walk left; how it ended; which opened
    # elements it reached. Empty when not made.
    onward: list[Step] = Field(default_factory=list)
    onward_end: str = ""
    reached_onward: list[str] = Field(default_factory=list)
    # reveal.py's keys for what opened ("chain|path"), so the walk can be
    # made again on a fresh load (4.C's confirmation and probes).
    source_all: list[str] = Field(default_factory=list)
    source_focusable: list[str] = Field(default_factory=list)

    @property
    def complete_onward(self) -> bool:
        """`complete`, or the onward Tabs reached every opened element Tab is
        expected to reach and then left it, with no stuck or looping end
        (4.C 1.21.0, 4.E 1.11.0: guard RC's `reveal-walk-onward`)."""
        if self.complete:
            return True
        return (
            self.end != "error"
            and self.onward_end == "reached"
            and set(self.opened) <= set(self.reached) | set(self.reached_onward)
        )

    @property
    def diverted(self) -> str | None:
        """Focus went into a modal dialog that the opening did not show and
        that was not open when the walk began: a site pop-up that opened by
        itself while the walk ran (4.A 1.23.0, 4.F 1.19.0; gate
        2026-11-28-135h round 1, NASA's "Was this page helpful?" slide-in,
        which opens 5 s after load, takes focus and keeps Tab inside it).
        The walk then read the pop-up, not what opened. The first such stop's
        path, or None. A dialog already open at the start (`modal`) is the
        page's state, not a diversion (4.F fixture F16), unless it took
        focus itself before the first Tab (4.F 1.21.0, F52)."""
        return self.diverted_from(None)

    def diverted_from(self, inside: set[str] | None) -> str | None:
        """`diverted`, against a given set of what opened (stop keys) when
        the reader knows it better: 4.F's region a trigger names
        (aria-controls), since a pop-up that shows itself while the menu
        opens is among what the opening showed (4.F 1.21.0; round 1's
        Artemis III rerun: 17 opened elements, the menu's 12 and the
        slide-in's 5). None: what this walk counts as opened."""
        if inside is None:
            inside = set(self.opened) | {stop_key(k) for k in self.source_all}
        # Focus already in a dialog outside what opened before the first Tab:
        # the dialog took focus itself (4.F 1.21.0; F52, round 1's Artemis
        # III rerun), open as the walk began or not.
        if self.start_dialog and self.start and self.start not in inside:
            return self.start
        # A dialog open as the walk began that Tab walks into is the page's
        # order (F16: an overlay between a menu button and its menu).
        if self.modal:
            return None
        for x in [*self.steps, *self.onward]:
            st = x.stop
            if st.kind == "element" and st.modal and st.path_key not in inside:
                return st.path_key
        return None

    @property
    def complete(self) -> bool:
        """Every opened element Tab is expected to reach was reached (facts;
        guard RC reads it). One behind an open modal dialog is not expected."""
        return self.end != "error" and set(self.opened) <= set(self.reached)


# Which of the given top-document paths are inside the open modal dialog, in
# 4.C's terms (Terms, modal dialog): a <dialog> opened with showModal, or role
# dialog or alertdialog with aria-modal="true". null when none is open.
MODAL_FN = (
    "(() => {"
    + JSLIB
    + """
  const m = document.querySelector('dialog:modal') ||
    Array.from(document.querySelectorAll('[role=dialog][aria-modal=true],[role=alertdialog][aria-modal=true]'))
      .find((e) => J.rendered(e));
  if (!m) return null;
  return PATHS.map((p) => { const e = J.find(p); if (!e) return false;
    for (let n = e; n; n = n.parentNode || n.host || null) if (n === m) return true;
    return false; });
})()"""
)


FOCUS_STILL_MS = 300  # focus unchanged this long before the first Tab
FOCUS_WAIT_MS = 1500  # at most this long


async def focus_still(s: Session, quiet_ms: int) -> None:
    """Settle, then wait until focus stops moving: a dialog can move focus
    to itself after its opening animation (round 2's Search page: the first
    Tab, pressed at once, landed on the dialog's own box)."""
    await settle(s.page, quiet_ms)
    last, waited = None, 0
    while waited < FOCUS_WAIT_MS:
        here, _ = await s.traversal.reader.read()
        if here.path_key == last:
            break
        last = here.path_key
        await asyncio.sleep(FOCUS_STILL_MS / 1000)
        waited += FOCUS_STILL_MS
    await s.traversal.resync()
    await s.traversal.forget_focus_events()
    # Walk extras that keep state (4.E's open dialogs) start from the opened
    # state: what the opening showed is not the first Tab's doing.
    for h in s.traversal.hooks:
        if hasattr(h, "rebase"):
            await h.rebase(s.traversal)


async def walk(
    s: Session,
    new_all: list[str],
    new_focusable: list[str],
    trigger_key: str,
    by: str,
    same_load: bool,
    deadline: float | None,
    quiet_ms: int,
) -> Walked:
    """Tab through the opened content from where the opening left focus
    (module docstring)."""
    t0 = time.monotonic()
    targets = sorted({stop_key(k) for k in new_focusable})
    w = Walked(
        by=by,
        same_load=same_load,
        opened=targets,
        source_all=list(new_all),
        source_focusable=list(new_focusable),
    )
    # Inside: anything that opened, a dialog's own box too; to reach: the
    # new elements that take focus.
    inside = set(targets) | {stop_key(k) for k in new_all}

    def left(own: list[Step], first: str | None):
        st = own[-1].stop
        if st.kind == "OUT":
            return "left", []
        if (
            st.kind == "element"
            and st.path_key not in inside
            and (st.path_key != trigger_key)
        ):
            return "left", []
        return detect_p1_end(own, None)

    try:
        await focus_still(s, quiet_ms)
        top = [k for k in targets if " >> " not in k]
        if top:
            inside_modal = await s.traversal.reader.evaluate_top(
                MODAL_FN.replace("PATHS", json.dumps(top))
            )
            w.modal = inside_modal is not None
            if inside_modal is not None:
                w.behind_modal = [k for k, i in zip(top, inside_modal) if not i]
                w.opened = [k for k in targets if k not in set(w.behind_modal)]
        # Where the opening left focus (a menu's first item, say) is reached:
        # the walk starts there.
        here, _ = await s.traversal.reader.read()
        start = here.path_key if here.kind == "element" else None
        w.start = start
        w.start_dialog = bool(start and here.modal)
        end, trap, own = await drive(
            s, "Tab", min(2 * len(targets) + 3, WALK_CAP_MAX), left, deadline
        )
        w.end, w.trap, w.steps = end, list(trap), list(own)
        w.reached = sorted(
            {x.stop.path_key for x in own if x.stop.path_key in inside}
            | ({start} & set(targets))
        )
    except Exception as exc:
        w.end, w.error = "error", f"{type(exc).__name__}: {exc}"[:300]
    w.seconds = round(time.monotonic() - t0, 2)
    return w


def needs_onward(w: Walked) -> bool:
    """The walk left the opened content before reaching all of it."""
    return w.end == "left" and not w.complete


async def onward(
    s: Session,
    w: Walked,
    trigger_key: str,
    cap: int,
    deadline: float | None,
    quiet_ms: int,
) -> None:
    """Tab on from the opening, on a load opened as the walk's was, past
    where the walk left (module docstring, onward). Fills w.onward*."""
    targets = set(w.opened)

    def done(own: list[Step], first: str | None):
        got = {x.stop.path_key for x in own} & targets
        # Reached, and focus has stepped out of it again (4.C 1.21.0: a loop
        # among the opened controls ends as a loop, not as reached).
        if targets <= got | ({w.start} & targets) and (
            own[-1].stop.path_key not in targets
        ):
            return "reached", []
        st = own[-1].stop
        if st.kind == "element" and st.path_key == trigger_key:
            return "trigger", []
        return detect_p1_end(own, None)

    try:
        await focus_still(s, quiet_ms)
        end, _trap, own = await drive(
            s, "Tab", max(1, min(cap, ONWARD_MAX)), done, deadline
        )
        w.onward, w.onward_end = list(own), end
        w.reached_onward = sorted({x.stop.path_key for x in own} & targets)
    except Exception as exc:
        w.onward_end = f"error: {type(exc).__name__}"[:80]
