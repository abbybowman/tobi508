"""What a control's own code says using it does, read without using it (spec
9c-consistent-identification.md section 2, *Read*, R1 to R5). Facts only, in
the words of `press.press`, so that a control read on one page can match one
clicked on another. Whatever these rules do not settle is left to a click.

The code is the page's: it is searched for a few words, never run and never
shown to a judge."""

from __future__ import annotations

import re
from typing import Any

from tobi508.press import SHOWN_MAX, TEXTS_FN

# window.__a11yMarked (t9c.MARK_JS) -> per element: null, or the rule, what it
# would show or the address it holds, and the scripts set on it.
READ_JS = (
    "(ks) => {"
    + TEXTS_FN
    + """
  const clean = (s) => (s || '').replace(/\\s+/g, ' ').trim();
  const shownNow = (e) => e.checkVisibility({ visibilityProperty: true, opacityProperty: true });
  // Hidden in its own right, so still hidden once `root` is opened.
  const stays = (root) => (e) => {
    for (let x = e; x && x !== root; x = x.parentElement) {
      const s = getComputedStyle(x), up = getComputedStyle(x.parentElement);
      if (s.display === 'none' || s.opacity === '0' || (s.visibility !== 'visible' && up.visibility === 'visible')) return false;
      if (x.parentElement.tagName === 'DETAILS' && !x.parentElement.open && x.tagName !== 'SUMMARY') return false;
    }
    return true;
  };
  const content = (root) => textsIn([root], stays(root));
  const NAMES = ['aria-controls', 'popovertarget', 'data-bs-target', 'data-target'];
  // "" when it names none, or something that is not one id.
  const names = (e) => { for (const n of NAMES) { const v = clean(e.getAttribute(n)); if (v) return (n.startsWith('data-') ? /^#?[^\\s.#>,\\[\\]]+$/ : /^\\S+$/).test(v) ? v.replace(/^#/, '') : ''; } return ''; };
  const after = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
  // The element it names. Where several have that id, its own is the next one,
  // when controls and elements take turns; otherwise null.
  const named = (el) => {
    const id = names(el), root = el.getRootNode(); if (!id) return null;
    const all = Array.from(root.querySelectorAll('[id="' + CSS.escape(id) + '"]'));
    if (all.length < 2) return all[0] || null;
    const t = all.find((x) => after(el, x)); if (!t) return null;
    const rivals = Array.from(root.querySelectorAll(NAMES.map((n) => '[' + n + ']').join(','))).filter((x) => x !== el && names(x) === id);
    if (rivals.some((x) => after(el, x) && after(x, t))) return null;
    const before = rivals.filter((x) => after(x, el)).pop();
    return before && !all.some((x) => after(before, x) && after(x, el)) ? null : t;
  };
  // Scripts set on the control, or on a container for it by name (jQuery).
  const scripts = (el) => {
    const o = [el.getAttribute('onclick') || '']; const jq = window.jQuery; let own = false;
    if (jq && jq._data) for (let x = el; x; x = x.parentElement || (x === document.documentElement ? document : null)) {
      for (const h of (jq._data(x, 'events') || {}).click || []) {
        let hit = x === el && !h.selector; if (h.selector) { try { const c = el.closest(h.selector); hit = !!c && c !== x; } catch (e) {} }
        if (hit) { o.push(String(h.handler)); own = own || x === el; }
      }
      if (x === document) break;
    }
    for (const k of Object.keys(el)) {
      if (k.startsWith('__reactProps') && el[k] && el[k].onClick) o.push(String(el[k].onClick));
      if (k.endsWith('_vei') && el[k] && el[k].onClick) o.push(String(el[k].onClick.value));
    }
    return { text: o.filter(Boolean), jquery: own };
  };
  const one = (el) => {
    const a = (n) => clean(el.getAttribute(n)), tog = a('data-bs-toggle') || a('data-toggle');
    if (tog === 'dropdown') {
      const m = el.parentElement.querySelectorAll('.dropdown-menu');
      return m.length === 1 && !shownNow(m[0]) ? { rule: 'R2', shows: content(m[0]) } : null;
    }
    if (tog === 'popover' || (tog === 'tooltip' && /focus|click/.test(a('data-bs-trigger')))) {
      const d = document.createElement('div');  // not in the page: nothing in it loads or runs
      const put = (s) => { if (!s) return; if (a('data-bs-html') === 'true') d.append(...new DOMParser().parseFromString(s, 'text/html').body.childNodes); else d.append(s); };
      put(a('data-bs-title')); put(a('data-bs-content'));
      return { rule: 'R3', shows: textsIn([d], () => true) };
    }
    const t = named(el);
    if (el.hasAttribute('data-bs-slide-to')) {
      const s = t && t.querySelectorAll('.carousel-item')[Number(a('data-bs-slide-to'))];
      return s ? { rule: 'R4', shows: content(s) } : null;
    }
    const tab = el.getAttribute('role') === 'tab';
    const opens = tab || a('aria-expanded') === 'false' || el.hasAttribute('popovertarget') || ['collapse', 'offcanvas', 'modal'].includes(tog);
    if (t && opens) {
      const on = tab && a('aria-selected') === 'true';
      // Inside something else that is hidden, opening it shows nothing. A bar
      // that holds both (shown once the page is scrolled) hides them alike.
      let both = t.parentElement; while (both && !both.contains(el)) both = both.parentElement;
      if (t.contains(el) || !both || !stays(both)(t.parentElement)) return null;
      if (on !== shownNow(t)) return null;
      return { rule: 'R1', shows: content(t) };
    }
    const held = Array.from(el.attributes).filter((x) => x.name.startsWith('data-') && /^https?:\\/\\/\\S+$/.test(x.value.trim()));
    return held.length === 1 ? { rule: 'R5', attr: held[0].name, held: held[0].value.trim() } : null;
  };
  return ks.map((k) => { const el = window.__a11yMarked[k], r = one(el); return r && { ...r, scripts: scripts(el) }; });
}"""  # noqa: E501
)

