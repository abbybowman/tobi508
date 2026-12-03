"""Who moved focus: the page by itself, or the action (5.D spec, Terms, 1.16.0).

A script added before the page's own (`CAUSE_JS`, on the loads a check opens
with `RunContext.open_traced`) tags the work a page schedules with where it
started, and logs each call that moves focus (`focus()`, a dialog's `show()`
or `showModal()`) with that tag:

- ``page#k``: work the page scheduled before the action began (a timer, an
  animation frame, a promise or a listener for a page event set while it
  loaded, and anything those started), with no key press behind it;
- ``user:N``: started by trusted user event number N (a key, input, change,
  focus change or click) or by anything that event's handlers started;
- ``interval:<tag>``: a `setInterval` callback, or a `setTimeout` one that
  schedules itself again (a poll can read the field, or a value its handlers
  set);
- ``unknown``: ambient code after the action began that cannot be traced
  (code resumed by ``await``, a reply from the server, an observer).

`mark` starts an action: user events from then on are the action's, and code
that cannot be traced is unknown. A page chain that reads a field's value (or
builds `FormData`) after the mark is no longer the page's own: a timer can
poll the field. Facts only; 5.D's rows decide what they mean.

Round 1 p06 (Artemis III, #167): a "Was this page helpful?" pop-up opens 5 s
after load on one load in ten (the site's own `Math.random() < 0.1`) and
takes focus; its `focus()` call is tagged ``page#k``.
"""

from __future__ import annotations

from typing import Any

from tobi508.jslib import PATH_JS

CAUSE_JS = (
    "(() => {\n"
    "  if (window.__tobiCause) return;\n"
    + PATH_JS
    + r"""
  const W = window;
  const st = { cur: "page", seq: 0, actionSeq: null, markT: null, n: 0,
    focus: [], read: {}, layers: null };
  W.__tobiCause = st;
  const ambient = () => (st.actionSeq === null ? "page" : "unknown");
  const own = () => (st.cur === "page" ? "page#" + (++st.n) : st.cur);
  const oST = W.setTimeout, oSI = W.setInterval, oRAF = W.requestAnimationFrame;
  const run = (tag, fn, self, args) => {
    const prev = st.cur, prevFn = st.fn; st.cur = tag; st.fn = fn;
    try { return fn.apply(self, args); } finally { st.cur = prev; st.fn = prevFn; }
  };
  const wrap = (fn, tag) => (typeof fn !== "function" ? fn
    : function (...a) { return run(tag, fn, this, a); });
  // A timer that schedules its own callback again is a poll, like an interval.
  const poll = (fn) => fn === st.fn && !st.cur.startsWith("interval:")
    && st.cur !== "unknown";
  W.setTimeout = function (fn, ms, ...a) {
    return oST.call(W, wrap(fn, poll(fn) ? "interval:" + st.cur : own()), ms, ...a);
  };
  W.setInterval = function (fn, ms, ...a) {
    const t = st.cur.startsWith("interval:") ? st.cur : "interval:" + own();
    return oSI.call(W, wrap(fn, t), ms, ...a);
  };
  if (oRAF) W.requestAnimationFrame = function (fn) {
    return oRAF.call(W, wrap(fn, own()));
  };
  const oThen = Promise.prototype.then;
  Promise.prototype.then = function (a, b) {
    const t = own(); return oThen.call(this, wrap(a, t), wrap(b, t));
  };
  // Listeners: during a trusted user event, the event's own tag; for events
  // code dispatches, and other trusted events fired inside a user event
  // (a submit from requestSubmit), whatever is running; for other trusted
  // events (a transition's end, an image's load) before the action began,
  // the tag when the listener was added, and after it, unknown: the action
  // may have caused them.
  const tagFor = (e, regTag) => {
    if (!e || !e.isTrusted || USER.has(e.type)) return st.cur;
    if (st.cur.startsWith("user:")) return st.cur;
    return st.actionSeq === null ? regTag : "unknown";
  };
  const USER = new Set(["keydown", "keyup", "keypress", "beforeinput", "input",
    "change", "focus", "blur", "focusin", "focusout", "mousedown", "mouseup",
    "click", "pointerdown", "pointerup", "compositionend"]);
  const map = new WeakMap();
  const ET = EventTarget.prototype;
  const oAdd = ET.addEventListener, oRem = ET.removeEventListener;
  ET.addEventListener = function (type, fn, opt) {
    if (typeof fn !== "function") return oAdd.call(this, type, fn, opt);
    let w = map.get(fn);
    if (!w) {
      const regTag = own();
      w = function (e) { return run(tagFor(e, regTag), fn, this, [e]); };
      map.set(fn, w);
    }
    return oAdd.call(this, type, w, opt);
  };
  ET.removeEventListener = function (type, fn, opt) {
    return oRem.call(this, type, (fn && map.get(fn)) || fn, opt);
  };
  // A trusted user event sets the tag for its whole dispatch (inline on*
  // handlers too); a task after it puts the ambient tag back.
  for (const type of USER) {
    oAdd.call(W, type, (e) => {
      if (!e.isTrusted) return;
      st.seq += 1; st.cur = "user:" + st.seq;
      oST.call(W, () => { st.cur = ambient(); }, 0);
    }, true);
  }
  // A page chain that reads a field after the action began may be a poll.
  const noteRead = () => {
    if (st.actionSeq !== null && !st.cur.startsWith("user:")) st.read[st.cur] = true;
  };
  for (const [C, props] of [[HTMLInputElement, ["value", "checked", "valueAsNumber"]],
    [HTMLTextAreaElement, ["value"]],
    [HTMLSelectElement, ["value", "selectedIndex"]]]) {
    for (const p of props) {
      const d = Object.getOwnPropertyDescriptor(C.prototype, p);
      if (!d || !d.get) continue;
      Object.defineProperty(C.prototype, p, { ...d,
        get() { noteRead(); return d.get.call(this); } });
    }
  }
  if (W.FormData) {
    const FD = W.FormData;
    W.FormData = function (...a) { noteRead(); return new FD(...a); };
    W.FormData.prototype = FD.prototype;
  }
  const log = (name) => function (target, fn, args) {
    st.focus.push({ how: name, css: path(target), tag: st.cur, read: !!st.read[st.cur],
      t: Math.round(performance.now()) });
    return fn.apply(target, args);
  };
  for (const [proto, name] of [[HTMLElement.prototype, "focus"],
    [SVGElement.prototype, "focus"], [HTMLDialogElement.prototype, "showModal"],
    [HTMLDialogElement.prototype, "show"]]) {
    const fn = proto[name];
    if (typeof fn !== "function") continue;
    const rec = log(name);
    proto[name] = function (...a) { return rec(this, fn, a); };
  }
  // Layers shown when the action began: dialogs and positioned boxes.
  const LAYER = "dialog, [role=dialog], [role=alertdialog], [aria-modal=true]";
  const isLayer = (el) => {
    if (el.matches(LAYER)) return true;
    const p = getComputedStyle(el).position;
    return p === "fixed" || p === "sticky" || p === "absolute";
  };
  const visible = (el) => (el.checkVisibility
    ? el.checkVisibility({ visibilityProperty: true })
    : el.getClientRects().length > 0);
  st.mark = () => {
    st.actionSeq = st.seq + 1; st.cur = "unknown"; st.read = {};
    st.markT = Math.round(performance.now());
    const shown = new Set();
    for (const el of document.querySelectorAll("*")) {
      if (isLayer(el) && visible(el)) shown.add(el);
    }
    st.layers = shown;
    return { n: st.focus.length, seq: st.actionSeq };
  };
  // The layer the focused element is in (its nearest dialog or positioned
  // ancestor, the outermost such one that is new), and whether it was shown
  // when the action began.
  st.layerOf = () => {
    let a = document.activeElement;
    while (a && a.shadowRoot && a.shadowRoot.activeElement) {
      a = a.shadowRoot.activeElement;
    }
    if (!a || a === document.body || a === document.documentElement) return null;
    let nearest = null, outerNew = null;
    const up = (el) => el.parentElement || el.getRootNode().host || null;
    for (let el = a; el && el.nodeType === 1; el = up(el)) {
      if (!isLayer(el)) continue;
      const isNew = !(st.layers && st.layers.has(el));
      if (!nearest) nearest = { css: path(el), new: isNew };
      if (isNew) outerNew = { css: path(el), new: true };
    }
    return outerNew || nearest;
  };
})();"""
)

