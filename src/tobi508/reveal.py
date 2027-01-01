"""Opening everything, phase 1 (post-round 2 fix 9b; phases 2 and 3 are in
docs/ROADMAP.md): open the menus, tabs,
accordions and filters a page has and record what each one shows, so the
tests that read the page can read what appears. Facts only; no outcome is
decided here (CONTRIBUTING.md principle 2): the guard rows are in the specs.

A *trigger* is a stop of the Tab walk that announces it opens something: a
collapsed control (`aria-expanded` false, a closed `<summary>`), one with
`aria-haspopup`, one that names a region in `aria-controls` that is hidden, or
a tab that is not the selected one. Tab often reaches only one tab of a tab
list and the arrow keys the rest (the W3C and WebAIM tabs pattern, #223):
`arrow_tabs` presses them, and each tab they reach is a trigger too. Form fields (including the parts of a
native date input) are not triggers. Nor are the controls of a video or audio
element's built-in player (the browser's, not the page's). A plain button with no
such hint is not a trigger here; one that shows a hidden form field is found
by hidden.py's sweep and opened after these (`plain_openers`, `open_more`;
#135 H-08).
Each is opened on its own fresh load: focus is put on it directly and Enter is
pressed (a click when Enter did nothing). What was not visible before and is
now is what it opened. When the opened content holds sets of check boxes or
radio buttons, up to two options of each are chosen (Space), each on a fresh
load, because choosing one can add controls (a filter that adds a remove
button for each choice). For 5.A-5.C every opened state is read with ANDI
like the page as loaded (`labels.read_revealed`).

What was not opened, and why, is kept: a guard in the specs of the tests
that read opened content moves a would-be PASS to NEEDS REVIEW for it.
Phase 2 (the keyboard walk through opened content) and phase 3 (5.D fills
opened fields) are on the ROADMAP; until then opened content that holds
something a test checks is itself a reason for review (guard
`reveal-content`).
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from pydantic import BaseModel, Field

from tobi508 import labels, opened
from tobi508.jslib import JSLIB
from tobi508.models import Stop
from tobi508.observe import observe
from tobi508.traverse import PATH_JS, Session, open_session, screenshot, settle

MAX_ITEMS = 40  # opened elements named for 4.F's evidence
MAX_TRIGGERS = 20
MAX_SETS = 3  # check box or radio sets tried inside one opened trigger
MAX_OPTIONS = 2  # options chosen in each set

# Status of a trigger. "navigated" is a link that goes elsewhere, not a
# disclosure; every other status except "opened" is something not opened.
OPENED = "opened"
NOTHING = "nothing"  # Enter and a click changed nothing visible
NAVIGATED = "navigated"
NOT_FOUND = "not_found"  # could not be found or focused again
ERROR = "error"
NOT_TRIED = "not_tried"  # over the cap or out of time
NOT_REACHED = "not_reached"  # a tab neither Tab nor the arrow keys reach

# Why a plain opener is a trigger (#135 H-08): pressing it showed a form
# field that was hidden (hidden.py step 1b), though it carries no marker.
SHOWS_FORM = "shows-form"
# Why a tab Tab does not reach is a trigger (#223): the arrow keys reach it
# from a tab of its tab list, or no key does.
BY_ARROWS = "arrow-keys"
NO_KEY = "no-key"

# Plain words for each reason a trigger was not opened (the evidence and the
# guard's sentence use them).
WHY = {
    NOTHING: "pressing it showed nothing new",
    NOT_FOUND: "it could not be found again on a fresh load",
    ERROR: "opening it failed to run",
    NOT_TRIED: "it was not tried (over the limit of 20, or out of time)",
    NOT_REACHED: "neither the Tab key nor the arrow keys reached it",
}

_COMMON_JS = (
    JSLIB
    + PATH_JS
    + """
  const vis = (el) => J.rendered(el);
  // The shared path finder (an escaped space in an id is not a boundary).
  const find = (p) => J.find(p);
  const chainOf = () => { const c = [];
    try { for (let w = window; w.frameElement; w = w.parent) c.unshift(path(w.frameElement)); }
    catch (e) { c.unshift('?'); }
    return c; };
  const FOCUSABLE = 'a[href], area[href], button, input:not([type="hidden"]), select, textarea, summary, ' +
    '[tabindex]:not([tabindex^="-"]), [contenteditable]:not([contenteditable="false"])';
  // The 5.D field the inventory counts (D-19: this copy lacked slider,
  // searchbox and spinbutton).
  const FIELD = J.FIELD;
