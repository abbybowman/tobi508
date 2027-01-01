"""SCRATCH (not wired in): 9.C matched by what components do, as in the draft
spec 1.15.0 (specs/rules/9c-consistent-identification.md, Terms, *Function*).

Order: relative to its page, form and field, address, then the result of a
click; what is still unclear goes to a person. Names are compared last."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from tobi508.checks.t9c import AndiPage, Comp, State9C, _norm, same_block
from tobi508.site import NAV_ROLES, norm_href

FIELD_ROLES = {"textbox", "searchbox", "combobox", "listbox", "slider", "spinbutton"}
# Their name is a value ("Mars (499)"), not what they do.
VALUE_ROLES = {"checkbox", "radio", "option"}
CLICK_MAX = 20  # clicks per page
NUM = re.compile(r"\d+")


# ── 1 to 3: from the code ────────────────────────────────────────────────────


def address(c: Comp, page_url: str) -> str:
    """The link's destination, "" when it goes nowhere or opens a menu."""
    raw = (c.act.get("raw") or "").strip()
    if c.role != "link" or raw in ("", "#") or raw.lower().startswith("javascript:"):
        return ""
    if c.act.get("popup") or c.act.get("expands"):
        return ""
    return c.href or norm_href(urljoin(page_url, raw), page_url)


def _step(frm: str, to: str) -> int | None:
    """How far one number moved between two addresses alike but for it."""
    if NUM.sub("#", frm) != NUM.sub("#", to):
        return None
    moved = [
        int(b) - int(a)
        for a, b in zip(NUM.findall(frm), NUM.findall(to), strict=True)
        if a != b
    ]
    return moved[0] if len(moved) == 1 else None


def shares(c: Comp, page: AndiPage) -> str:
    """The site and path that a link hands this page's own address to."""
    to = urlsplit(urljoin(page.url, c.act.get("raw") or ""))
    here = urlsplit(page.url)
    if not to.netloc or to.netloc == here.netloc:
        return ""
    own = re.escape("://" + here.netloc + here.path.rstrip("/"))
    return (
        to.netloc + to.path
        if re.search(own + r"/?(?=$|[?#&\s])", unquote(to.query))
        else ""
    )


def relative(page: AndiPage) -> dict[int, str]:
    """Next, previous, jump and share links of one page: Comp.k -> function."""
    out: dict[int, str] = {}
    by_build = defaultdict(list)
    for c in page.comps:
        to = address(c, page.url)
        if not to:
            continue
        rel = (c.act.get("rel") or "").lower().split()
        if c.act.get("lands"):
            where = c.act["lands"]
            out[c.k] = "jump to the " + {"main": "main content"}.get(where, where)
        elif where := shares(c, page):
            out[c.k] = "share this page on " + where
        elif "next" in rel:
            out[c.k] = "next page"
        elif "prev" in rel or "previous" in rel:
            out[c.k] = "previous page"
        else:
            move = _step(norm_href(page.url), to)
            if move in (1, -1):
                out[c.k] = "next page" if move == 1 else "previous page"
            by_build[c.act.get("build")].append((c, to))
    for links in by_build.values():
        if len(links) == 2 and not any(c.k in out for c, _ in links):
            (x, a), (y, b) = links
            gap = _step(a, b)
            if gap in (2, -2):
                out[x.k] = "previous page" if gap == 2 else "next page"
                out[y.k] = "next page" if gap == 2 else "previous page"
    return out


def form_or_field(c: Comp) -> str:
    a = c.act
    if a.get("submits"):
        return f"submit {a['form']} with {','.join(sorted(a['fields']))}"
    if a.get("type") == "reset" and a.get("form"):
        return "clear " + ",".join(sorted(a["fields"]))
    if c.role in FIELD_ROLES and (a.get("field") or c.id):
        return f"fill {a.get('field') or '#' + c.id} in {a.get('form') or 'no form'}"
    return ""


def area(c: Comp) -> str:
    return c.region_role if c.region_role in NAV_ROLES else "content"


def said(c: Comp) -> tuple[str, str]:
    """What is announced; a description that repeats the name says nothing new."""
    n, d = _norm(c.andi_name), _norm(c.andi_desc)
    return n, "" if d == n else d


def content_link(c: Comp, page: AndiPage) -> bool:
    return (
        area(c) == "content"
        and not c.act.get("in_text")
        and bool(address(c, page.url))
        and not c.act.get("lands")
    )