MARK_JS = "() => (window.__tobiCause ? window.__tobiCause.mark() : null)"
CALLS_JS = "(n) => (window.__tobiCause ? window.__tobiCause.focus.slice(n) : null)"
LAYER_JS = "() => (window.__tobiCause ? window.__tobiCause.layerOf() : null)"


def who(call: dict[str, Any], action_seq: int) -> str:
    """ "page", "action" or "unknown" for one logged focus call (Terms, who
    moved focus). An arrival key (before the action) is not the action's,
    and not the page's own either."""
    tag = str(call.get("tag") or "")
    if tag.startswith("page#") and not call.get("read"):
        return "page"
    if tag.startswith("user:"):
        try:
            n = int(tag.split(":", 1)[1])
        except ValueError:
            return "unknown"
        return "action" if n >= action_seq else "unknown"
    return "unknown"


async def mark(page) -> dict[str, Any] | None:
    """Start an action; None on a load without the script (or a page that
    left)."""
    try:
        return await page.evaluate(MARK_JS)
    except Exception:
        return None


async def calls(page, start: dict[str, Any] | None) -> list[dict[str, Any]] | None:
    """The focus calls since `mark`, each with `by` (who moved focus); None
    when they could not be read (the page left, no script)."""
    if not start:
        return None
    try:
        got = await page.evaluate(CALLS_JS, start["n"])
    except Exception:
        return None
    if got is None:
        return None
    return [{**c, "by": who(c, start["seq"])} for c in got]


async def layer(page) -> dict[str, Any] | None:
    """The layer focus is in now, and whether it was shown when the action
    began; None when focus is in no layer or it could not be read."""
    try:
        return await page.evaluate(LAYER_JS)
    except Exception:
        return None