COPIES = re.compile(r"clipboard\s*\.\s*write|execCommand\(\s*['\"`]copy", re.I)
# Words of a script that does more than show what is on the page.
ASKS = re.compile(
    r"\bfetch\s*\(|XMLHttpRequest|\.(?:ajax|load|getJSON|getScript)\s*\("
    r"|(?:\$|jQuery)\.(?:get|post)\s*\(|sendBeacon"
    r"|(?:window|self)\.open\s*\(|location\s*(?:\.\s*href\s*)?=(?!=)"
    r"|location\s*\.\s*(?:assign|replace|reload)\s*\(|history\s*\.\s*\w+State"
    r"|\.(?:submit|requestSubmit|print|share)\s*\(|(?<![\w.])print\s*\(",
    re.I,
)
# jQuery's own listener: what it calls is read from jQuery instead.
WRAPPER = re.compile(r"\.event\.dispatch|\.event\.triggered")


def settled(r: dict[str, Any] | None, native: list[str]) -> dict[str, Any] | None:
    """One READ_JS result and the click listeners set on that element ->
    {"rule", "shows"} or {"rule", "did"}, or None: a click has to say."""
    if r is None:
        return None
    own = r["scripts"]["text"] + [x for x in native if not WRAPPER.search(x)]
    hidden = any(WRAPPER.search(x) for x in native) and not r["scripts"]["jquery"]
    if hidden or any(ASKS.search(x) for x in own):
        return None
    if r["rule"] == "R5":
        camel = re.sub(r"-(\w)", lambda m: m[1].upper(), r["attr"][5:])
        near = [x for x in own if COPIES.search(x)]
        if not any(r["attr"][5:] in x or camel in x for x in near):
            return None
        return {"rule": "R5", "did": [["copy", r["held"]]]}
    if r["rule"] == "R3" and own:
        return None  # the tooltip is a hint to what the script does
    shows = list(dict.fromkeys(r["shows"]))[:SHOWN_MAX]
    return {"rule": r["rule"], "shows": shows} if shows else None


async def _listeners(cdp: Any, k: int) -> list[str]:
    """The source of the click listeners set on one marked element."""
    at = await cdp.send(
        "Runtime.evaluate",
        {"expression": f"window.__a11yMarked[{k}]", "objectGroup": "codesays"},
    )
    got = await cdp.send(
        "DOMDebugger.getEventListeners", {"objectId": at["result"]["objectId"]}
    )
    out = []
    for x in got["listeners"]:
        if x["type"] not in ("click", "mousedown", "pointerdown"):
            continue
        fn = x.get("originalHandler") or x.get("handler") or {}
        out.append(fn.get("description") or "")
    return out


async def read_code(page: Any, ks: list[int]) -> dict[int, dict[str, Any]]:
    """Marked elements `ks` -> what the code of each says, where it does."""
    if not ks:
        return {}
    raw = await page.evaluate(READ_JS, ks)
    out: dict[int, dict[str, Any]] = {}
    cdp = await page.context.new_cdp_session(page)
    try:
        for k, r in zip(ks, raw, strict=True):
            if r is not None and (got := settled(r, await _listeners(cdp, k))):
                out[k] = got
    finally:
        await cdp.detach()
    return out