"""
)

# Every rendered element of one frame: [path, focusable, field] (shadow
# roots included), and its frame chain.
STATE_FN = (
    "() => {"
    + _COMMON_JS
    + """
  const items = [];
  const walk = (root) => { for (const el of root.querySelectorAll('*')) {
    if (vis(el)) items.push([path(el), el.matches(FOCUSABLE) && !el.matches(':disabled'), el.matches(FIELD)]);
    if (el.shadowRoot) walk(el.shadowRoot); } };
  walk(document);
  return { chain: chainOf(), items: items.slice(0, 6000) };
}"""
)

# Put focus on the element at a path in this frame (its chain must be the
# one asked for): its aria-expanded and where its box is.
FOCUS_FN = (
    "(chain, css, peek) => {"
    + _COMMON_JS
    + """
  if (chainOf().join(' >> ') !== chain) return null;
  const el = find(css);
  if (!el || !vis(el)) return { found: false };
  if (!peek) {  // peek: read it where it is, focus left where it was
    el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
    el.focus({ preventScroll: true });
  }
  const r = el.getBoundingClientRect();
  return { found: true, focused: document.activeElement === el || el.contains(document.activeElement),
           expanded: el.getAttribute('aria-expanded'), x: r.x + r.width / 2, y: r.y + r.height / 2,
           text: (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 120) };
}"""
)

# Check box and radio sets among the elements at the given paths (the newly
# shown ones): [{label, options: [{css, label}]}], options not yet chosen.
SETS_FN = (
    "(chain, paths) => {"
    + _COMMON_JS
    + """
  if (chainOf().join(' >> ') !== chain) return [];
  const sets = new Map();
  for (const p of paths) {
    const el = find(p);
    if (!el || !el.matches('input[type=checkbox], input[type=radio], [role=checkbox], [role=radio]')) continue;
    if (el.matches(':disabled') || el.checked || el.getAttribute('aria-checked') === 'true') continue;
    const radio = el.matches('input[type=radio], [role=radio]');
    const host = el.closest('fieldset, [role=group], [role=radiogroup]');
    const key = (radio && el.name ? 'radio:' + el.name : 'host:' + (host ? path(host) : path(el.parentElement || el)));
    const legend = host ? ((host.querySelector('legend') || host).innerText || '') : '';
    const text = ((el.labels && el.labels[0] && el.labels[0].innerText) || el.getAttribute('aria-label') ||
      (el.parentElement && el.parentElement.innerText) || el.value || '').replace(/\\s+/g, ' ').trim().slice(0, 80);
    if (!sets.has(key)) sets.set(key, { label: legend.replace(/\\s+/g, ' ').trim().slice(0, 80), options: [] });
    sets.get(key).options.push({ css: p, label: text });
  }
  return Array.from(sets.values());
}"""
)

# The tabs of the tab list that holds the tab at a path, in this frame:
# [{css, name}], rendered and not disabled, and whether the list is vertical.
TABS_FN = (
    "(chain, css) => {"
    + _COMMON_JS
    + """
  if (chainOf().join(' >> ') !== chain) return null;
  const el = find(css);
  const list = el && el.closest('[role=tablist]');
  if (!list) return { tabs: [], vertical: false };
  const tabs = Array.from(list.querySelectorAll('[role=tab]')).filter((t) => vis(t) &&
    t.closest('[role=tablist]') === list && !t.matches(':disabled') && t.getAttribute('aria-disabled') !== 'true');
  return { vertical: list.getAttribute('aria-orientation') === 'vertical',
    tabs: tabs.map((t) => ({ css: path(t), tag: t.tagName.toLowerCase(),
      name: (t.getAttribute('aria-label') || t.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 80) })) };
}"""
)


# The name and place on the screen of elements of the top document, by path.
ITEMS_FN = (
    "(chain, paths) => {"
    + _COMMON_JS
    + """
  if (chainOf().join(' >> ') !== chain) return null;
  return paths.map((p) => { const el = find(p); if (!el) return null;
    const r = el.getBoundingClientRect();
    const t = el.getAttribute('aria-label') || el.innerText || (el.labels && el.labels[0] && el.labels[0].innerText) ||
      el.getAttribute('title') || (el.querySelector('img') || {}).alt || '';
    return { name: t.trim().split(/\\s+/).join(' ').slice(0, 80), box: [r.x, r.y, r.width, r.height] }; });
}"""
)


class Item(BaseModel):
    """Something focusable the opening showed (4.F J1's image B)."""

    key: str  # "chain|path", as Walked.source_focusable
    name: str = ""
    box: list[float] | None = None  # on `Opened.picture`, in CSS px


class Option(BaseModel):
    """One option chosen inside opened content."""

    set_label: str = ""
    label: str = ""
    css_path: str = ""
    chosen: bool = False
    read: bool = False  # the page was read with ANDI after choosing it
    new_elements: int = 0  # shown after choosing it, not before


class Opened(BaseModel):
    n: int
    name: str = ""
    role: str | None = None
    tag: str | None = None
    css_path: str = ""
    frame_chain: list[str] = Field(default_factory=list)
    why: list[str] = Field(default_factory=list)  # why it is a trigger
    controls: str | None = None  # aria-controls (4.F: whose dialog it is)
    # Its visible text, which a person looks for on the page, when the
    # opening read it (a sentence names it so; `name` is what a screen
    # reader hears: round 3's "All" button is "All All", an icon's alt too).
    text: str = ""
    # What opened inside the region it names (aria-controls; top document,
    # reveal keys): 4.F's revealed content (its pass R's, 1.16.0).
    in_region: list[str] | None = None
    status: str = NOT_TRIED
    reason: str = ""
    by: str = ""  # "Enter" or "a click"
    new_elements: int = 0
    new_focusable: int = 0  # what a keyboard user could reach in it
    new_fields: int = 0
    # Paths (top document) of the form fields opening it showed, and those
    # choosing its options showed: what was hidden and a person's action
    # reveals (guard CN's hidden fields; hidden.py).
    new_field_paths: list[str] = Field(default_factory=list)
    dialog: bool = False
    read: bool | None = None  # ANDI read the opened state (None: not asked)
    picture: str | None = None
    picture_dpr: float = 1.0
    items: list[Item] = Field(default_factory=list)  # at most MAX_ITEMS
    options: list[Option] = Field(default_factory=list)
    # The Tab walk through what it opened (opened.py; 4.C, 4.E, 4.D, 5.D).
    walked: opened.Walked | None = None

    @property
    def not_opened(self) -> bool:
        return self.status not in (OPENED, NAVIGATED)


class Reveal(BaseModel):
    triggers: list[Opened] = Field(default_factory=list)
    over_cap: int = 0
    incomplete: list[str] = Field(default_factory=list)
    # #135 H-08: form fields hidden on load that no trigger showed, when what
    # shows them could not be found (hidden.py's step 1b could not try every
    # button, or the button is not a Tab stop): why, in plain words. Guard RV
    # holds a PASS for it, as for a trigger not opened.
    forms_unopened: str = ""
    forms_unopened_n: int = 0

    def summary(self) -> dict[str, Any]:
        """What the guards read (Report.reveal)."""
        bad = [t for t in self.triggers if t.not_opened]
        return {
            "triggers": len(self.triggers) + self.over_cap,
            "opened": sum(t.status == OPENED for t in self.triggers),
            "not_opened": [
                {"name": t.name or t.css_path, "why": t.reason or WHY.get(t.status, "")}
                for t in bad
            ]
            + (
                [{"name": f"{self.over_cap} more", "why": WHY[NOT_TRIED]}]
                if self.over_cap
                else []
            ),
            # Kept apart from not_opened: guard RV says it in its own words.
            "forms_unopened": (
                {"fields": self.forms_unopened_n, "why": self.forms_unopened}
                if self.forms_unopened
                else None
            ),
            "read_failed": [
                t.name or t.css_path
                for t in self.triggers
                if t.status == OPENED and t.read is False
            ],
            "opened_with_focusable": sum(
                t.status == OPENED and t.new_focusable > 0 for t in self.triggers
            ),
            # Guard RC for the tests that walk opened content (4.C, 4.E, 4.D, 5.D; spec
            # 4.C P8): opened with controls, and the walk did not reach every
            # control Tab is expected to reach.
            "not_walked": [
                t.name or t.css_path
                for t in self.triggers
                if t.status == OPENED
                and t.new_focusable > 0
                and (t.walked is None or not t.walked.complete)
            ],
            # The same for 4.C and 4.E (1.21.0, 1.11.0; #135, Abby
            # 2026-11-28): the onward Tabs reaching a control counts.
            "not_walked_onward": [
                t.name or t.css_path
                for t in self.triggers
                if t.status == OPENED
                and t.new_focusable > 0
                and (t.walked is None or not t.walked.complete_onward)
            ],
        }


def reasons(stop) -> list[str]:
    """Why a stop is a trigger; empty when it is not one."""
    out: list[str] = []
    # A form field is not a disclosure (a combobox opens its list as you type,
    # a spinbutton updates a total: 5.D's matter), and the parts of a native
    # date input open the browser's own picker, which is not page content.
    if stop.control or stop.group:
        return out
    # A video or audio element's built-in controls are the browser's player:
    # its menu button ("show more media controls", aria-haspopup) opens the
    # browser's own menu, not page content (Abby, 2026-11-15; round 2's
    # 14194, 14592 and 4914, where the page also renames the video on every
    # load, so the button could never be found again).
    if getattr(stop, "media", False):
        return out
    if stop.collapsed:
        out.append("summary" if stop.tag == "summary" else "collapsed")
    if stop.haspopup:
        out.append("popup")
    if stop.controls and stop.controls_hidden:
        out.append("controls")
    if stop.tab_unselected:
        out.append("tab")
    return out


def triggers(walk) -> list[tuple[Any, list[str]]]:
    """The walk's trigger stops, once each, in Tab order."""
    seen: set[str] = set()
    out = []
    for step in walk.p1.steps:
        st = step.stop
        if st.kind != "element" or st.unresolved or st.path_key in seen:
            continue
        why = reasons(st)
        if why:
            seen.add(st.path_key)
            out.append((st, why))
    return out


async def _call_first(s: Session, fn: str, args: list) -> Any:
    """`fn` in the frame it accepts (it returns null in every other one)."""
    r = s.traversal.reader
    for _, sess, ctx in await r.frames():
        try:
            got = await r.call_in(sess, ctx, fn, args)
        except Exception:
            continue
        if got is not None:
            return got
    return None


async def arrow_tabs(ctx, walk) -> dict[str, list[tuple[Any, list[str]]]]:
    """The tabs Tab does not reach, by the `path_key` of the walk's first stop
    in their tab list (#223). On one fresh load, focus is put on that stop and
    the list's arrow keys are pressed until focus stops moving to new tabs,
    one way and then the other. A tab they reach is a trigger (BY_ARROWS),
    with the stop focus was on; one they do not reach is kept as not opened
    (NO_KEY). No load when the walk met no tab. Facts only."""
    own: list[Any] = []
    for step in walk.p1.steps:
        st = step.stop
        if st.kind == "element" and not st.unresolved and st.role == "tab":
            own.append(st)
    if not own or ctx.out_of_time():
        return {}
    met = {st.path_key for st in own}
    out: dict[str, list[tuple[Any, list[str]]]] = {}
    done: set[tuple[str, str]] = set()
    s = await open_session(ctx.new_page, ctx.quiet_ms)
    try:
        for st in own:
            chain = " >> ".join(st.frame_chain)
            if (chain, st.css_path) in done:
                continue
            got = await _call_first(s, TABS_FN, [chain, st.css_path]) or {}
            tabs = got.get("tabs") or []
            done |= {(chain, t["css"]) for t in tabs}
            away = {
                t["css"]: t
                for t in tabs
                if (f"{chain} >> {t['css']}" if chain else t["css"]) not in met
            }
            if not away:
                continue
            found: dict[str, Any] = {}
            keys = ["ArrowDown", "ArrowUp"] if got["vertical"] else []
            for key in [*keys, "ArrowRight", "ArrowLeft"]:
                if len(found) == len(away) or ctx.out_of_time():
                    break
                if await _focus(s, st.frame_chain, st.css_path) is None:
                    break
                been = {st.css_path}
                for _ in range(len(tabs)):
                    await s.page.keyboard.press(key)
                    await settle(s.page, ctx.quiet_ms)
                    here, _ = await s.traversal.reader.read()
                    if (
                        here.kind != "element"
                        or here.frame_chain != st.frame_chain
                        or here.css_path in been
                    ):
                        break
                    been.add(here.css_path)
                    if here.css_path in away:
                        found.setdefault(here.css_path, here)
            out[st.path_key] = [
                (found[css], ["tab", BY_ARROWS])
                if css in found
                else (
                    Stop(
                        kind="element",
                        key=css,
                        frame_chain=st.frame_chain,
                        css_path=css,
                        tag=t["tag"],
                        role="tab",
                        name=t["name"],
                    ),
                    ["tab", NO_KEY],
                )
                for css, t in away.items()
            ]
    finally:
        await s.close()
    return out


async def _state(s: Session) -> dict[str, tuple[bool, bool]]:
    """Every rendered element of every frame the tool can read, by frame
    chain and path: (focusable, field)."""
    out: dict[str, tuple[bool, bool]] = {}
    r = s.traversal.reader
    for _, sess, ctx in await r.frames():
        try:
            got = await r.call_in(sess, ctx, STATE_FN)
        except Exception:
            continue
        pre = " >> ".join(got["chain"])
        for p, foc, fld in got["items"]:
            out[f"{pre}|{p}"] = (bool(foc), bool(fld))
    return out


async def _items(s: Session, keys: list[str]) -> list[Item]:
    """The opened elements by name, and for the top document's their place on
    the picture just taken. Facts for 4.F's evidence; nothing decides on them."""
    top = [k[1:] for k in keys if k.startswith("|")]
    got = (await _call_first(s, ITEMS_FN, ["", top]) or []) if top else []
    at = {f"|{p}": x for p, x in zip(top, got, strict=False) if x}
    return [Item(key=k, **at.get(k, {})) for k in keys]


async def _in_region(s: Session, new: list[str], controls: str) -> list[str] | None:
    """Which of the opened elements (top document) are inside the region(s)
    `aria-controls` names; None when it could not be read."""
    top = [k for k in new if k.startswith("|")]
    try:
        got = await s.traversal.reader.evaluate_top(
            "(() => { const ids = "
            + json.dumps(controls.split())
            + "; const rs = ids.map((i) => document.getElementById(i)).filter(Boolean);"
            " return "
            + json.dumps([k[1:] for k in top])
            + ".map((p) => { let e = null; try { e = document.querySelector(p); } catch (x) {}"
            " return !!e && rs.some((r) => r.contains(e)); }); })()"
        )
    except Exception:
        return None
    if not isinstance(got, list):
        return None
    return [k for k, inside in zip(top, got, strict=False) if inside]


async def _focus(
    s: Session, frame_chain: list[str], css: str, peek: bool = False
) -> dict | None:
    """Focus the trigger directly; its aria-expanded and centre. `peek`: read
    them without moving focus (after opening, focus stays where the opening
    left it: in a dialog it opened, say, where the walk then starts)."""
    r = s.traversal.reader
    chain = " >> ".join(frame_chain)
    for _, sess, ctx in await r.frames():
        try:
            got = await r.call_in(sess, ctx, FOCUS_FN, [chain, css, peek])
        except Exception:
            continue
        if got is not None:
            return got if got.get("found") else None
    return None


async def _sets(s: Session, new: list[str]) -> list[dict]:
    """Check box and radio sets among the newly shown elements."""
    r = s.traversal.reader
    out: list[dict] = []
    by_chain: dict[str, list[str]] = {}
    for key in new:
        chain, _, p = key.partition("|")
        by_chain.setdefault(chain, []).append(p)
    for _, sess, ctx in await r.frames():
        try:
            got = await r.call_in(sess, ctx, STATE_FN)
        except Exception:
            continue
        chain = " >> ".join(got["chain"])
        if chain not in by_chain:
            continue
        try:
            for st in await r.call_in(sess, ctx, SETS_FN, [chain, by_chain[chain]]):
                out.append({**st, "chain": chain})
        except Exception:
            continue
    return out


def _chain(chain: str) -> list[str]:
    return [c for c in chain.split(" >> ") if c]


async def _open_to(
    ctx,
    stop,
    choose: list[tuple[str, str]] | None = None,
    hooks: list | None = None,
    tag: str = "O",
) -> tuple[Session, dict[str, Any]]:
    """A fresh load with the trigger opened and, when `choose` (frame chain,
    path of each) is given, those options chosen in turn with Space. Returns the session (the
    caller closes it) and what was seen: `status` is set when nothing opened
    (not found, navigated, an error)."""
    # `hooks`: the walk extras' factories; each load gets its own hooks, named
    # by `tag` ("O<n>", one per trigger, so their pictures do not overwrite
    # each other). Pictures only for 4.D's focus pictures (step 15; 4.E's
    # hook takes none on these loads, as before).
    pictures = hooks and "4.D" in ctx.selected and tag.startswith("O")
    s = await open_session(
        ctx.new_page,
        ctx.quiet_ms,
        ctx.shots if pictures else None,
        ctx.rel if pictures else None,
        hooks=[f(tag, None) for f in hooks or []],
    )
    info: dict[str, Any] = {}
    try:
        before = await _state(s)
        got = await _focus(s, stop.frame_chain, stop.css_path)
        if got is None:
            info["status"] = NOT_FOUND
            return s, info
        # Enter first, as the keyboard does it; a click when it showed
        # nothing (a control only a mouse operates), as 4.A's pointer check.
        eff = await observe(
            s, ctx.quiet_ms, lambda: s.page.keyboard.press("Enter"), None, noise_ms=0
        )
        by = "Enter"
        gone = {"navigation", "new_page", "frame_navigation"}
        after = await _state(s)
        if not (gone & set(eff.kinds)) and set(after) <= set(before) and not eff.any:
            eff = await observe(
                s,
                ctx.quiet_ms,
                lambda: s.page.mouse.click(got["x"], got["y"]),
                None,
                noise_ms=0,
            )
            by = "a click"
            after = await _state(s)
        if gone & set(eff.kinds):
            info["status"] = NAVIGATED
            return s, info
        new = sorted(set(after) - set(before))
        again = await _focus(s, stop.frame_chain, stop.css_path, peek=True)
        info |= {
            "text": got.get("text", ""),
            "by": by,
            "before": before,
            "after": after,
            "new": new,
            "dialog": "dialog" in eff.kinds,
            "flipped": bool(again) and again.get("expanded") != got.get("expanded"),
        }
        if choose:
            done = 0
            for chain, css in choose:
                c = await _focus(s, _chain(chain), css)
                if c is None:
                    continue
                await s.page.keyboard.press(" ")
                await settle(s.page, ctx.quiet_ms)
                done += 1
            info["chosen"] = done
            info["after_choice"] = await _state(s)
        return s, info
    except Exception as exc:
        info["status"] = ERROR
        info["error"] = type(exc).__name__
        return s, info


async def toggles(
    ctx, frame_chain: list[str], css: str, frame_url: str = ""
) -> bool | None:
    """Whether a button only shows and hides content (5.B 1.17.0): on a
    fresh load, a press (Enter, or a click when Enter changed nothing)
    changes what is shown in its document, nothing navigates or is sent, and
    a second press shows exactly what was shown before. A button that adds a
    field each time ("Add another") does not restore it. None when it could
    not be tried (not found, out of time, an error). A frame's button is
    pressed on the frame opened as a page of its own, where pass L read it
    (`frame_url`; principle 5's frame-page exception): a frame on another
    site cannot be reached from the page's own document."""
    if ctx.out_of_time():
        return None
    opener = ctx.new_page
    if frame_url:
        from tobi508.browser import NavigationGuard

        async def opener():
            context, first = await ctx.new_page()
            guard = NavigationGuard.of(context)
            if guard is None or not guard.allow_frame_page(frame_url):
                raise RuntimeError("frame page not allowed")
            page = await context.new_page()
            await guard.goto(page, frame_url)
            await first.close()
            return context, page

        frame_chain = []
    chain = " >> ".join(frame_chain)
    try:
        s = await open_session(opener, ctx.quiet_ms)
    except Exception:
        return None
    try:

        def mine(st: dict[str, Any]) -> set[str]:
            return {k for k in st if k.partition("|")[0] == chain}

        before = mine(await _state(s))
        got = await _focus(s, frame_chain, css)
        if got is None:
            return None
        gone = {"navigation", "new_page", "frame_navigation", "submit"}

        async def press(click: bool) -> tuple[set[str], bool]:
            if click:
                act = lambda: s.page.mouse.click(got["x"], got["y"])  # noqa: E731
            else:
                act = lambda: s.page.keyboard.press("Enter")  # noqa: E731
            eff = await observe(s, ctx.quiet_ms, act, None, submits=True, noise_ms=0)
            return mine(await _state(s)), bool(gone & set(eff.kinds))

        click = False
        after, left = await press(click)
        if not left and after == before:
            click = True
            after, left = await press(click)
        if left or after == before:
            return False
        # Enter needs focus on it again; a click, where it now is.
        now = await _focus(s, frame_chain, css, peek=click)
        if now is None:
            return False  # the button itself went away
        got = now
        again, left = await press(click)
        return not left and again == before
    except Exception:
        return None
    finally:
        await s.close()


def _top_fields(keys: list[str], after: dict[str, Any]) -> list[str]:
    """Paths of the fields among `keys` that are in the top document (a key
    is "<frame chain>|<path>"; the top document's chain is empty)."""
    return [
        k.split("|", 1)[1]
        for k in keys
        if k.startswith("|") and after.get(k) and after[k][1]
    ][:200]


def _counts(info: dict[str, Any]) -> tuple[int, int, int]:
    """New elements, new focusable ones, new fields among what opened."""
    after = info["after"]
    return (
        len(info["new"]),
        sum(1 for k in info["new"] if after[k][0]),
        sum(1 for k in info["new"] if after[k][1]),
    )


async def collect(ctx, walk, hooks: list | None = None) -> Reveal:
    """Open every trigger the walk found (up to MAX_TRIGGERS), each on a fresh
    load, and record what it showed. For 5.A-5.C each opened state is read
    with ANDI, and up to two options of each opened set are chosen."""
    trigs = triggers(walk)
    try:
        more = await arrow_tabs(ctx, walk)
    except Exception:
        # The other tabs are unknown: say so, never pass without them.
        more = {}
        unread = True
    else:
        unread = False
    if more:
        trigs = _in_tab_order(walk, trigs, more)
    out = Reveal(over_cap=max(0, len(trigs) - MAX_TRIGGERS))
    for n, (stop, why) in enumerate(trigs[:MAX_TRIGGERS], 1):
        await _open_one(ctx, walk, out, n, stop, why, hooks)
    if unread:
        out.triggers.append(
            Opened(
                n=len(out.triggers) + 1,
                name="the page's tabs",
                role="tab",
                why=["tab"],
                status=ERROR,
                reason="trying the arrow keys on them failed to run",
            )
        )
    if out.over_cap:
        out.incomplete.append(
            f"The page has {len(trigs)} things that open; only the first "
            f"{MAX_TRIGGERS} were opened."
        )
    return out


def _in_tab_order(
    walk, trigs: list[tuple[Any, list[str]]], more: dict[str, list]
) -> list[tuple[Any, list[str]]]:
    """The walk's triggers with each tab list's other tabs (`arrow_tabs`)
    where the walk met the list."""
    have = {st.path_key: (st, why) for st, why in trigs}
    seen: set[str] = set()
    out = []
    for step in walk.p1.steps:
        key = step.stop.path_key
        if step.stop.kind != "element" or key in seen:
            continue
        seen.add(key)
        if key in have:
            out.append(have[key])
        out += more.get(key, [])
    return out


def plain_openers(walk, rv: Reveal, opener_paths: list[str]) -> list[Any]:
    """The walk's stops (top document) at the openers hidden.py's step 1b
    found showing a hidden form field (#135 H-08): plain buttons and links,
    with no marker that says they open something. One already opened as a
    trigger is left out; the order is the Tab order."""
    have = {(tuple(t.frame_chain), t.css_path) for t in rv.triggers}
    want = set(opener_paths)
    seen: set[str] = set()
    out = []
    for step in walk.p1.steps:
        st = step.stop
        if st.kind != "element" or st.unresolved or st.path_key in seen:
            continue
        if st.frame_chain or st.css_path not in want:
            continue
        if ((), st.css_path) in have:
            continue
        seen.add(st.path_key)
        out.append(st)
    return out


async def open_more(ctx, walk, rv: Reveal, stops: list[Any], hooks=None) -> None:
    """Open the plain openers (`plain_openers`) as triggers of `rv`, after
    the ones `collect` opened, within the same cap: each is opened, walked,
    read and filled as any trigger is, and one not opened holds a PASS
    (guard RV)."""
    room = max(0, MAX_TRIGGERS - len(rv.triggers))
    if len(stops) > room:
        rv.over_cap += len(stops) - room
        rv.incomplete.append(
            f"{len(stops) - room} button(s) that show a form were not opened "
            f"(over the limit of {MAX_TRIGGERS})."
        )
    for stop in stops[:room]:
        await _open_one(ctx, walk, rv, len(rv.triggers) + 1, stop, [SHOWS_FORM], hooks)


async def _open_one(ctx, walk, out: Reveal, n: int, stop, why, hooks) -> None:
    """Open one trigger on a fresh load, record what it showed (in `out`),
    walk it for the tests that read opened content, and read its opened
    states for 5.A-5.C."""
    read = labels.wanted(ctx)
    # The Tab walk through opened content, for the tests that read it.
    # 5.D fills the fields it reached (pass FO, 5.D 1.13.0); 4.A and 4.F
    # read it too (4.A 1.21.0, 4.F 1.16.0), with the onward Tabs.
    walking = bool({"4.A", "4.C", "4.D", "4.E", "4.F", "5.D"} & set(ctx.selected))
    onward = bool({"4.A", "4.C", "4.E", "4.F"} & set(ctx.selected))
    cap = int(getattr(walk, "stops", 0) or 0) + 3
    rec = Opened(
        n=n,
        name=(stop.name or "")[:80],
        role=stop.role,
        tag=stop.tag,
        css_path=stop.css_path or "",
        frame_chain=list(stop.frame_chain),
        why=why,
        controls=getattr(stop, "controls", None),
    )
    out.triggers.append(rec)
    if NO_KEY in why:
        rec.status, rec.reason = NOT_REACHED, WHY[NOT_REACHED]
        return
    if ctx.out_of_time():
        rec.status, rec.reason = NOT_TRIED, WHY[NOT_TRIED]
        return
    s = None
    try:
        s, info = await _open_to(
            ctx, stop, hooks=hooks if walking else None, tag=f"O{n}"
        )
        if "status" in info:
            rec.status = info["status"]
            rec.reason = WHY.get(rec.status, "")
            return
        rec.by = info["by"]
        rec.text = info.get("text", "")
        rec.new_elements, rec.new_focusable, rec.new_fields = _counts(info)
        rec.new_field_paths = _top_fields(info["new"], info["after"])
        rec.dialog = bool(info["dialog"])
        if not (info["new"] or info["dialog"] or info["flipped"]):
            rec.status, rec.reason = NOTHING, WHY[NOTHING]
            return
        rec.status = OPENED
        if rec.controls:
            rec.in_region = await _in_region(s, info["new"], rec.controls)
        sets = await _sets(s, info["new"]) if read else []
        try:
            shot = ctx.shots / f"reveal-{n}.png"
            ctx.shots.mkdir(parents=True, exist_ok=True)
            await screenshot(s.page, path=str(shot), animations="disabled")
            rec.picture = shot.resolve().relative_to(ctx.rel.resolve()).as_posix()
            rec.picture_dpr = float(
                await s.traversal.reader.evaluate_top("devicePixelRatio") or 1
            )
        except Exception:
            pass
        new_foc = [k for k in info["new"] if info["after"][k][0]]
        rec.items = await _items(s, new_foc[:MAX_ITEMS])
        if walking and new_foc and not read:
            # Nothing reads this load after the walk: walk it here.
            rec.walked = await opened.walk(
                s,
                info["new"],
                new_foc,
                stop.path_key,
                rec.by,
                True,
                ctx.deadline,
                ctx.quiet_ms,
            )
            await _after_walk(s)
        if read:
            # Last on this session: ANDI changes the page.
            rec.read = await labels.read_revealed(
                ctx, s, f'press Enter on "{rec.name or "the control"}"'
            )
    except Exception as exc:
        rec.status, rec.reason = ERROR, f"{WHY[ERROR]} ({type(exc).__name__})"
        return
    finally:
        if s is not None:
            await s.close()
    if walking and read and rec.status == OPENED and rec.new_focusable:
        # ANDI changed the load it read: the walk opens its own.
        rec.walked = await _walk_own_load(ctx, stop, rec, hooks, f"O{n}")
    if onward and rec.walked is not None and opened.needs_onward(rec.walked):
        await _onward(ctx, stop, rec, hooks, f"C{n}", cap)
    if not read or rec.status != OPENED:
        return
    # Options: choosing one can add controls (Home's filter adds a remove
    # button for each choice), so each set is chosen from on its own fresh
    # load, two options together, and the page read once after.
    for st in sets[:MAX_SETS]:
        opts = [
            Option(
                set_label=st.get("label", ""),
                label=o["label"],
                css_path=o["css"],
            )
            for o in st["options"][:MAX_OPTIONS]
        ]
        rec.options += opts
        if ctx.out_of_time():
            break
        s2 = None
        try:
            s2, info2 = await _open_to(
                ctx, stop, [(st["chain"], o.css_path) for o in opts]
            )
            if "status" in info2 or not info2.get("chosen"):
                continue
            gained_keys = set(info2["after_choice"]) - set(info2["after"])
            gained = len(gained_keys)
            rec.new_field_paths += [
                p
                for p in _top_fields(list(gained_keys), info2["after_choice"])
                if p not in rec.new_field_paths
            ]
            for o in opts:
                o.chosen = True
                o.new_elements = gained  # of the set's choices together
            read_ok = bool(
                await labels.read_revealed(
                    ctx,
                    s2,
                    f'press Enter on "{rec.name or "the control"}", then '
                    "Space on " + " and ".join(f'"{o.label}"' for o in opts),
                )
            )
            for o in opts:
                o.read = read_ok
        except Exception:
            continue
        finally:
            if s2 is not None:
                await s2.close()


async def _after_walk(s: Session) -> None:
    """Walk extras that read the page once the walk through opened content
    is over (4.D's before pictures, step 15), after its steps, so the walk
    the other tests read is unchanged."""
    for h in s.traversal.hooks:
        if hasattr(h, "after_walk"):
            try:
                await h.after_walk(s.traversal)
            except Exception:
                pass


async def _walk_own_load(
    ctx, stop, rec: Opened, hooks, tag: str = "O"
) -> opened.Walked:
    """A fresh load opened as reveal.py opened it, then the walk (opened.py)."""
    if ctx.out_of_time():
        return opened.Walked(by=rec.by, end="time")
    s2 = None
    t0 = time.monotonic()
    try:
        s2, info = await _open_to(ctx, stop, hooks=hooks, tag=tag)
        if "status" in info:
            return opened.Walked(by=rec.by, end="error", error=info["status"])
        new_foc = [k for k in info["new"] if info["after"][k][0]]
        if not new_foc:
            return opened.Walked(by=info["by"], end="error", error="nothing opened")
        w = await opened.walk(
            s2,
            info["new"],
            new_foc,
            stop.path_key,
            info["by"],
            False,
            ctx.deadline,
            ctx.quiet_ms,
        )
        w.seconds = round(time.monotonic() - t0, 2)  # the load's opening too
        await _after_walk(s2)
        return w
    except Exception as exc:
        return opened.Walked(by=rec.by, end="error", error=type(exc).__name__)
    finally:
        if s2 is not None:
            await s2.close()


async def _onward(ctx, stop, rec: Opened, hooks, tag: str, cap: int) -> None:
    """The onward Tabs (opened.py) on a load of their own, opened as the walk's
    was; only the walk extras that read these loads (4.A's) ride along."""
    if ctx.out_of_time():
        rec.walked.onward_end = "time"
        return
    s = None
    try:
        own = [f for f in hooks or [] if getattr(f("P1", None), "onward", False)]
        s, info = await _open_to(ctx, stop, hooks=own, tag=tag)
        if "status" in info:
            rec.walked.onward_end = "error: " + info["status"]
            return
        await opened.onward(
            s, rec.walked, stop.path_key, cap, ctx.deadline, ctx.quiet_ms
        )
    except Exception as exc:
        rec.walked.onward_end = f"error: {type(exc).__name__}"[:80]
    finally:
        if s is not None:
            await s.close()


async def reopen(
    s: Session, frame_chain: list[str], css_path: str, by: str, quiet_ms: int
) -> bool:
    """Open a trigger on a fresh load as `collect` opened it (focus it, then
    Enter, or a click when that is how it opened), and wait until focus has
    stopped moving: where the opening left it is where the walk starts."""
    got = await _focus(s, frame_chain, css_path)
    if got is None:
        return False
    if by == "a click":
        await s.page.mouse.click(got["x"], got["y"])
    else:
        await s.page.keyboard.press("Enter")
    await settle(s.page, quiet_ms)
    await opened.focus_still(s, quiet_ms)
    return True


def write(ctx, rv: Reveal, path) -> None:
    path.write_text(json.dumps(rv.model_dump(mode="json"), indent=1))


def _cut(s: str) -> str:
    return s if len(s) <= 60 else s[:57] + "..."


def named(name: str | None, text: str | None, role: str | None) -> str:
    """How a sentence names an element (1.21.0, #135): by its visible text,
    which a person looks for on the page, with what a screen reader hears
    when that differs (round 3's "All" button: an icon's alt "All" beside
    the word, heard as "All All"); by its accessible name when it shows no
    text; "an unnamed button" when it has neither."""
    name = re.sub(r"\s+", " ", (name or "")).strip()
    text = re.sub(r"\s+", " ", (text or "")).strip()
    role = (role or "").strip()
    role = role if role and role not in ("generic", "none") else ""
    if text and name and text.lower() != name.lower():
        heard = f'a screen reader hears "{_cut(name)}"'
        return f'"{_cut(text)}" (' + (f"{role}; " if role else "") + heard + ")"
    if not text and not name:
        # As checks.base.element_name (#159): a path means nothing to a person.
        return f"an unnamed {role or 'element'}"
    label = f'"{_cut(text or name)}"'
    return label + (f" ({role})" if role else "")