# ── 4: from a click ──────────────────────────────────────────────────────────

HOOK_JS = """() => { window.__did = [];
  const log = (k) => (...a) => { window.__did.push([k, a.map((x) => typeof x === 'object' ? JSON.stringify(x) : String(x)).join(' ').slice(0, 300)]); return Promise.resolve(); };
  window.print = log('print'); window.open = log('open');
  const own = (n, v) => { try { Object.defineProperty(navigator, n, { value: v, configurable: true }); } catch (e) {} };
  own('share', log('share')); own('clipboard', { writeText: log('copy'), write: log('copy') });
  const x = document.execCommand.bind(document);
  document.execCommand = (c, ...r) => { if (String(c).toLowerCase() === 'copy') { const e = document.activeElement; log('copy')(String(getSelection() || (e && e.value) || '')); } return x(c, ...r); };
}"""  # noqa: E501
TEXT_JS = """(css) => { const out = [];
  const roots = css ? [document.querySelector(css)] : [document.body];
  for (const r of roots) { if (!r) continue; const w = document.createTreeWalker(r, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) { const p = w.currentNode.parentElement, s = w.currentNode.data.replace(/\\s+/g, ' ').trim();
      if (s && p && !p.closest('script, style, noscript') && p.checkVisibility({ visibilityProperty: true, opacityProperty: true })) out.push(s.slice(0, 80)); } }
  // An icon link or button says what it is only in its accessible name.
  const byId = (e) => (e.getAttribute('aria-labelledby') || '').split(/\\s+/).map((i) => (document.getElementById(i) || {}).textContent || '').join(' ').trim();
  for (const r of roots) { if (!r) continue; for (const e of r.querySelectorAll('a[href], button, [role=button], [role=link]')) {
    if (e === window.__own || e.innerText.trim() || !e.checkVisibility({ visibilityProperty: true, opacityProperty: true })) continue;
    const img = e.querySelector('img[alt]'), svg = e.querySelector('svg > title');
    const n = (byId(e) || e.getAttribute('aria-label') || (img && img.alt) || (svg && svg.textContent) || e.title || '').replace(/\\s+/g, ' ').trim();
    if (n) out.push((n.slice(0, 80) + (e.host ? ' (' + (e.host + e.pathname).slice(0, 80) + ')' : ''))); } }
  return out.slice(0, 5000); }"""  # noqa: E501
ON_SCREEN_JS = """(e) => { const r = e.getBoundingClientRect(); return e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; }"""  # noqa: E501
SCREENS_MAX = 12  # screens scrolled in search of a control


def needs_click(c: Comp, page: AndiPage) -> bool:
    return (
        c.andi_name is not None
        and c.role not in FIELD_ROLES | VALUE_ROLES
        and not form_or_field(c)
        and not address(c, page.url)
        and not c.act.get("lands")
    )


FIELDS_JS = """(put) => { const o = {};
  for (const e of document.querySelectorAll('input, textarea')) {
    if (!['text', 'search', 'email', 'tel', 'url', 'textarea'].includes(e.type) || e.readOnly || e.disabled || !e.checkVisibility()) continue;
    if (put) { e.value = put; e.dispatchEvent(new Event('input', { bubbles: true })); }
    if (e.name || e.id) o[e.name || '#' + e.id] = e.value; }
  return o; }"""  # noqa: E501
SAMPLE = "sample"


