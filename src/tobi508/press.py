"""Press one control on its own fresh load of a page's recording, and say what
that did. Facts only: what a result means is the check's to say
(CONTRIBUTING.md principle 2).

Each press has a load to itself, in which nothing else is pressed, so what
appears is that control's doing even when several loads run at the same time.
`reveal.py`, which opens what a page says can be opened, reads what appeared
with the same two functions (`read_texts`, `appeared`), so its results and
9.C's are alike."""

from __future__ import annotations

import re
from collections import Counter
from contextlib import suppress
from typing import Any

from tobi508.observe import observe
from tobi508.traverse import NewPage, open_session

SCREENS_MAX = 12  # screens scrolled in search of a control
SHOWN_MAX = 40  # texts kept of what appeared
SAMPLE = "sample"

# What a script hands the browser (copy, print, share, a new window), noted
# and not done.
HOOK_JS = """() => { window.__did = [];
  const log = (k) => (...a) => { window.__did.push([k, a.map((x) => typeof x === 'object' ? JSON.stringify(x) : String(x)).join(' ').slice(0, 300)]); return Promise.resolve(); };
  window.print = log('print'); window.open = log('open');
  const own = (n, v) => { try { Object.defineProperty(navigator, n, { value: v, configurable: true }); } catch (e) {} };
  own('share', log('share')); own('clipboard', { writeText: log('copy'), write: log('copy') });
  const x = document.execCommand.bind(document);
  document.execCommand = (c, ...r) => { if (String(c).toLowerCase() === 'copy') { const e = document.activeElement; log('copy')(String(getSelection() || (e && e.value) || '')); } return x(c, ...r); };
}"""  # noqa: E501
# Every text in `roots` that `seen(element)` lets through, and the accessible
# name of a link or button that has no text, with the site and path a link goes
# to. Shared with codesays.py, which reads what is not on show yet.
TEXTS_FN = """
  const textsIn = (roots, seen) => { const out = [];
    const walk = (r, f) => { const w = document.createTreeWalker(r, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) { const p = w.currentNode.parentElement, s = w.currentNode.data.replace(/\\s+/g, ' ').trim();
        if (s && (!p || (!p.closest('script, style, noscript, template, svg title, svg desc') && seen(p))) && f(s)) return true; }
      return false; };
    for (const r of roots) if (r) walk(r, (s) => { out.push(s.slice(0, 80)); });
    // An icon link or button says what it is only in its accessible name.
    const byId = (e) => (e.getAttribute('aria-labelledby') || '').split(/\\s+/).map((i) => (document.getElementById(i) || {}).textContent || '').join(' ').trim();
    for (const r of roots) { if (!r) continue; for (const e of r.querySelectorAll('a[href], button, [role=button], [role=link]')) {
      if (e === window.__own || !seen(e) || walk(e, () => true)) continue;
      const img = e.querySelector('img[alt]'), svg = e.querySelector('svg > title');
      const n = (byId(e) || e.getAttribute('aria-label') || (img && img.alt) || (svg && svg.textContent) || e.title || '').replace(/\\s+/g, ' ').trim();
      if (n) out.push((n.slice(0, 80) + (e.host ? ' (' + (e.host + e.pathname).slice(0, 80) + ')' : ''))); } }
    return out.slice(0, 5000); };"""  # noqa: E501
# What is on show, in the page or in one element.
TEXT_JS = (
    "(css) => {"
    + TEXTS_FN
    + """
  return textsIn([css ? document.querySelector(css) : document.body], (e) => e.checkVisibility({ visibilityProperty: true, opacityProperty: true })); }"""  # noqa: E501
)
ON_SCREEN_JS = """(e) => { const r = e.getBoundingClientRect(); return e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; }"""  # noqa: E501
# The page's text fields and what they hold; `put` is typed in each first.
FIELDS_JS = """(put) => { const o = {};
  for (const e of document.querySelectorAll('input, textarea')) {
    if (!['text', 'search', 'email', 'tel', 'url', 'textarea'].includes(e.type) || e.readOnly || e.disabled || !e.checkVisibility()) continue;
    if (put) { e.value = put; e.dispatchEvent(new Event('input', { bubbles: true })); }
    if (e.name || e.id) o[e.name || '#' + e.id] = e.value; }
  return o; }"""  # noqa: E501


async def read_texts(page: Any, css: str = "") -> list[str]:
    """The texts on show now, in page order, as often as each stands there."""
    return await page.evaluate(TEXT_JS, css)


def appeared(before: Counter[str], now: list[str]) -> list[str]:
    """Texts on show more often than before. By count: a menu's words may also
    stand elsewhere on the page."""
    new = Counter(now) - before
    return [x for x in dict.fromkeys(now) if new[x]][:SHOWN_MAX]


async def press(
    new_page: NewPage, quiet_ms: int, css: str, controls: str = "", fill: bool = False
) -> dict[str, Any]:
    """The control at `css`, clicked once. `controls`: the id of what it says
    it controls. `fill` types in the page's text fields first (clearing an
    empty one shows nothing). Keys: `went` [method, address], `did` [[what,
    with what]], `cleared` field names, `shows` texts, `kinds` (observe's),
    `has_fields`, `error`."""
    from playwright.async_api import TimeoutError

    r: dict[str, Any] = {}
    s = None
    try:
        s = await open_session(new_page, quiet_ms)
        page, went = s.page, []
        at = page.locator(css).first
        await page.evaluate(HOOK_JS)
        await at.evaluate("(e) => { window.__own = e; }")
        with suppress(TimeoutError):
            await at.scroll_into_view_if_needed(timeout=2000)
        for _ in range(SCREENS_MAX):
            if await at.evaluate(ON_SCREEN_JS):
                break
            await page.evaluate("scrollBy(0, innerHeight)")
            await page.wait_for_timeout(150)
        if fill:
            await page.evaluate(FIELDS_JS, SAMPLE)
        before = Counter(await read_texts(page))
        await page.wait_for_timeout(300)
        before |= Counter(await read_texts(page))  # what moves by itself
        full = await page.evaluate(FIELDS_JS, "")
        r["has_fields"] = bool(full)

        def on_request(q: Any) -> None:
            if q.is_navigation_request() and q.frame == page.main_frame:
                went.append((q.method, q.url))

        page.on("request", on_request)

        async def act() -> None:
            try:
                await at.click(timeout=2500)
            except TimeoutError:
                # Still out of the mouse's reach: by keyboard.
                await at.focus(timeout=1000)
                await page.keyboard.press("Enter")

        e = await observe(s, quiet_ms, act, None, submits=True, popups=True, noise_ms=0)
        r["kinds"] = e.kinds
        if went:
            r["went"] = list(went[0])
            return r
        if "navigation" in e.kinds and e.url:
            r["went"] = ["GET", e.url]  # the address changed without a load
            return r
        r["did"] = await page.evaluate("window.__did")
        now = await page.evaluate(FIELDS_JS, "")
        r["cleared"] = sorted(k for k, v in full.items() if v and now.get(k) == "")
        r["shows"] = appeared(before, await read_texts(page))
        if not r["shows"] and re.fullmatch(r"#?[\w-]+", controls):
            # Already open: what it controls is what it shows.
            r["shows"] = (await read_texts(page, "#" + controls.lstrip("#")))[
                :SHOWN_MAX
            ]
    except Exception as exc:
        r["error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
    finally:
        if s:
            await s.close()
    return r
