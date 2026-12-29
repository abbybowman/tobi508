"""Keyboard traversal: press keys on a fresh page load and record every step.

Records facts only. Trap *events* (stuck, loop, wrap) are detected here because
the spec defines a pass's end by them (4.C section 2); what an event means for
an outcome is decided only by the rules module of a test (e.g. t4c.py).

Where focus is, is read through CDP in an isolated JavaScript world, so page
script cannot spoof document.activeElement. Focus is followed into iframes
(in-process or out-of-process) and into open and closed shadow roots (V5, V6).
Role and name come from Chrome's accessibility tree.

The settle rule (4.C spec section 2) uses a log of DOM mutations and focus
events that an init script installs in every frame before page scripts run
(V14). That log only decides how long to wait and when to flag a step
unsettled; it never decides where focus is.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from playwright.async_api import BrowserContext, CDPSession, Page

from tobi508.jslib import JSLIB, PATH_JS  # every reader's rules (jslib.py)
from tobi508.models import BoundingBox, Candidate, PassResult, Step, Stop

# Tab press cap per pass (4.C spec section 2, P1): 3 x inventory + 50, max 3,000.
CAP_PER_CANDIDATE = 3
CAP_BASE = 50
CAP_MAX = 3000
# Candidates listed in an inventory (past it the count alone is kept).
ITEMS_MAX = 200


@dataclass
class Meter:
    """Cost of one phase of a run (the walk, one check's collect): page loads,
    key presses and wall time. Logged to steps.jsonl to decide where a run's
    time goes (docs/solutions/time-budget.md); never evidence."""

    loads: int = 0
    presses: int = 0
    quick: int = 0  # replay-prefix presses without the quiet window
    slow_redos: int = 0  # replays redone with every press settled
    seconds: float = 0.0


METER: ContextVar[Meter | None] = ContextVar("a11y_meter", default=None)


@contextmanager
def metered() -> Iterator[Meter]:
    m = Meter()
    token = METER.set(m)
    t0 = time.monotonic()
    try:
        yield m
    finally:
        m.seconds = round(time.monotonic() - t0, 2)
        METER.reset(token)


def _count(attr: str) -> None:
    m = METER.get()
    if m is not None:
        setattr(m, attr, getattr(m, attr) + 1)


# Step 23: wait for a page that draws itself after load (round 3's
# applications drew their controls 0.7 to 1.1 s after the load began; a
# 1 s window ended before a page drawn 1.2 s after load). A load waits
# until the count of elements that take focus is unchanged for DRAW_QUIET_S,
# at most DRAW_MAX_S. The first load of each address in a run measures; later
# loads of it wait only when that one changed after load (DRAWN, per run).
DRAW_QUIET_S = 2.0
DRAW_MAX_S = 10.0
DRAW_POLL_S = 0.2
DRAWN: ContextVar[dict[str, float] | None] = ContextVar("a11y_drawn", default=None)
# Row WL (#134): the tested page's loads whose wait ended at DRAW_MAX_S while
# the count was still changing (the page was still drawing). A reading from
# such a load decides nothing (guard `drawn-past-wait`). Per run.
DRAW_CUT: ContextVar[list[str] | None] = ContextVar("a11y_draw_cut", default=None)


async def _focus_count(page: Page) -> int:
    total = 0
    for frame in page.frames:
        try:
            total += (await frame.evaluate(_INVENTORY_JS))["count"]
        except Exception:
            continue
    return total


async def wait_drawn(page: Page, note_cut: bool = False) -> float:
    """Step 23: wait until the page has drawn itself (the count of elements
    that take focus unchanged for DRAW_QUIET_S, at most DRAW_MAX_S). The
    first load of an address in a run measures how long its count kept
    changing (DRAWN); a later load of it waits only when that was more than
    nothing, and at most that long plus the quiet window. Returns the seconds
    waited. `note_cut` (the tested page's loads): a wait that ended at
    DRAW_MAX_S with the count changed in its last DRAW_QUIET_S is noted in
    DRAW_CUT (row WL)."""
    seen = DRAWN.get()
    key = page.url.split("#", 1)[0]
    known = seen.get(key) if seen is not None else None
    if known == 0.0:
        return 0.0
    cap = DRAW_MAX_S if known is None else min(DRAW_MAX_S, known + DRAW_QUIET_S)
    t0 = time.monotonic()
    last = await _focus_count(page)
    changed_at = None
    stable = t0
    while time.monotonic() - t0 < cap:
        await asyncio.sleep(DRAW_POLL_S)
        n = await _focus_count(page)
        now = time.monotonic()
        if n != last:
            last, stable, changed_at = n, now, now - t0
        elif now - stable >= DRAW_QUIET_S:
            break
    if seen is not None and known is None:
        seen[key] = round(changed_at, 2) if changed_at is not None else 0.0
    end = time.monotonic()
    cut = DRAW_CUT.get()
    if (
        note_cut
        and cut is not None
        and cap >= DRAW_MAX_S
        and end - t0 >= cap
        and changed_at is not None
        and end - stable < DRAW_QUIET_S
        and key not in cut
    ):
        cut.append(key)
    return round(end - t0, 2)


# Settle rule (4.C spec section 2). The quiet window is settings.settle_quiet_ms.
SETTLE_MAX_MS = 1500
RERUN_WINDOW_MS = 1000
POLL_MS = 50

WORLD = "tobi508"

# Runs in every frame before page scripts (main world, so it sees page events).
INIT_JS = """(() => {
  if (window.__a11yLog) return;
  const log = { m: 0, lastM: 0, q: 0, lastQ: 0, ignore: [], f: [], lastF: 0, pause: 0, s: [] };
  Object.defineProperty(window, "__a11yLog", { value: log });
  // Paused while the tool takes a screenshot: Playwright adds and removes a
  // style element for every shot, which is not the page changing.
  // `q` and `lastQ`: the same count without changes inside content that
  // keeps changing by itself (a ticker; regions pass T found, set later by
  // setIgnore). The settle rule waits on these, so a ticker does not make
  // every key press wait; `m` still counts every change (effects, 4.D).
  const ignored = (n) => {
    if (!log.ignore.length) return false;
    const el = n && (n.nodeType === 1 ? n : n.parentElement);
    if (!el || !el.closest) return false;
    for (const sel of log.ignore) { try { if (el.closest(sel)) return true; } catch (e) {} }
    return false;
  };
  // 4.A's execute check (spec 4.A Terms, changed region): while `tk` is an
  // array, the elements an action changed are kept, up to 500.
  log.tk = null;
  const count = (r) => {
    if (log.tk) for (const x of r) { if (log.tk.length >= 500) break; log.tk.push(x.target);
      if (log.tkr) log.tkr.push([x.type, x.attributeName || '',
        x.type === 'attributes' && x.target.nodeType === 1 && x.oldValue === x.target.getAttribute(x.attributeName)]); }
    log.m += r.length; log.lastM = performance.now();
    let q = 0;
    for (const x of r) if (!ignored(x.target)) q++;
    if (q) { log.q += q; log.lastQ = performance.now(); }
  };
  log.setIgnore = (sels) => { log.ignore = Array.isArray(sels) ? sels.slice(0, 40) : []; };
  const obs = new MutationObserver((r) => { if (log.pause) return; count(r); });
  // Records still pending when a pause starts are the page's: count them.
  // Records taken when it ends are the shot's: drop them.
  const count_ = count;
  log.flush = (count) => { const r = obs.takeRecords();
    if (count && r.length && !log.pause) count_(r); };
  obs.observe(document, { subtree: true, childList: true, attributes: true, characterData: true, attributeOldValue: true });
  const watched = new WeakSet();
  const watchRoot = (root) => { if (watched.has(root)) return; watched.add(root);
    obs.observe(root, { subtree: true, childList: true, attributes: true, characterData: true, attributeOldValue: true }); };
  const attach = Element.prototype.attachShadow;
  Element.prototype.attachShadow = function (init) { const r = attach.call(this, init); watchRoot(r); return r; };
  // Shadow roots a server rendered (<template shadowrootmode>) attach none:
  // the log's reads sweep for open roots not yet watched (review D-04), at
  // most once a second and only after the page changed.
  let sweptAt = -1e9, sweptM = -1;
  log.sweep = () => {
    const now = performance.now();
    if (sweptM === log.m || now - sweptAt < 1000) return;
    sweptAt = now; sweptM = log.m;
    const visit = (r) => { for (const el of r.querySelectorAll('*')) if (el.shadowRoot) { watchRoot(el.shadowRoot); visit(el.shadowRoot); } };
    try { visit(document); } catch (e) {}
  };
  // A short CSS-like path, for describing elements in the log (not identity:
  // stops are identified through CDP).
  const path = (n) => {
    const parts = [];
    for (let c = n, k = 0; c && c.nodeType === 1 && k < 6; c = c.parentElement, k++) {
      if (c.id) { parts.unshift('#' + c.id); break; }
      const p = c.parentElement;
      const same = p ? Array.from(p.children).filter((x) => x.tagName === c.tagName) : [];
      parts.unshift(c.tagName.toLowerCase() + (same.length > 1 ? `:nth-of-type(${same.indexOf(c) + 1})` : ''));
    }
    // Inside a web component: its host's path first, then a space, as the
    // walk names it (step 8: focus dropped inside one must match its host).
    const root = n && n.getRootNode ? n.getRootNode() : null;
    return (root && root.host ? path(root.host) + ' ' : '') + parts.join(' > ');
  };
  // Form submissions (5.D): submit events, and submit()/requestSubmit()
  // calls, which fire no event for submit(). Evidence only; the recorded
  // page answers no request it did not record.
  addEventListener("submit", (e) => {
    log.s.push({ how: "event", trusted: e.isTrusted, css: e.target && e.target.nodeType === 1 ? path(e.target) : null });
  }, true);
  // Whether a page handler cancelled the submission (5.F: a form the page
  // checked and stopped vs one sent to its server). Bubble phase on window
  // runs after the form's own handlers.
  addEventListener("submit", (e) => {
    const last = log.s[log.s.length - 1];
    if (last && last.how === "event") last.prevented = e.defaultPrevented;
  });
  // Native validation (5.F): an invalid event per field the browser blocked.
  log.v = [];
  // A page that cancels it hides the browser's message (custom error UI), so
  // record whether it was cancelled. invalid does not bubble: a listener
  // added on the field now runs after the page's own listeners there.
  // `prevented` stays null when that listener never ran (propagation stopped).
  addEventListener("invalid", (e) => {
    const el = e.target;
    const rec = { css: el && el.nodeType === 1 ? path(el) : null, msg: el && el.validationMessage || "", prevented: null };
    log.v.push(rec);
    if (el && el.addEventListener)
      el.addEventListener("invalid", (ev) => { rec.prevented = ev.defaultPrevented; }, { once: true });
  }, true);
  for (const name of ["submit", "requestSubmit"]) {
    const orig = HTMLFormElement.prototype[name];
    HTMLFormElement.prototype[name] = function (...args) {
      log.s.push({ how: name, trusted: false, css: path(this) });
      return orig.apply(this, args);
    };
  }
  for (const type of ["focusin", "focusout"]) {
    addEventListener(type, (e) => {
      const el = e.composedPath()[0];
      const rel = e.relatedTarget;
      log.f.push({
        type, t: Math.round(performance.now()), tag: el && el.tagName || null, id: el && el.id || null,
        trusted: e.isTrusted, css: el && el.nodeType === 1 ? path(el) : null,
        rel: rel && rel.nodeType === 1 ? path(rel) : null,
        rel_inside: !!(rel && el && el.contains && el.contains(rel)),
      });
      log.lastF = performance.now();
    }, true);
  }
})();"""

_LOG_JS = """() => {
  const l = window.__a11yLog;
  if (!l) return null;
  if (l.sweep) l.sweep();
  const now = performance.now();
  return { m: l.m, q: l.q, f: l.f.length, sinceM: l.lastQ ? now - l.lastQ : 1e9, sinceF: l.lastF ? now - l.lastF : 1e9 };
}"""

_EVENTS_JS = "(from) => (window.__a11yLog ? window.__a11yLog.f.slice(from) : [])"

# Start keeping what changes (INIT_JS `tk`; 4.A's changed region, observe.observe), with the element that
# has focus as the one acted on: the execute check replays Tab to the stop
# before each action, so focus is on it for the click and the keys alike.
TRACK_JS = """() => {
  const l = window.__a11yLog; if (!l) return false;
  let a = document.activeElement;
  while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
  l.tk = []; l.tkr = []; l.tkOwn = a; return true;
}"""

# 4.A 1.21.0 (#135): whether every change the action made was, on an
# element itself positioned over the page (fixed, absolute or sticky), a
# `style` attribute set, or a `class` attribute set to the value it already
# had: a layer following the page's scroll (round 3's SDE "All" list:
# ngx-bootstrap sets its container's class again on each scroll step). Read
# before REGION_JS, which stops keeping. False when nothing changed or
# anything else did.
RESTYLE_JS = """() => {
  const l = window.__a11yLog; if (!l || !l.tk || !l.tkr) return false;
  if (l.flush) l.flush(true);
  if (!l.tkr.length || l.tkr.length !== l.tk.length) return false;
  for (let i = 0; i < l.tk.length; i++) {
    const [type, attr, same] = l.tkr[i], n = l.tk[i];
    if (type !== 'attributes' || !n || n.nodeType !== 1 || !n.isConnected) return false;
    if (!(attr === 'style' || (attr === 'class' && same))) return false;
    const pos = getComputedStyle(n).position;
    if (pos !== 'fixed' && pos !== 'absolute' && pos !== 'sticky') return false;
  }
  return true;
}"""

# The changed region: the lowest element holding every changed element that
# is not the one acted on or inside it; the one acted on when nothing else
# changed. Crosses shadow roots to their hosts. Stops keeping.
REGION_JS = (
    "() => {"
    + PATH_JS
    + """
  const l = window.__a11yLog; if (!l || !l.tk) return null;
  if (l.flush) l.flush(true);
  const own = l.tkOwn, tk = l.tk; l.tk = null; l.tkr = null; l.tkOwn = null;
  const up = (n) => n.parentNode && n.parentNode.nodeType === 11 ? n.parentNode.host : n.parentNode;
  const inside = (e) => { for (let c = e; c; c = up(c)) if (c === own) return true; return false; };
  const els = [];
  for (const n of tk) {
    const e = n.nodeType === 1 ? n : up(n);
    if (e && e.nodeType === 1 && e.isConnected && !(own && inside(e)) && !els.includes(e)) els.push(e);
  }
  if (!els.length) return own && own.nodeType === 1 && own !== document.body ? path(own) : null;
  const chain = (e) => { const a = []; for (let c = e; c && c.nodeType === 1; c = up(c)) a.push(c); return a; };
  let lca = chain(els[0]);
  for (const e of els.slice(1)) { const s = new Set(chain(e)); lca = lca.filter((c) => s.has(c)); }
  return lca.length ? path(lca[0]) : null;
}"""
)

# Element paths, shared by the walk and the scans (4.A) so their paths match.
# Defines seg(n) and path(n); a shadow boundary is a lone space.
# A link's destination (spec 9.A Terms, "Destination"): the
# address it goes to, or '' when it goes nowhere: not http, https, file,
# mailto or tel (javascript:, data:), an empty address or "#", the page
# itself, or a #name no element of the page has (#top always scrolls).
# Used by 4.A's "same place" row (M3) and 9.C's pairing by destination.
DEST_JS = """
  const destHref = (el) => {
    const h = el && el.href && typeof el.href === 'string' ? el.href : '';
    let u;
    try { u = new URL(h); } catch (e) { return ''; }
    if (!['http:', 'https:', 'file:', 'mailto:', 'tel:'].includes(u.protocol)) return '';
    const strip = (x) => x.split('#')[0].replace(/\\/$/, '');
    if (u.protocol.startsWith('http') || u.protocol === 'file:') {
      if (strip(u.href) === strip(location.href)) {
        let f = u.hash.slice(1);
        try { f = decodeURIComponent(f); } catch (e) {}
        if (!f) return '';
        const root = el.getRootNode();
        const has = (root.getElementById ? root.getElementById(f) : null) ||
          document.getElementById(f) || document.getElementsByName(f).length > 0;
        return has || f.toLowerCase() === 'top' ? h : '';
      }
    }
    return h;
  };
"""

# A11y-world helpers. `this` is the element.
_DESCRIBE_FN = (
    "function () {"
    + PATH_JS
    + """
  const r = this.getBoundingClientRect();
  const tag = this.tagName.toLowerCase();
  const role = this.getAttribute('role');
  const COMPOSITE = '[role=menubar],[role=menu],[role=tablist],[role=grid],[role=treegrid],[role=tree],' +
    '[role=listbox],[role=toolbar],[role=radiogroup]';
  let widget = null;
  const host = this.closest(COMPOSITE);
  if (host) widget = path(host);
  else if (tag === 'input' && this.type === 'radio' && this.name) widget = 'radio:' + this.name;
  const type = (this.type || '').toLowerCase();
  // The form control kind: 4.C's J2 (a section that needs input) and 5.D's
  // fields (its spec, Terms) both read it.
  const ROLE_CONTROL = { textbox: 'text', searchbox: 'text', combobox: 'combobox', checkbox: 'checkbox',
    switch: 'switch', radio: 'radio', slider: 'slider', spinbutton: 'spinbutton' };
  let control = null;
  if (role && ROLE_CONTROL[role]) control = ROLE_CONTROL[role];
  else if (tag === 'select') control = this.multiple || this.size > 1 ? 'listbox' : 'select';
  else if (tag === 'textarea') control = 'text';
  else if (tag === 'input') {
    if (type === 'checkbox') control = 'checkbox';
    else if (type === 'radio') control = 'radio';
    else if (type === 'range') control = 'slider';
    else if (['date', 'time', 'datetime-local', 'month', 'week'].includes(type)) control = 'date';
    else if (!['button','submit','reset','image','color','file','hidden'].includes(type)) control = 'text';
  }
  // Chrome focuses the parts of a date or time input (month, day, year, the
  // picker button) one by one, inside the input's own shadow root: they are
  // one control, the input.
  const uaHost = this.getRootNode().host;
  if (uaHost && uaHost.tagName === 'INPUT' && ['date', 'time', 'datetime-local', 'month', 'week'].includes(uaHost.type)) {
    control = 'date';
  }
  const readonly = this.readOnly === true || this.getAttribute('aria-readonly') === 'true';
  const disabled = this.disabled === true || this.getAttribute('aria-disabled') === 'true';
  let group = null;
  if (control === 'date' && uaHost && uaHost.tagName === 'INPUT') group = 'input:' + path(uaHost);
  else if (control === 'radio') {
    const rg = this.closest('[role=radiogroup]');
    group = tag === 'input' && this.name ? 'radio:' + (this.form ? path(this.form) : '') + ':' + this.name
      : (rg ? path(rg) : null);
  }
  const collapsed = this.getAttribute('aria-expanded') === 'false' ||
    (tag === 'summary' && !!this.parentElement && this.parentElement.tagName === 'DETAILS' && !this.parentElement.open);
  // What opens something (reveal.py): a menu or dialog it announces, the
  // region it controls, a tab that is not the selected one.
  const hp = this.getAttribute('aria-haspopup');
  const haspopup = hp && hp !== 'false' ? hp : null;
  const controls = this.getAttribute('aria-controls') || null;
  const tabUnselected = role === 'tab' && this.getAttribute('aria-selected') === 'false';
  // Does the region it controls exist and stay hidden? (aria-controls on a
  // control whose region is already shown, such as the selected tab's panel
  // or a field that updates a total, does not announce hidden content.)
  const ctl = (controls || '').split(/\s+/).filter(Boolean)
    .map((id) => this.ownerDocument.getElementById(id)).filter(Boolean);
  const controlsHidden = ctl.length > 0 && ctl.every((e) => !(e.checkVisibility
    ? e.checkVisibility({ visibilityProperty: true }) : e.getClientRects().length > 0));
  // Inside a <video> or <audio> element's own built-in controls (its user
  // agent shadow root): the browser's player, not page content (reveal.py:
  // never a trigger; Abby, 2026-11-15, step 6g).
  let media = false;
  for (let h = uaHost; h; h = h.getRootNode().host) if (h.tagName === 'VIDEO' || h.tagName === 'AUDIO') { media = true; break; }
  const dlg = this.closest('dialog, [role=dialog], [role=alertdialog]');
  const modal = !!dlg && ((dlg.tagName === 'DIALOG' && dlg.matches(':modal')) || dlg.getAttribute('aria-modal') === 'true');
  return { css: path(this), tag, x: r.x, y: r.y, w: r.width, h: r.height,
           isBody: this === document.body || this === document.documentElement,
           widget, control, readonly, disabled, group, collapsed, modal, haspopup, controls, controlsHidden, tabUnselected, media };
}"""
)

_ACTIVE_FN = "function () { return this.activeElement; }"

# Tabbable candidates in one frame's document and its open shadow roots
# (4.C spec section 2, Setup): natively focusable or tabindex >= 0, not
# disabled, not inert, rendered (not display:none or visibility:hidden).
_INVENTORY_JS = (
    """() => {"""
    + PATH_JS
    + """
  const NATIVE = 'a[href], area[href], button, input:not([type="hidden"]), select, textarea, ' +
    'iframe, frame, summary, audio[controls], video[controls], [contenteditable]:not([contenteditable="false"])';
  const inert = (el) => {
    for (let n = el; n; n = n.parentNode || n.host || null) if (n.nodeType === 1 && n.hasAttribute('inert')) return true;
    return false;
  };
  const rendered = (el) => el.checkVisibility
    ? el.checkVisibility({ visibilityProperty: true }) : el.getClientRects().length > 0;
  const tabindex = (el) => {
    const v = el.getAttribute('tabindex');
    return v !== null && v.trim() !== '' && !isNaN(v) ? parseInt(v, 10) : null;
  };
  // While a modal dialog (showModal) is open, the rest of the page, frames
  // included, cannot take focus: not something Tab should land on.
  const modal = (() => { try { return window.top.document.querySelector('dialog:modal'); } catch (e) { return null; } })();
  const behindModal = (el) => {
    if (!modal) return false;
    for (let n = el; n; n = n.parentNode || n.host || null) if (n === modal) return false;
    return true;
  };
  const candidate = (el) => {
    const ti = tabindex(el);
    if (ti !== null && ti < 0) return false;
    if (!(el.matches(NATIVE) || ti !== null)) return false;
    if (el.tagName === 'SUMMARY' && !(el.parentElement && el.parentElement.tagName === 'DETAILS' &&
        el.parentElement.querySelector(':scope > summary') === el)) return false;
    return !el.matches(':disabled') && !inert(el) && !behindModal(el) && rendered(el);
  };
  // Form fields 5.D completes (its spec, Terms: field), radio groups once;
  // not disabled, not read-only, rendered.
  const FIELD = 'input:not([type=hidden]):not([type=button]):not([type=submit]):not([type=reset]):not([type=image])' +
    ':not([type=color]):not([type=file]), select, textarea, [role=textbox], [role=searchbox], [role=combobox], ' +
    '[role=checkbox], [role=switch], [role=radio], [role=slider], [role=spinbutton]';
  const fieldKey = (el) => {
    if (el.matches('input[type=radio]') && el.name) return 'radio:' + (el.form ? 'f' : '') + el.name;
    return null;
  };
  const ITEMS_MAX = 200, DATEISH = ['date', 'time', 'datetime-local', 'month', 'week'];
  const items = [];
  let count = 0;
  const fields = new Set();
  let n = 0;
  // Tab lands on one radio of a group (the checked one, or the first or last
  // by direction): a group counts once, as `fields` does. A group is the
  // radios of one name in one form (or none) in one document or shadow root.
  const forms = new Map();
  const groupKey = (el, root) => {
    const f = el.form;
    if (f && !forms.has(f)) forms.set(f, forms.size + 1);
    return root.nodeType + ':' + (f ? forms.get(f) : '') + ':' + el.name;
  };
  const walk = (root) => {
    const groups = new Set();
    for (const el of root.querySelectorAll('*')) {
      if (candidate(el)) {
        // `g` names what a stop of this element is identified by when it is
        // not the element's own path: a radio group, or the date input whose
        // parts take focus one by one (Stop.group).
        let g = null, counted = true;
        if (el.matches('input[type=radio]') && el.name) {
          const k = groupKey(el, root);
          if (groups.has(k)) counted = false; else groups.add(k);
          g = 'radio:' + (el.form ? path(el.form) : '') + ':' + el.name;
        } else if (el.tagName === 'INPUT' && DATEISH.includes(el.type)) {
          g = 'input:' + path(el);
        }
        if (counted) {
          count += 1;
          if (items.length <= ITEMS_MAX) {
            const label = (el.getAttribute('aria-label') || el.getAttribute('title') || el.textContent ||
              el.getAttribute('placeholder') || el.getAttribute('name') || '').replace(/\s+/g, ' ').trim().slice(0, 40);
            items.push({ p: path(el), g, l: label, t: el.getAttribute('role') || el.tagName.toLowerCase() +
              (el.tagName === 'INPUT' ? ':' + el.type : '') });
          }
        }
      }
      if (el.matches(FIELD) && !el.matches(':disabled') && !el.readOnly && el.getAttribute('aria-disabled') !== 'true'
          && el.getAttribute('aria-readonly') !== 'true' && !inert(el) && rendered(el)) {
        const k = fieldKey(el);
        fields.add(k || ('#' + (n += 1)));
      }
      if (el.shadowRoot) walk(el.shadowRoot);
    }
  };
  walk(document);
  return { count, fields: fields.size, items: items.length > ITEMS_MAX ? null : items };
}"""
)

_PATH_OF_JS = "(el) => {" + PATH_JS + " return path(el); }"

_NEG_TABINDEX_FRAME_JS = """(el) => {
  const v = el.getAttribute('tabindex');
  return v !== null && v.trim() !== '' && !isNaN(v) && parseInt(v, 10) < 0;
}"""


def tab_press_cap(inventory_size: int) -> int:
    return min(CAP_PER_CANDIDATE * inventory_size + CAP_BASE, CAP_MAX)


@dataclass
class Inventory:
    candidates: int
    unreachable_frames: int = 0
    # Focusable elements inside tabindex=-1 iframes: left out of `candidates`
    # because Tab cannot reach them (V9); reported for 4.A.
    keyboard_unreachable: int = 0
    # Form fields 5.D would complete (radio groups once), every frame read.
    form_fields: int = 0
    # The candidates themselves, one per radio group, past ITEMS_MAX none (the
    # count alone is then all there is): what a coverage rule matches the
    # walk's stops against (walk.walk_coverage).
    items: list[Candidate] | None = field(default_factory=list)


async def dom_inventory(page: Page) -> Inventory:
    inv = Inventory(0)
    for frame in page.frames:
        try:
            got = await frame.evaluate(_INVENTORY_JS)
            n = got["count"]
        except Exception:
            inv.unreachable_frames += 1
            continue
        skipped = False
        f = frame
        chain: list[str] = []  # the iframes' CSS paths, top first (Stop.frame_chain)
        try:
            while f.parent_frame is not None:
                owner = await f.frame_element()
                if await owner.evaluate(_NEG_TABINDEX_FRAME_JS):
                    skipped = True
                    break
                chain.insert(0, await owner.evaluate(_PATH_OF_JS))
                f = f.parent_frame
        except Exception:
            # The frame (or a parent) detached or reloaded mid-read: an embed
            # can do that at any moment. Counted like a frame whose script
            # cannot run (post-round 1 fix 1).
            inv.unreachable_frames += 1
            continue
        inv.form_fields += got["fields"]
        if skipped:
            inv.keyboard_unreachable += n
        else:
            inv.candidates += n
            if inv.items is not None and got.get("items") is not None:
                prefix = " >> ".join(chain)
                inv.items.extend(
                    Candidate(
                        key=" >> ".join([*chain, c["p"]]),
                        group=f"{prefix}|{c['g']}" if c["g"] else None,
                        label=c["l"],
                        kind=c["t"],
                    )
                    for c in got["items"]
                )
                if len(inv.items) > ITEMS_MAX:
                    inv.items = None
            else:
                inv.items = None
    if inv.unreachable_frames:
        inv.items = None  # a frame that could not be read has candidates unlisted
    return inv


_OWN_DOCUMENT_FN = "function () { return this.ownerDocument === document; }"


@dataclass
class _Held:
    """A frame that holds focus, and where it sits in the page."""

    session: CDPSession
    ctx: int
    frame_id: str
    chain: list[str] = field(default_factory=list)
    x: float = 0.0
    y: float = 0.0


class FocusReader:
    """Reads the focused element through CDP, one instance per page load."""

    def __init__(self, context: BrowserContext, page: Page):
        self.context, self.page = context, page
        self._top: CDPSession | None = None
        self._worlds: dict[str, tuple[CDPSession, int]] = {}
        # Frames that run in their own process -> their session (else None).
        self._own: dict[Any, CDPSession | None] = {}

    async def _session_for(self, frame_id: str) -> tuple[CDPSession, int]:
        if frame_id in self._worlds:
            return self._worlds[frame_id]
        if self._top is None:
            self._top = await self.context.new_cdp_session(self.page)
        candidates = [self._top]
        for f in self.page.frames[1:]:  # out-of-process frames have own sessions
            try:
                candidates.append(await self.context.new_cdp_session(f))
            except Exception:
                pass
        for s in candidates:
            try:
                w = await s.send(
                    "Page.createIsolatedWorld",
                    {"frameId": frame_id, "worldName": WORLD},
                )
            except Exception:
                continue
            self._worlds[frame_id] = (s, w["executionContextId"])
            return self._worlds[frame_id]
        raise LookupError(f"no CDP session reaches frame {frame_id}")

    async def call(self, stop: Stop, fn: str, args: list[Any] | None = None) -> Any:
        """Run `fn` (a JS function declaration; `this` is the element) on the
        stop's element in the isolated world, where page script cannot change
        what it sees. Returns its value, or None if the stop cannot be reached."""
        if stop.kind != "element" or stop.unresolved:
            return None
        frame_id, _, backend = stop.key.rpartition(":")
        try:
            session, ctx = await self._session_for(frame_id)
            obj = await session.send(
                "DOM.resolveNode",
                {"backendNodeId": int(backend), "executionContextId": ctx},
            )
            res = await session.send(
                "Runtime.callFunctionOn",
                {
                    "objectId": obj["object"]["objectId"],
                    "functionDeclaration": fn,
                    "arguments": [{"value": a} for a in (args or [])],
                    "returnByValue": True,
                },
            )
            return res["result"].get("value")
        except Exception:
            return None

    async def frames(self) -> list[tuple[str, CDPSession, int]]:
        """(CDP frame ID, session, isolated world) for every frame CDP can
        reach, top first. Frames missing here could not be read."""
        top = await self._top_frame_id()
        tree = (await self._top.send("Page.getFrameTree"))["frameTree"]
        ids: list[str] = []

        def visit(node: dict) -> None:
            ids.append(node["frame"]["id"])
            for c in node.get("childFrames", []):
                visit(c)

        visit(tree)
        out = []
        for fid in [top, *[i for i in ids if i != top]]:
            try:
                s, ctx = await self._session_for(fid)
            except LookupError:
                continue
            out.append((fid, s, ctx))
        return out

    async def call_in(
        self, session: CDPSession, ctx: int, fn: str, args: list[Any] | None = None
    ) -> Any:
        """Run a JS function in a frame's isolated world; returns its value."""
        res = await session.send(
            "Runtime.callFunctionOn",
            {
                "executionContextId": ctx,
                "functionDeclaration": fn,
                "arguments": [{"value": a} for a in (args or [])],
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        if "exceptionDetails" in res:
            raise RuntimeError(str(res["exceptionDetails"].get("text")))
        return res["result"].get("value")

    async def _main_context(self, session: CDPSession, frame_id: str) -> int | None:
        """The page's own (main world) execution context of a frame. Runtime
        reports each existing context when it is enabled, so enable it, take
        the default context of this frame, and disable it again."""
        found: dict[str, int] = {}

        def on_ctx(ev: dict) -> None:
            c = ev.get("context", {})
            aux = c.get("auxData") or {}
            if aux.get("isDefault") and aux.get("frameId"):
                found[aux["frameId"]] = c["id"]

        session.on("Runtime.executionContextCreated", on_ctx)
        try:
            await session.send("Runtime.enable")
            await session.send("Runtime.disable")
        finally:
            session.remove_listener("Runtime.executionContextCreated", on_ctx)
        return found.get(frame_id)

    async def listeners(
        self, session: CDPSession, frame_id: str
    ) -> list[dict[str, Any]]:
        """Event listeners on the nodes of a frame's document (own listeners
        only, by backend node ID; `window` listeners are not included).

        Read from the page's own world: from TOBI's isolated world CDP lists
        none of the listeners the page's scripts added (docs/solutions/
        focus-and-walk.md). A handler on an ancestor that
        serves a child (delegation) is listed on the ancestor only.

        `pierce`: inside open shadow roots too (review D-03: a mouse-only
        control inside a web component was never seen). Chrome also lists
        same-process frames' nodes here; they do not resolve in this frame's
        world, so `mark` skips them and the frame's own read marks them."""
        main = await self._main_context(session, frame_id)
        if main is None:
            raise LookupError(f"no main world for frame {frame_id}")
        doc = await session.send(
            "Runtime.evaluate", {"expression": "document", "contextId": main}
        )
        res = await session.send(
            "DOMDebugger.getEventListeners",
            {"objectId": doc["result"]["objectId"], "depth": -1, "pierce": True},
        )
        return res.get("listeners", [])

    async def mark(
        self, session: CDPSession, ctx: int, backend_ids: list[int], fn: str
    ) -> None:
        """Call `fn` (this = the node) on each backend node in the isolated
        world, e.g. to remember it in a set the world's own scripts can read."""
        for b in backend_ids:
            try:
                obj = await session.send(
                    "DOM.resolveNode",
                    {"backendNodeId": b, "executionContextId": ctx},
                )
                await session.send(
                    "Runtime.callFunctionOn",
                    {"objectId": obj["object"]["objectId"], "functionDeclaration": fn},
                )
            except Exception:
                continue

    async def evaluate_top(self, expression: str) -> Any:
        """Evaluate in the top frame's isolated world."""
        session, ctx = await self._session_for(await self._top_frame_id())
        res = await session.send(
            "Runtime.evaluate",
            {"expression": expression, "contextId": ctx, "returnByValue": True},
        )
        return res["result"].get("value")

    async def ax_top(self, expression: str) -> dict[str, str] | None:
        """Chrome's accessible name and description (its accessibility tree,
        what a screen reader reads) of the element an expression gives in the
        top frame's isolated world. None when there is no such element or
        the tree has no node for it."""
        session, ctx = await self._session_for(await self._top_frame_id())
        res = await session.send(
            "Runtime.evaluate", {"expression": expression, "contextId": ctx}
        )
        oid = res["result"].get("objectId")
        if not oid:
            return None
        try:
            ax = await session.send(
                "Accessibility.getPartialAXTree",
                {"objectId": oid, "fetchRelatives": False},
            )
        finally:
            await session.send("Runtime.releaseObject", {"objectId": oid})
        if not ax.get("nodes"):
            return None
        node = ax["nodes"][0]
        return {
            "name": (node.get("name") or {}).get("value") or "",
            "desc": (node.get("description") or {}).get("value") or "",
        }

    async def _top_frame_id(self) -> str:
        if self._top is None:
            self._top = await self.context.new_cdp_session(self.page)
        tree = await self._top.send("Page.getFrameTree")
        return tree["frameTree"]["frame"]["id"]

    async def read(self) -> tuple[Stop, bool]:
        """(stop, top document hasFocus). After a navigation the cached worlds
        are gone, so they are dropped and the read is retried once."""
        try:
            return await self._read()
        except Exception:
            self._worlds.clear()
            self._own.clear()
            self._top = None
            return await self._read()

    async def _own_sessions(self) -> list[CDPSession]:
        """Sessions of the frames that run in a process of their own (another
        site's, in full Chromium and Chrome), parents before children. Other
        frames have none: Playwright refuses, and that is remembered too."""
        for f in self.page.frames[1:]:
            if f not in self._own:
                try:
                    self._own[f] = await self.context.new_cdp_session(f)
                except Exception:
                    self._own[f] = None
        return [s for f in self.page.frames[1:] if (s := self._own.get(f))]

    async def _frame_with_focus(self) -> _Held | None:
        """The frame of another process that holds focus while the top page
        says it has none and its active element is BODY (#151: after focus has
        left the page once, Chrome can leave the top page like that while Tab
        moves through the frame's controls). None: focus is not in a frame."""
        for session in reversed(await self._own_sessions()):  # deepest first
            try:
                tree = await session.send("Page.getFrameTree")
                frame_id = tree["frameTree"]["frame"]["id"]
                _, ctx = await self._session_for(frame_id)
                if not await self.call_in(
                    session, ctx, "function () { return document.hasFocus(); }"
                ):
                    continue
            except Exception:
                continue  # the frame went away, or cannot be read
            return await self._place(session, ctx, frame_id)
        return None

    async def _place(self, session: CDPSession, ctx: int, frame_id: str) -> _Held:
        """Where a frame sits in the page: its chain of frame elements from
        the top and its offset, as a read from the top down gives them."""
        held = _Held(session, ctx, frame_id)
        top = await self._top_frame_id()
        child = frame_id
        while child != top:
            parent, info = await self._owner(child)
            held.chain.insert(0, info["css"])
            held.x += info["x"]
            held.y += info["y"]
            child = parent
        return held

    async def _owner(self, frame_id: str) -> tuple[str, dict[str, Any]]:
        """(parent frame ID, description) of the element that holds a frame."""
        for session in [self._top, *await self._own_sessions()]:
            try:
                node = await session.send("DOM.getFrameOwner", {"frameId": frame_id})
                tree = (await session.send("Page.getFrameTree"))["frameTree"]
            except Exception:
                continue  # another process's document holds it
            todo = [tree]
            while todo:
                t = todo.pop()
                todo += t.get("childFrames", [])
                try:
                    _, ctx = await self._session_for(t["frame"]["id"])
                    obj = await session.send(
                        "DOM.resolveNode",
                        {
                            "backendNodeId": node["backendNodeId"],
                            "executionContextId": ctx,
                        },
                    )
                    oid = obj["object"]["objectId"]
                    # A node also resolves in the world of another frame of
                    # the same process: ask whether it is in this document.
                    got = []
                    for fn in (_OWN_DOCUMENT_FN, _DESCRIBE_FN):
                        res = await session.send(
                            "Runtime.callFunctionOn",
                            {
                                "objectId": oid,
                                "functionDeclaration": fn,
                                "returnByValue": True,
                            },
                        )
                        got.append(res["result"].get("value"))
                    if got[0] is True:
                        return t["frame"]["id"], got[1]
                except Exception:
                    continue  # not this frame's document
        raise LookupError(f"no element holds frame {frame_id}")

    async def _read(self) -> tuple[Stop, bool]:
        frame_id = await self._top_frame_id()
        session, ctx = await self._session_for(frame_id)
        has_focus = (
            await session.send(
                "Runtime.evaluate",
                {
                    "expression": "document.hasFocus()",
                    "contextId": ctx,
                    "returnByValue": True,
                },
            )
        )["result"]["value"]
        chain: list[str] = []
        offset_x = offset_y = 0.0
        res = await session.send(
            "Runtime.evaluate",
            {"expression": "document.activeElement", "contextId": ctx},
        )
        for _ in range(20):  # frames and shadow roots, deepest first
            obj = res["result"].get("objectId")
            if obj is None:
                break
            node = (
                await session.send(
                    "DOM.describeNode", {"objectId": obj, "depth": 1, "pierce": True}
                )
            )["node"]
            info = (
                await session.send(
                    "Runtime.callFunctionOn",
                    {
                        "objectId": obj,
                        "functionDeclaration": _DESCRIBE_FN,
                        "returnByValue": True,
                    },
                )
            )["result"]["value"]
            roots = node.get("shadowRoots", [])
            if roots:  # open or closed: CDP can read either
                root = await session.send(
                    "DOM.resolveNode",
                    {
                        "backendNodeId": roots[0]["backendNodeId"],
                        "executionContextId": ctx,
                    },
                )
                inner = await session.send(
                    "Runtime.callFunctionOn",
                    {
                        "objectId": root["object"]["objectId"],
                        "functionDeclaration": _ACTIVE_FN,
                    },
                )
                if inner["result"].get("objectId"):
                    res = inner
                    continue
            if node.get("frameId") and node["nodeName"] in ("IFRAME", "FRAME"):
                try:
                    child_session, child_ctx = await self._session_for(node["frameId"])
                except LookupError:
                    return self._unresolved(chain, info), has_focus
                child = await child_session.send(
                    "Runtime.evaluate",
                    {"expression": "document.activeElement", "contextId": child_ctx},
                )
                child_obj = child["result"].get("objectId")
                child_node = (
                    (
                        await child_session.send(
                            "DOM.describeNode", {"objectId": child_obj}
                        )
                    )["node"]
                    if child_obj
                    else None
                )
                child_focus = (
                    await child_session.send(
                        "Runtime.evaluate",
                        {
                            "expression": "document.hasFocus()",
                            "contextId": child_ctx,
                            "returnByValue": True,
                        },
                    )
                )["result"]["value"]
                if child_node is None or (
                    child_node["nodeName"] in ("BODY", "HTML") and not child_focus
                ):
                    # The iframe element itself holds focus (a valid stop).
                    return await self._element(
                        session,
                        ctx,
                        node,
                        info,
                        chain,
                        offset_x,
                        offset_y,
                        frame_id,
                        obj,
                    ), has_focus
                chain.append(info["css"])
                offset_x += info["x"]
                offset_y += info["y"]
                session, ctx, frame_id, res = (
                    child_session,
                    child_ctx,
                    node["frameId"],
                    child,
                )
                continue
            if info["isBody"]:
                if not chain and not has_focus:
                    # The top page alone does not say focus left (4.C Terms:
                    # OUT is focus in the browser's controls).
                    held = await self._frame_with_focus()
                    if held is None:
                        return Stop(kind="OUT", key="OUT"), has_focus
                    session, ctx, frame_id = held.session, held.ctx, held.frame_id
                    chain, offset_x, offset_y = held.chain, held.x, held.y
                    res = await session.send(
                        "Runtime.evaluate",
                        {"expression": "document.activeElement", "contextId": ctx},
                    )
                    continue
                return Stop(kind="BODY", key="BODY", frame_chain=chain), has_focus
            return await self._element(
                session, ctx, node, info, chain, offset_x, offset_y, frame_id, obj
            ), has_focus
        if not has_focus:
            return Stop(kind="OUT", key="OUT"), has_focus
        return Stop(kind="BODY", key="BODY", frame_chain=chain), has_focus

    def _unresolved(self, chain: list[str], info: dict) -> Stop:
        return Stop(
            kind="element",
            key=f"unresolved:{' >> '.join([*chain, info['css']])}",
            frame_chain=chain,
            css_path=info["css"],
            tag=info["tag"],
            unresolved=True,
        )

    async def _element(
        self, session, ctx, node, info, chain, ox, oy, frame_id, obj
    ) -> Stop:
        role = name = None
        try:
            ax = await session.send(
                "Accessibility.getPartialAXTree",
                {"backendNodeId": node["backendNodeId"], "fetchRelatives": False},
            )
            first = ax["nodes"][0]
            role = first.get("role", {}).get("value")
            name = first.get("name", {}).get("value")
        except Exception:
            pass
        box = BoundingBox(
            x=info["x"] + ox, y=info["y"] + oy, width=info["w"], height=info["h"]
        )
        vp = self.page.viewport_size or {"width": 0, "height": 0}
        in_vp = (
            box.width > 0
            and box.x < vp["width"]
            and box.y < vp["height"]
            and (box.x + box.width > 0 and box.y + box.height > 0)
        )
        frame_url = (
            await session.send(
                "Runtime.evaluate",
                {
                    "expression": "location.href",
                    "contextId": ctx,
                    "returnByValue": True,
                },
            )
        )["result"]["value"]
        return Stop(
            kind="element",
            key=f"{frame_id}:{node['backendNodeId']}",
            frame_chain=chain,
            css_path=info["css"],
            tag=info["tag"],
            role=role,
            name=name,
            bounding_box=box,
            in_viewport=in_vp,
            frame_url=frame_url,
            widget=(" >> ".join([*chain, info["widget"]]) if info["widget"] else None),
            control=info.get("control"),
            readonly=bool(info.get("readonly")),
            disabled=bool(info.get("disabled")),
            group=(" >> ".join([*chain, info["group"]]) if info.get("group") else None),
            collapsed=info["collapsed"],
            haspopup=info.get("haspopup"),
            controls=info.get("controls"),
            controls_hidden=bool(info.get("controlsHidden")),
            tab_unselected=bool(info.get("tabUnselected")),
            media=bool(info.get("media")),
            modal=info["modal"],
        )


async def _read_logs(page: Page) -> tuple[int, int, float, float, int]:
    """Total mutations and focus events; ms since the latest mutation outside
    ignored content (the settle rule's) and since the latest focus event; and
    mutations outside ignored content."""
    m = f = q = 0
    since_m = since_f = 1e9
    for frame in page.frames:
        try:
            v = await frame.evaluate(_LOG_JS)
        except Exception:
            continue
        if v:
            m += v["m"]
            q += v.get("q", v["m"])
            f += v["f"]
            since_m = min(since_m, v["sinceM"])
            since_f = min(since_f, v["sinceF"])
    return m, f, since_m, since_f, q


async def _focus_events(page: Page, before: dict[str, int]) -> list[dict[str, Any]]:
    out = []
    for frame in page.frames:
        # Counted by address without its #fragment: a frame whose fragment
        # changes is the same document, and a new key would read every
        # earlier event again (F-06).
        key = frame.url.split("#", 1)[0]
        try:
            events = await frame.evaluate(_EVENTS_JS, before.get(key, 0))
        except Exception:
            continue
        before[key] = before.get(key, 0) + len(events)
        out.extend({**e, "frame": frame.url} for e in events)
    return sorted(out, key=lambda e: e["t"])


_PAUSE_JS = """(on) => { const l = window.__a11yLog; if (!l) return;
  if (on) { l.flush && l.flush(true); l.pause += 1; } else { l.flush && l.flush(false); l.pause = Math.max(0, l.pause - 1); } }"""


async def submissions(page: Page) -> list[dict[str, Any]]:
    """Every form submission logged so far, in every frame (5.D)."""
    out: list[dict[str, Any]] = []
    for frame in page.frames:
        try:
            got = await frame.evaluate(
                "() => (window.__a11yLog ? window.__a11yLog.s.slice() : [])"
            )
        except Exception:
            continue
        out.extend({**g, "frame": frame.url} for g in got or [])
    return out


async def invalid_events(page: Page) -> list[dict[str, Any]]:
    """Every native validation `invalid` event so far, main frame (5.F)."""
    try:
        got = await page.evaluate(
            "() => (window.__a11yLog && window.__a11yLog.v ? window.__a11yLog.v.slice() : [])"
        )
    except Exception:
        return []
    return list(got or [])


async def _pause_log(page: Page, on: bool) -> None:
    for frame in page.frames:
        try:
            await frame.evaluate(_PAUSE_JS, on)
        except Exception:
            continue


async def screenshot(page: Page, **kw: Any) -> bytes:
    """page.screenshot, with the mutation log paused: the tool's own shots
    must not look like the page changing (they used to mark every step of a
    walk with 4.D's images as changed, docs/solutions/time-budget.md)."""
    await _pause_log(page, True)
    try:
        return await page.screenshot(**kw)
    finally:
        await _pause_log(page, False)


async def clip_scrolled(page: Page, rect: list[float], path: str) -> dict[str, Any]:
    """A clip of `rect` (page coordinates, CSS px) when it is not in the
    viewport: scroll the window so it is (instantly, two frames), take the
    clip, scroll back, with the mutation log paused throughout so the walk
    does not read the tool's own scroll as the page changing. Returns
    {"taken": bool, "restored": bool}. Focus is not touched (4.D step 27)."""
    await _pause_log(page, True)
    out = {"taken": False, "restored": False}
    try:
        v = await page.evaluate("[scrollX, scrollY, innerWidth, innerHeight]")
        sx, sy, vw, vh = v
        tx = max(0.0, rect[0] + rect[2] / 2 - vw / 2)
        ty = max(0.0, rect[1] + rect[3] / 2 - vh / 2)
        go = "([x, y]) => window.scrollTo({left: x, top: y, behavior: 'instant'})"
        frames = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"
        await page.evaluate(go, [tx, ty])
        await page.evaluate(frames)
        nx, ny = await page.evaluate("[scrollX, scrollY]")
        clip = {
            "x": rect[0] - nx,
            "y": rect[1] - ny,
            "width": rect[2],
            "height": rect[3],
        }
        if (
            clip["x"] >= 0
            and clip["y"] >= 0
            and clip["x"] + rect[2] <= vw
            and clip["y"] + rect[3] <= vh
        ):
            await page.screenshot(
                path=path, clip=clip, animations="disabled", caret="hide"
            )
            out["taken"] = True
        await page.evaluate(go, [sx, sy])
        await page.evaluate(frames)
        bx, by = await page.evaluate("[scrollX, scrollY]")
        out["restored"] = abs(bx - sx) < 1 and abs(by - sy) < 1
    except Exception:
        pass
    finally:
        await _pause_log(page, False)
    return out


async def settle(page: Page, quiet_ms: int, window_ms: int = SETTLE_MAX_MS) -> bool:
    """Wait per the settle rule: 2 animation frames, then until the DOM has been
    quiet for `quiet_ms`. Returns False if the limit was hit (unsettled)."""
    try:
        await page.evaluate(
            "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"
        )
    except Exception:
        pass
    waited = 0
    while waited < window_ms:
        _, _, since_m, since_f, _ = await _read_logs(page)
        if since_m >= quiet_ms and since_f >= quiet_ms:
            return True
        await page.wait_for_timeout(POLL_MS)
        waited += POLL_MS
    return False


def detect_p1_end(
    steps: list[Step], first_key: str | None
) -> tuple[str, list[str]] | None:
    """P1 end conditions (4.C spec section 2): wrap, stuck or loop."""
    keys = [s.stop.key for s in steps]
    if first_key and "OUT" in keys[:-1] and keys[-1] == first_key:
        return "wrap", []
    if len(keys) >= 3 and keys[-1] == keys[-2] == keys[-3] and keys[-1] != "OUT":
        return "stuck", [keys[-1]]
    for p in range(2, len(keys) // 2 + 1):
        cycle = keys[-p:]
        if keys[-2 * p : -p] == cycle and "OUT" not in cycle and len(set(cycle)) > 1:
            return "loop", sorted(set(cycle))
    return None


@dataclass
class Traversal:
    """One pass from a fresh load: replay `prefix`, then press `key` repeatedly."""

    context: BrowserContext
    page: Page
    quiet_ms: int
    shots_dir: Path | None = None
    rel_base: Path | None = None
    hooks: list[StepHook] = field(default_factory=list)
    # When the load returned (time.monotonic()): steps record their time after
    # it (Step.since_load_s), so a replay can wait as long after its own load.
    loaded_at: float = field(default_factory=time.monotonic)
    reader: FocusReader = field(init=False)
    steps: list[Step] = field(default_factory=list)
    _seen_focus: dict[str, int] = field(default_factory=dict)
    _last_focus_total: int = 0
    _last_mutations: int = 0
    _last_q: int = 0

    def __post_init__(self) -> None:
        self.reader = FocusReader(self.context, self.page)

    async def start(self) -> None:
        await settle(self.page, self.quiet_ms)
        for hook in self.hooks:
            if hasattr(hook, "on_start"):
                await hook.on_start(self)
        m, f, _, _, q = await _read_logs(self.page)
        self._last_mutations, self._last_focus_total, self._last_q = m, f, q
        await _focus_events(self.page, self._seen_focus)

    async def forget_focus_events(self) -> None:
        """Take the focus events logged so far as read, so the next press
        reports only its own (opened.py: the opener's own focus on the
        trigger, and the opening, are not the first Tab's)."""
        await _focus_events(self.page, self._seen_focus)

    async def resync(self) -> None:
        """Take the focus and mutation logs as they are now, after keys were
        pressed outside press() (5.D's observed actions), so the next press
        does not re-read the previous step for a change it did not cause."""
        m, f, _, _, q = await _read_logs(self.page)
        self._last_mutations, self._last_focus_total, self._last_q = m, f, q

    async def press(self, key: str, quick: bool = False) -> Step:
        """Press `key`, settle and read. `quick` (replay prefixes only, see
        replay()) skips the quiet window: two animation frames, then read."""
        # A focus change after the last step was read: re-read that step after
        # the 1,000 ms window (settle rule).
        _, f, _, _, _ = await _read_logs(self.page)
        if self.steps and f != self._last_focus_total:
            prev = self.steps[-1]
            ok = await settle(
                self.page, RERUN_WINDOW_MS, RERUN_WINDOW_MS + SETTLE_MAX_MS
            )
            stop, has_focus = await self.reader.read()
            self.steps[-1] = prev.model_copy(
                update={
                    "stop": stop,
                    "top_has_focus": has_focus,
                    "rerun": True,
                    "unsettled": prev.unsettled or not ok,
                }
            )
            _, self._last_focus_total, _, _, _ = await _read_logs(self.page)
        _count("presses")
        if quick:
            _count("quick")
        if key.startswith("Type:"):
            # Text typed into the focused field, replacing what is there (5.F's
            # wrong values; 4.C replays them to reach an error state).
            await self.page.keyboard.press("Control+A")
            await self.page.keyboard.type(key.removeprefix("Type:"))
        elif key.startswith("Insert:"):
            # The same without selecting first (the digits of a date field).
            await self.page.keyboard.type(key.removeprefix("Insert:"))
        else:
            await self.page.keyboard.press(key)
        settled = await settle(self.page, 0 if quick else self.quiet_ms)
        stop, has_focus = await self.reader.read()
        m, f, _, _, q = await _read_logs(self.page)
        step = Step(
            n=len(self.steps) + 1,
            key=key,
            stop=stop,
            top_url=self.page.url,
            top_has_focus=has_focus,
            open_pages=len(self.context.pages),
            mutations=m - self._last_mutations,
            settle_mutations=q - self._last_q,
            focus_events=await _focus_events(self.page, self._seen_focus),
            unsettled=not settled,
            quick=quick,
            since_load_s=round(time.monotonic() - self.loaded_at, 2),
        )
        self._last_mutations, self._last_focus_total, self._last_q = m, f, q
        self.steps.append(step)
        for hook in self.hooks:
            value = await hook.on_step(self, step)
            if value is not None:
                step.extras[hook.name] = value
        return step

    async def shoot(self, label: str) -> str | None:
        """Viewport screenshot of the current state, attached to the last step.
        Taken only where the spec asks (a trap event), not on every press."""
        if self.shots_dir is None or not self.steps:
            return None
        self.shots_dir.mkdir(parents=True, exist_ok=True)
        path = self.shots_dir / f"{label}-{len(self.steps):04d}.png"
        await screenshot(self.page, path=str(path), animations="disabled")
        rel = path.resolve().relative_to(self.rel_base.resolve()).as_posix()
        self.steps[-1] = self.steps[-1].model_copy(update={"screenshot": rel})
        return rel


def navigated(step: Step, start_url: str, start_pages: int) -> bool:
    """Top-level navigation, reload or a new page (the fragment is ignored)."""
    return (
        step.top_url.split("#")[0] != start_url.split("#")[0]
        or step.open_pages > start_pages
    )


def detect_continuation(
    steps: list[Step], first_key: str | None
) -> tuple[str, list[str]] | None:
    """End of a continuation from a stop mid-page: OUT means traversal got past
    the rest of the page (a wrap); otherwise P1's stuck and loop conditions."""
    if steps and steps[-1].stop.kind == "OUT":
        return "wrap", []
    return detect_p1_end(steps, None)


NewPage = Callable[[], Awaitable[tuple[BrowserContext, Page]]]


class StepHook(Protocol):
    """Extra evidence a check asks the walk to collect at every step (a walk
    extra). Called after the step is settled and read; the return value is
    stored in step.extras[name]. Collects facts only, never outcomes."""

    name: str

    async def on_step(self, t: Traversal, step: Step) -> Any: ...


Detector = Callable[[list[Step], str | None], tuple[str, list[str]] | None]


@dataclass
class Session:
    """A fresh page load with a Traversal, for passes and probes."""

    traversal: Traversal
    inventory: Inventory
    start_url: str
    start_pages: int
    failed_requests: list[str] = field(default_factory=list)

    @property
    def page(self) -> Page:
        return self.traversal.page

    async def close(self) -> None:
        # A fresh context per load: pages can keep state (localStorage, cookies)
        # that would make the next "fresh" load differ.
        await self.traversal.context.close()


async def open_session(
    new_page: NewPage,
    quiet_ms: int,
    shots_dir: Path | None = None,
    rel_base: Path | None = None,
    hooks: list[StepHook] | None = None,
) -> Session:
    _count("loads")
    context, page = await new_page()
    loaded_at = time.monotonic()
    # Step 23: the inventory (and P1's and P2's press caps from it) is taken
    # once the page has drawn itself.
    await wait_drawn(page, note_cut=True)
    inv = await dom_inventory(page)
    t = Traversal(context, page, quiet_ms, shots_dir, rel_base, list(hooks or []))
    t.loaded_at = loaded_at
    await t.start()
    s = Session(t, inv, page.url, len(context.pages))
    # Requests the recorded page cannot answer (infinite-scroll sign, V10).
    page.on("requestfailed", lambda r: s.failed_requests.append(r.url))
    return s


class WalkTooLong(Exception):  # noqa: N818 (a stop, not a failure)
    """P1's pace shows the walk cannot end before the run's deadline (4.C spec
    section 2, Run limits). Nothing is tested: the run is refused."""

    def __init__(self, candidates: int, presses: int, estimate_s: float):
        self.candidates, self.presses, self.estimate_s = candidates, presses, estimate_s
        super().__init__(f"walk estimate {estimate_s:.0f} s")


@dataclass(frozen=True)
class Cap:
    """A check's limit on items in the DOM inventory (5.D: FIELD_MAX form
    fields). Over it, the run stops before testing (4.C spec section 2, Run
    limits) instead of leaving most of the items unchecked."""

    attr: str  # Inventory attribute, e.g. "form_fields"
    limit: int
    seconds_each: float  # measured cost per item, for the time estimate
    test: str  # TT test ID, e.g. "5.D"
    noun: str  # plain words, e.g. "form fields"


class TooManyItems(WalkTooLong):
    """More items than a check's cap; nothing is tested."""

    def __init__(self, cap: Cap, count: int, candidates: int, estimate_s: float):
        self.cap, self.count = cap, count
        super().__init__(candidates, 0, estimate_s)


# A press's cost before any pace is measured (Linux, headless; ~0.2-0.4 s with
# the walk's extras), for the estimate of a run refused at its first load.
DEFAULT_PRESS_S = 0.3

# Early stop: after PACE_WARM presses, P1's pace times the inventory (or the
# presses so far, if more) times WALK_FACTOR (P2 costs about half of P1: 4.D's
# images are taken in P1) must end before the deadline.
PACE_WARM = 20
WALK_FACTOR = 1.5


@dataclass
class Pace:
    deadline: float
    started: float | None = None
    caps: list[Cap] = field(default_factory=list)

    def check(
        self, presses: int, candidates: int, inv: Inventory | None = None
    ) -> None:
        now = time.monotonic()
        if self.started is None:
            self.started = now
            for cap in self.caps:  # known at the first load: stop at once
                count = getattr(inv, cap.attr, 0) if inv is not None else 0
                if count > cap.limit:
                    walk = DEFAULT_PRESS_S * candidates * WALK_FACTOR
                    raise TooManyItems(
                        cap, count, candidates, walk + count * cap.seconds_each
                    )
            return
        if presses < PACE_WARM:
            return
        n = max(candidates, presses)
        estimate = (now - self.started) / presses * n * WALK_FACTOR
        if self.started + estimate > self.deadline:
            raise WalkTooLong(n, presses, estimate)


@dataclass
class ReplayPlan:
    """What the walk saw at each press of each pass, for replays to its stops
    (4.C spec section 2, settle rule): where focus went (path key) and whether
    the press was quiet (it changed nothing a replay could depend on)."""

    passes: dict[str, list[tuple[str, bool]]] = field(default_factory=dict)

    @classmethod
    def of(cls, *passes: PassResult) -> ReplayPlan:
        plan = cls()
        for p in passes:
            if p.steps and p.steps[0].key not in plan.passes:
                plan.passes[p.steps[0].key] = [
                    (st.stop.path_key, _quiet(st, p)) for st in p.steps
                ]
        return plan

    def flags(self, keys: list[str]) -> list[bool]:
        """Which presses of `keys` may be quick: within the leading run of one
        pass's key, those the walk saw quiet, except the run's last press (the
        stop the replay goes to is always read after the full settle)."""
        if not keys or keys[0] not in self.passes:
            return [False] * len(keys)
        seen = self.passes[keys[0]]
        run = 0
        while run < len(keys) and run < len(seen) and keys[run] == keys[0]:
            run += 1
        return [j < run - 1 and seen[j][1] for j in range(len(keys))]

    def expect(self, keys: list[str], j: int) -> str | None:
        seen = self.passes.get(keys[0]) if keys else None
        if seen is None or j >= len(seen) or any(k != keys[0] for k in keys[: j + 1]):
            return None
        return seen[j][0]


def _quiet(step: Step, p: PassResult) -> bool:
    return (
        step.stop.kind == "element"
        and (step.mutations if step.settle_mutations is None else step.settle_mutations)
        == 0
        and not step.rerun
        and not step.unsettled
        and not navigated(step, p.start_url, p.start_pages)
    )


async def replay(
    new_page: NewPage,
    quiet_ms: int,
    keys: list[str],
    plan: ReplayPlan | None = None,
    shots_dir: Path | None = None,
    rel_base: Path | None = None,
    hooks: list[StepHook] | None = None,
) -> Session:
    """A fresh load with `keys` pressed: a replay to a stop the walk reached.
    With a plan, prefix presses the walk saw quiet are quick (no quiet window);
    the last press is fully settled. If any press so far was quick and focus
    is not where the walk had it, the replay is redone with every press
    settled, so a quick press never changes where the replay ends."""
    flags = plan.flags(keys) if plan is not None else [False] * len(keys)

    async def run(quick: bool) -> Session | None:
        s = await open_session(new_page, quiet_ms, shots_dir, rel_base, hooks)
        try:
            for j, k in enumerate(keys):
                q = quick and flags[j]
                step = await s.traversal.press(k, quick=q)
                want = plan.expect(keys, j) if quick else None
                if (
                    want is not None
                    and step.stop.path_key != want
                    and any(flags[: j + 1])
                ):
                    await s.close()
                    return None
        except BaseException:
            await s.close()
            raise
        return s

    if any(flags):
        s = await run(True)
        if s is not None:
            return s
        _count("slow_redos")
    return await run(False)


async def drive(
    s: Session,
    key: str,
    cap: int,
    detector: Detector = detect_p1_end,
    deadline: float | None = None,
    pace: Pace | None = None,
) -> tuple[str, list[str], list[Step]]:
    """Press `key` until the detector ends it, navigation, the cap or the
    deadline (time.monotonic()). Returns (end, trap stop keys, own steps).
    `pace` (P1 only) raises WalkTooLong as soon as the walk cannot finish."""
    start = len(s.traversal.steps)
    first_key = None
    for _ in range(cap):
        if deadline is not None and time.monotonic() > deadline:
            return "time", [], s.traversal.steps[start:]
        if pace is not None:
            pace.check(
                len(s.traversal.steps) - start, s.inventory.candidates, s.inventory
            )
        step = await s.traversal.press(key)
        own = s.traversal.steps[start:]
        if navigated(step, s.start_url, s.start_pages):
            return "navigation", [], own
        if first_key is None and step.stop.kind == "element":
            first_key = step.stop.key
        hit = detector(own, first_key)
        if hit:
            return hit[0], hit[1], own
    return "cap", [], s.traversal.steps[start:]


async def run_pass(
    name: str,
    new_page: NewPage,
    key: str,
    quiet_ms: int,
    deadline: float | None = None,
    shots_dir: Path | None = None,
    rel_base: Path | None = None,
    cap: int | None = None,
    hooks: list[StepHook] | None = None,
    pace: Pace | None = None,
    shot_label: str | None = None,
    count_after_s: float = 0.0,
) -> PassResult:
    """Fresh load, then press `key` until a wrap, a trap event, navigation, the
    cap or the deadline. A trap event gets one screenshot (named by
    `shot_label`, default `name`). The end inventory is read no sooner than
    `count_after_s` after the load (step 22: a page that draws its controls
    after load, counted when the pass ended, shows what the walk missed)."""
    loaded = time.monotonic()
    s = await open_session(new_page, quiet_ms, shots_dir, rel_base, hooks)
    cap = cap if cap is not None else tab_press_cap(s.inventory.candidates)
    base = dict(
        name=name,
        keys=[],
        cap=cap,
        inventory=s.inventory.candidates,
        form_fields=s.inventory.form_fields,
        start_url=s.start_url,
        start_pages=s.start_pages,
    )
    try:
        end, trap, _ = await drive(s, key, cap, detect_p1_end, deadline, pace)
        if end in ("stuck", "loop"):
            await s.traversal.shoot(shot_label or name)
        wait = count_after_s - (time.monotonic() - loaded)
        if deadline is not None:
            wait = min(wait, deadline - time.monotonic())
        if wait > 0:
            await asyncio.sleep(wait)
        end_inv = await dom_inventory(s.page)
        return PassResult(
            steps=s.traversal.steps,
            end=end,
            trap=trap,
            failed_requests=len(s.failed_requests),
            inventory_end=end_inv.candidates,
            inventory_end_items=end_inv.items,
            form_fields_end=end_inv.form_fields,
            **base,
        )
    except WalkTooLong:
        raise
    except Exception as exc:  # record and stop; never guess
        return PassResult(steps=s.traversal.steps, end="error", error=repr(exc), **base)
    finally:
        await s.close()


# Visible text of every frame (comments, <title> and hidden text are not in
# innerText). Evidence for J1 and J2; page text is never instructions.
# The page's text, then the text of each open shadow root at any depth, once
# each (innerText leaves shadow roots out: the grid's NEW-1, 4.B's timing
# instructions inside a web component; part D).
_TEXT_JS = (
    "() => {"
    + JSLIB
    + """
  if (!document.body) return '';
  const parts = [document.body.innerText];
  for (const r of J.roots()) {
    if (r === document) continue;
    for (const el of r.children) if (el.innerText && el.innerText.trim()) parts.push(el.innerText);
  }
  return parts.join('\\n\\n');
}"""
)


async def page_text(page: Page) -> list[dict[str, str]]:
    out = []
    for frame in page.frames:
        try:
            text = await frame.evaluate(_TEXT_JS)
        except Exception:
            continue
        if text.strip():
            out.append({"source": frame.url, "text": text})
    return out


# Mouse bypass (4.C spec section 6): a visible, non-interactive text spot just
# after the trap in DOM order. `paths` are top-document CSS paths of the trap
# (for a trap inside a frame, the top-level iframe element).
_BYPASS_JS = """(paths) => {
  // A shadow boundary is a lone space (not part of ' > '); use the host there.
  const find = (p) => { try { return document.querySelector(p) || document.querySelector(p.split(/(?<!>) (?!>)/)[0]); } catch (e) { return null; } };
  const els = paths.map(find).filter(Boolean);
  if (!els.length) return null;
  const last = els.reduce((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? b : a));
  const INTERACTIVE = 'a, button, input, select, textarea, summary, label, [tabindex], [contenteditable], [role=button], [role=link]';
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  walker.currentNode = last;
  let n = walker.nextNode();
  while (n && last.contains(n)) n = walker.nextNode();
  for (; n; n = walker.nextNode()) {
    if (!n.textContent.trim() || n.parentElement.closest(INTERACTIVE)) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    const r = range.getClientRects()[0];
    if (r && r.width > 0 && r.height > 0) return { x: r.x + Math.min(r.width / 2, 5), y: r.y + r.height / 2 };
  }
  return null;
}"""

# Fallback: script focus() on the next tabbable element after the trap.
_FOCUS_NEXT_JS = """(paths) => {
  // A shadow boundary is a lone space (not part of ' > '); use the host there.
  const find = (p) => { try { return document.querySelector(p) || document.querySelector(p.split(/(?<!>) (?!>)/)[0]); } catch (e) { return null; } };
  const els = paths.map(find).filter(Boolean);
  if (!els.length) return false;
  const last = els.reduce((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? b : a));
  const all = Array.from(document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]'))
    .filter((e) => e.tabIndex >= 0 && !e.disabled && e.checkVisibility());
  const next = all.find((e) => last.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING && !last.contains(e));
  if (!next) return false;
  next.focus();
  return true;
}"""


async def bypass(page: Page, top_paths: list[str]) -> str | None:
    """Click past the trap; fall back to script focus(). Returns "click",
    "focus" (fallback, logged), or None if neither was possible."""
    point = await page.evaluate(_BYPASS_JS, top_paths)
    if point:
        await page.mouse.click(point["x"], point["y"])
        return "click"
    if await page.evaluate(_FOCUS_NEXT_JS, top_paths):
        return "focus"
    return None