async def click(
    new_page: Any, quiet_ms: int, c: Comp, fill: bool = False
) -> dict[str, Any]:
    """One component clicked once on a fresh load of the recording; `fill` puts
    text in the page's fields first (clearing an empty one shows nothing)."""
    from playwright.async_api import TimeoutError

    from tobi508.observe import observe
    from tobi508.traverse import open_session

    r: dict[str, Any] = {}
    s = None
    try:
        s = await open_session(new_page, quiet_ms)
        page, went = s.page, []
        at = page.locator(c.css).first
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
        before = Counter(await page.evaluate(TEXT_JS, ""))
        await page.wait_for_timeout(300)
        before |= Counter(await page.evaluate(TEXT_JS, ""))  # moves by itself
        full = await page.evaluate(FIELDS_JS, "")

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
        # By count: a menu's words may also stand elsewhere on the page.
        texts = await page.evaluate(TEXT_JS, "")
        new = Counter(texts) - before
        r["shows"] = [x for x in dict.fromkeys(texts) if new[x]][:40]
        target = c.act.get("controls") or ""
        if not r["shows"] and re.fullmatch(r"#?[\w-]+", target):
            # Already open: what it controls is what it shows.
            r["shows"] = (await page.evaluate(TEXT_JS, "#" + target.lstrip("#")))[:40]
    except Exception as exc:
        r["error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
    finally:
        if s:
            await s.close()
    return r


async def click_page(
    page: AndiPage, new_page: Any, quiet_ms: int, comps: list[Comp]
) -> None:
    """Click each once per build and name; past the cap they stay unclear."""
    groups = defaultdict(list)
    for c in comps:
        groups[(c.act.get("build"), said(c))].append(c)
    for n, cs in enumerate(groups.values()):
        got = (
            {"error": "past the cap"}
            if n >= CLICK_MAX
            else await click(new_page, quiet_ms, cs[0])
        )
        cs[0].act["result"] = got
        if n < CLICK_MAX and not result(cs[0], page)[0]:
            again = await click(new_page, quiet_ms, cs[0], fill=True)
            if again.get("cleared"):
                got = again
        for c in cs:
            c.act["result"] = got


def identity(c: Comp) -> tuple:
    return c.role, area(c), said(c), c.act.get("build"), c.act.get("controls")


def same_controls(main: AndiPage, other: AndiPage) -> set[tuple]:
    """Identities of the unclear controls both pages have: one control under
    one name cannot be a component named two ways, so a click tells nothing."""
    a, b = ({identity(c) for c in p.comps if needs_click(c, p)} for p in (main, other))
    return a & b


async def click_unclear(st: State9C, opens: dict[int, Any], quiet_ms: int) -> None:
    main = st.pages[0]
    todo: dict[int, dict[int, Comp]] = {p.n: {} for p in st.pages}
    for o in st.pages[1:]:
        related = st.kinship is None or not st.kinship.almost_nothing(o.n)
        if not related:
            continue
        found = any(m.result == "same" for m in compare(main, o).matches)
        skip = same_controls(main, o) if found else set()
        for p in (main, o):
            for c in p.comps:
                if needs_click(c, p) and identity(c) not in skip:
                    todo[p.n][c.k] = c
    for p in st.pages:
        await click_page(p, opens[p.n], quiet_ms, list(todo[p.n].values()))


def result(c: Comp, page: AndiPage) -> tuple[str, list[str]]:
    """(what the click did, the text it showed); ("", []) when unclear."""
    r = c.act.get("result") or {}
    plain = lambda u: re.sub(r"^https?://", "", u).rstrip("/")  # noqa: E731
    own = plain(page.url.split("#")[0])
    if r.get("went"):
        method, url = r["went"]
        to = norm_href(url)
        move = _step(norm_href(page.url), to)
        if move in (1, -1):
            return ("next page" if move == 1 else "previous page"), []
        return ("send a form to " if method == "POST" else "go to ") + to, []
    for kind, what in r.get("did") or []:
        if kind == "copy":
            what = plain(what)
            if what.rstrip("/") == own:
                return "copy this page's address", []
            if what.partition("#")[0].rstrip("/") == own:
                return "copy the address of a part of this page", []
            return "copy text", []
        if kind == "print":
            return "print", []
        if kind == "share":
            return "share", []
        return "go to " + norm_href(urljoin(page.url, what.split(" ")[0])), []
    if r.get("cleared"):
        return "clear " + ",".join(r["cleared"]), []
    if "download" in (r.get("kinds") or []):
        return "download a file", []
    if r.get("shows"):
        name = _norm(c.andi_name)
        seen = [x for x in r["shows"] if _norm(x) != name]
        if seen:
            return "show: " + " | ".join(sorted(seen)), seen
    return "", []


# ── Match, then compare ──────────────────────────────────────────────────────


@dataclass
class Match:
    function: str
    area: str
    here: list[Comp]
    there: list[Comp]
    result: str  # same | differ | one_unnamed | no_name


@dataclass
class Compared:
    page: int
    matches: list[Match] = field(default_factory=list)
    shown: tuple[list[Comp], list[Comp]] = field(default_factory=lambda: ([], []))
    unclear: tuple[list[Comp], list[Comp]] = field(default_factory=lambda: ([], []))
    # Known from a click or a form, and matched nothing.
    known_left: tuple[list[Comp], list[Comp]] = field(default_factory=lambda: ([], []))


def _names(
    fn: str, where: str, xs, ys, key=said, any_block: bool = False
) -> list[Match]:
    """Names used on both sides agree; names left on both, in one block, are
    one component named two ways."""
    nx, ny = {key(c) for c in xs}, {key(c) for c in ys}
    out = []
    lx = [c for c in xs if key(c) not in ny]
    ly = [c for c in ys if key(c) not in nx]
    lx = [x for x in lx if any_block or any(same_block(x, y) for y in ly)]
    ly = [y for y in ly if any_block or any(same_block(x, y) for x in lx)]
    if lx and ly:
        hx, hy = (any(_norm(c.andi_name) for c in cs) for cs in (lx, ly))
        res = "differ" if hx and hy else "one_unnamed" if hx or hy else "no_name"
        out.append(Match(fn, where, lx, ly, res))
    agree = [c for c in xs if key(c) in ny]
    if agree:
        named = any(_norm(c.andi_name) for c in agree)
        also = [c for c in ys if key(c) in nx]
        out.append(Match(fn, where, agree, also, "same" if named else "no_name"))
    return out


def same_address_build(c: Comp) -> tuple[str, ...]:
    """A styled link keeps only its ancestors' tags: a spacing class on a list
    does not make another component."""
    own, *above = (c.act.get("build") or "").split(" < ")
    return own, *([x.split(".")[0] for x in above] if own.partition(".")[2] else above)


def _builds(comps: list[Comp], page: AndiPage) -> dict[str, list[Comp]]:
    g = defaultdict(list)
    for c in comps:
        if content_link(c, page):
            g[c.act.get("build") or ""].append(c)
    return g


def _one_name(cs: list[Comp], page: AndiPage) -> bool:
    return (
        len({address(c, page.url) for c in cs}) >= 2
        and len({_norm(c.andi_name) for c in cs}) == 1
        and bool(_norm(cs[0].andi_name))
    )


def compare(main: AndiPage, other: AndiPage, related: bool = True) -> Compared:
    out = Compared(page=other.n)
    a = [c for c in main.comps if c.andi_name is not None and c.role not in VALUE_ROLES]
    b = [
        c for c in other.comps if c.andi_name is not None and c.role not in VALUE_ROLES
    ]
    done_a: set[int] = set()
    done_b: set[int] = set()

    def step(fa, fb, any_block: bool = False) -> None:
        ga, gb = defaultdict(list), defaultdict(list)
        for src, f, dst, done in ((a, fa, ga, done_a), (b, fb, gb, done_b)):
            for c in src:
                if c.k not in done and f(c):
                    dst[f(c)].append(c)
        for key in ga.keys() & gb.keys():
            out.matches.extend(
                _names(key[1], key[0], ga[key], gb[key], any_block=any_block)
            )
            done_a.update(c.k for c in ga[key])
            done_b.update(c.k for c in gb[key])

    # 1. Relative to its page.
    ra, rb = relative(main), relative(other)
    step(
        lambda c: (area(c), ra[c.k]) if c.k in ra else None,
        lambda c: (area(c), rb[c.k]) if c.k in rb else None,
        any_block=True,  # their blocks' labels and ids differ by page
    )
    done_a.update(ra)
    done_b.update(rb)
    if related:
        ba = _builds([c for c in a if c.k not in done_a], main)
        bb = _builds([c for c in b if c.k not in done_b], other)
        for k in ba.keys() & bb.keys():
            if _one_name(ba[k], main) or _one_name(bb[k], other):
                # A description that names the item is no difference.
                out.matches += _names(
                    "open its own item",
                    "content",
                    ba[k],
                    bb[k],
                    lambda c: _norm(c.andi_name),
                )
                done_a.update(c.k for c in ba[k])
                done_b.update(c.k for c in bb[k])
    # 2. Form and field.
    form = lambda c: (area(c), form_or_field(c)) if form_or_field(c) else None  # noqa: E731
    step(form, form)

    # 3. Address; in the content only the same build, outside running text.
    def by_address(page):
        def f(c):
            to = address(c, page.url)
            if not to or (area(c) == "content" and not content_link(c, page)):
                return None
            what = ("download " if c.act.get("download") else "go to ") + to
            if area(c) == "content":
                return "content", what, same_address_build(c)
            return area(c), what

        return f

    step(by_address(main), by_address(other))
    if not related:
        return out

    # The same control on both pages: no match, and nothing to ask.
    if any(m.result == "same" for m in out.matches):
        twins = same_controls(main, other)
        done_a.update(c.k for c in a if needs_click(c, main) and identity(c) in twins)
        done_b.update(c.k for c in b if needs_click(c, other) and identity(c) in twins)

    # 4. What a click did; what the code said (2 and 3) still counts, so that a
    # reset button matches a script that clears the same field.
    def by_click(page):
        def f(c):
            fn = result(c, page)[0] or form_or_field(c)
            if not fn and area(c) != "content":
                return by_address(page)(c)
            return (area(c), fn) if fn else None

        return f

    step(by_click(main), by_click(other))
    # The card rule for buttons: one name repeated on a page, one build, and a
    # click that does the same kind of thing on both pages.
    kind = lambda c, p: re.split("[: ]", result(c, p)[0])[0]  # noqa: E731
    ga, gb = defaultdict(list), defaultdict(list)
    for src, page, dst, done in (
        (a, main, ga, done_a),
        (b, other, gb, done_b),
    ):
        for c in src:
            if c.k not in done and area(c) == "content" and result(c, page)[0]:
                dst[(c.act.get("build"), c.role, kind(c, page))].append(c)
    for k in ga.keys() & gb.keys():
        if any(
            len(cs) >= 2 and len({_norm(c.andi_name) for c in cs} - {""}) == 1
            for cs in (ga[k], gb[k])
        ):
            out.matches += _names(
                "open its own item",
                "content",
                ga[k],
                gb[k],
                lambda c: _norm(c.andi_name),
            )
            done_a.update(c.k for c in ga[k])
            done_b.update(c.k for c in gb[k])
    for i, (cs, page, done) in enumerate(((a, main, done_a), (b, other, done_b))):
        for c in cs:
            if c.k in done or c.role in FIELD_ROLES:
                continue
            fn, seen = result(c, page)
            if seen:
                out.shown[i].append(c)
            elif needs_click(c, page) and not fn:
                out.unclear[i].append(c)
            elif fn or form_or_field(c):
                out.known_left[i].append(c)
    return out


@dataclass
class Decision:
    outcome: str = ""  # before any answer
    matched: set[str] = field(default_factory=set)
    ask_names: list[tuple[int, Match]] = field(default_factory=list)  # J1
    ask_shown: list[tuple[int, list[Comp], list[Comp]]] = field(  # J2
        default_factory=list
    )
    person: list[tuple[int, list[Comp], list[Comp]]] = field(default_factory=list)
    compared: list[Compared] = field(default_factory=list)
    unnamed: int = 0
    failed: list[tuple[int, Match]] = field(default_factory=list)


def decide(st: State9C) -> Decision:
    d = Decision()
    for other in st.pages[1:]:
        related = st.kinship is None or not st.kinship.almost_nothing(other.n)
        got = compare(st.pages[0], other, related)
        d.compared.append(got)
        for m in got.matches:
            if m.result == "same":
                d.matched.add(m.function)
            elif m.result == "no_name":
                d.unnamed += 1
            elif m.result == "one_unnamed":
                d.failed.append((other.n, m))
            else:
                d.ask_names.append((other.n, m))
        if got.shown[0] and got.shown[1]:
            d.ask_shown.append((other.n, *got.shown))
        ux, uy = ([c for c in cs if _norm(c.andi_name)] for cs in got.unclear)
        if got.unclear[0] and got.unclear[1] and not (ux and uy):
            d.unnamed += 1
        # Unclear on either page: it may do what any unmatched component of its
        # role on the other page does.
        lx, ly = (
            [c for c in got.shown[i] + got.known_left[i] if _norm(c.andi_name)]
            for i in (0, 1)
        )
        for role in {c.role for c in ux + uy}:
            hx, hy = ([c for c in cs if c.role == role] for cs in (ux, uy))
            kx, ky = ([c for c in cs if c.role == role] for cs in (lx, ly))
            here = hx + (kx if hy else [])
            there = hy + (ky if hx else [])
            if here and there:
                d.person.append((other.n, here, there))
    if d.failed:
        d.outcome = "FAIL"
    elif d.ask_names or d.ask_shown or d.person or any(p.truncated for p in st.pages):
        d.outcome = "NEEDS REVIEW"
    elif d.matched:
        d.outcome = "PASS"
    elif d.unnamed or (st.kinship is not None and st.kinship.own_navigation):
        d.outcome = "NEEDS REVIEW"
    else:
        d.outcome = "DOES NOT APPLY"
    return d
