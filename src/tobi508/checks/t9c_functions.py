"""9.C: what each link and control does, and which of two pages' components
do the same thing (spec 9c-consistent-identification.md, Terms, *Function* and
*match*). No browser, no judge and no outcome here: t9c.py collects, asks and
decides.

Order: relative to its page, form and field, address, then the result: what
its code says using it does (codesays.py), or what a click did (press.py).
Names are compared only once the functions are matched."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from pydantic import BaseModel, Field

from tobi508.site import NAV_ROLES, norm_href

FIELD_ROLES = {"textbox", "searchbox", "combobox", "listbox", "slider", "spinbutton"}
# Their name is a value ("Mars (499)"), not what they do.
VALUE_ROLES = {"checkbox", "radio", "option"}
NUM = re.compile(r"\d+")
NEXT, PREVIOUS, SHARE = "next page", "previous page", "share this page on "
OWN_ITEM = "open its own item"


class Comp(BaseModel):
    k: int
    css: str
    role: str
    href: str = ""  # normalized destination
    id: str = ""
    region_role: str = ""
    regions: list[str] = Field(default_factory=list)
    andi_name: str | None = None  # None: ANDI did not analyse it
    andi_desc: str = ""
    # Inside a web component: its name and description are Chrome's
    # accessibility tree's, not ANDI's (ANDI reads nothing there).
    shadow: bool = False
    # What its code says it does (t9c.MARK_JS, act).
    act: dict[str, Any] = Field(default_factory=dict)
    # What its code says using it does (codesays.py); a click, once made, stands.
    read: dict[str, Any] | None = None
    result: dict[str, Any] | None = None  # what a click did (press.press)
    confirmed: bool = False  # a click did what the code said


class AndiPage(BaseModel):
    n: int
    url: str = ""
    comps: list[Comp] = Field(default_factory=list)
    ran: bool = False
    truncated: bool = False
    error: str = ""


def norm(s: str | None) -> str:
    return " ".join((s or "").split()).lower()


def _block_name(c: Comp) -> str:
    """The name a link's innermost region (other than main) carries, from its
    label or id; "" when it has none or only a position ("@2": it shifts
    between templates, so it says nothing)."""
    inner = [k for k in c.regions if not k.startswith("main|")]
    name = inner[-1].partition("|")[2] if inner else ""
    return "" if name.startswith("@") else norm(name)


def same_block(x: Comp, y: Comp) -> bool:
    """Two links to one address are one component only when they sit in the
    same kind of block (a footer link and a header logo are two components,
    spec 1.10.0) and, when both blocks are named, under the same name (a
    breadcrumb and a story bar are both navigation)."""
    if x.region_role != y.region_role:
        return False
    nx, ny = _block_name(x), _block_name(y)
    return not (nx and ny and nx != ny)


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


def shares(url: str, page: AndiPage) -> str:
    """The site and path that an address hands this page's own address to."""
    to = urlsplit(urljoin(page.url, url))
    here = urlsplit(page.url)
    if not to.netloc or to.netloc == here.netloc:
        return ""
    own = re.escape("://" + here.netloc + here.path.rstrip("/"))
    if not re.search(own + r"/?(?=$|[?#&\s])", unquote(to.query)):
        return ""
    return SHARE + to.netloc + to.path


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
        elif where := shares(c.act.get("raw") or "", page):
            out[c.k] = where
        elif "next" in rel:
            out[c.k] = NEXT
        elif "prev" in rel or "previous" in rel:
            out[c.k] = PREVIOUS
        else:
            move = _step(norm_href(page.url), to)
            if move in (1, -1):
                out[c.k] = NEXT if move == 1 else PREVIOUS
            by_build[c.act.get("build")].append((c, to))
    for links in by_build.values():
        if len(links) == 2 and not any(c.k in out for c, _ in links):
            (x, a), (y, b) = links
            gap = _step(a, b)
            if gap in (2, -2):
                out[x.k] = PREVIOUS if gap == 2 else NEXT
                out[y.k] = NEXT if gap == 2 else PREVIOUS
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


def _form(method: str, url: str, page: AndiPage) -> str:
    to = url.split("?")[0].split("#")[0].rstrip("/")
    own = page.url.split("?")[0].split("#")[0].rstrip("/")
    return f"submit {method.lower()} " + ("(this page)" if to == own else to)


def from_code(c: Comp, page: AndiPage) -> str:
    """What the code of a submit or reset button says, as a click on a script's
    button that does the same would show it ("" for any other)."""
    if c.act.get("submits"):
        method, _, to = c.act["form"].partition(" ")
        return _form(method, page.url if to == "(this page)" else to, page)
    return form_or_field(c) if c.act.get("type") == "reset" else ""


def area(c: Comp) -> str:
    return c.region_role if c.region_role in NAV_ROLES else "content"


def said(c: Comp) -> tuple[str, str]:
    """What is announced; a description that repeats the name says nothing new."""
    n, d = norm(c.andi_name), norm(c.andi_desc)
    return n, "" if d == n else d


def content_link(c: Comp, page: AndiPage) -> bool:
    return (
        area(c) == "content"
        and not c.act.get("in_text")
        and bool(address(c, page.url))
        and not c.act.get("lands")
    )


# ── 4: what using it does, from its code or a click ─────────────────────────


def unexplained(c: Comp, url: str) -> bool:
    """Steps 1 to 3 do not say what it does."""
    return (
        c.role not in FIELD_ROLES | VALUE_ROLES
        and not form_or_field(c)
        and not address(c, url)
        and not c.act.get("lands")
    )


def needs_click(c: Comp, page: AndiPage) -> bool:
    return c.andi_name is not None and unexplained(c, page.url)


def identity(c: Comp) -> tuple:
    return c.role, area(c), said(c), c.act.get("build"), c.act.get("controls")


def same_controls(main: AndiPage, other: AndiPage) -> set[tuple]:
    """Identities of the unclear controls both pages have: one control under
    one name cannot be a component named two ways, so a click tells nothing."""
    a, b = ({identity(c) for c in p.comps if needs_click(c, p)} for p in (main, other))
    return a & b


def result(c: Comp, page: AndiPage) -> tuple[str, list[str]]:
    """(what using it does, the text it shows); ("", []) when unclear."""
    r = (c.read if c.result is None else c.result) or {}
    plain = lambda u: re.sub(r"^https?://", "", u).rstrip("/")  # noqa: E731
    own = plain(page.url.split("#")[0])
    if r.get("went"):
        method, url = r["went"]
        to = norm_href(url)
        move = _step(norm_href(page.url), to)
        if move in (1, -1):
            return (NEXT if move == 1 else PREVIOUS), []
        if method == "POST" or "submit" in (r.get("kinds") or []):
            return _form(method, url, page), []
        return shares(url, page) or "go to " + to, []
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
        to = urljoin(page.url, what.split(" ")[0])
        return shares(to, page) or "go to " + norm_href(to), []
    if r.get("cleared"):
        return "clear " + ",".join(r["cleared"]), []
    if "download" in (r.get("kinds") or []):
        return "download a file", []
    if r.get("shows"):
        name = norm(c.andi_name)
        seen = [x for x in r["shows"] if norm(x) != name]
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
        hx, hy = (any(norm(c.andi_name) for c in cs) for cs in (lx, ly))
        res = "differ" if hx and hy else "one_unnamed" if hx or hy else "no_name"
        out.append(Match(fn, where, lx, ly, res))
    agree = [c for c in xs if key(c) in ny]
    if agree:
        named = any(norm(c.andi_name) for c in agree)
        also = [c for c in ys if key(c) in nx]
        out.append(Match(fn, where, agree, also, "same" if named else "no_name"))
    return out


def regroup(fn: str, pairs: list[tuple[list[Comp], list[Comp]]]) -> list[Match]:
    """Pairs that share a component do one thing together: one match each."""
    groups: list[tuple[dict[int, Comp], dict[int, Comp]]] = []
    for here, there in pairs:
        new = ({c.k: c for c in here}, {c.k: c for c in there})
        for g in [g for g in groups if g[0].keys() & new[0] or g[1].keys() & new[1]]:
            groups.remove(g)
            new = (g[0] | new[0], g[1] | new[1])
        groups.append(new)
    return [
        m
        for x, y in groups
        for xs, ys in [(list(x.values()), list(y.values()))]
        for m in _names(fn, area(xs[0]), xs, ys, any_block=True)
    ]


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
        and len({norm(c.andi_name) for c in cs}) == 1
        and bool(norm(cs[0].andi_name))
    )


class _Pages:
    """Two pages' components while they are matched; each is used once."""

    def __init__(self, main: AndiPage, other: AndiPage, related: bool):
        self.pages, self.related = (main, other), related
        self.comps = tuple(
            [
                c
                for c in p.comps
                if c.andi_name is not None and c.role not in VALUE_ROLES
            ]
            for p in self.pages
        )
        # Next, previous, jump and share links: what step 1 says they do.
        self.rel = tuple(relative(p) for p in self.pages)
        self.done: tuple[set[int], set[int]] = (set(), set())
        self.matches: list[Match] = []

    def left(self, i: int) -> list[Comp]:
        return [c for c in self.comps[i] if c.k not in self.done[i]]

    def step(self, key: Any, names: Any = said) -> None:
        """Match the components left whose `key(i, c)` is (area, function,
        ...) and the same on both pages."""
        groups = []
        for i in (0, 1):
            g = defaultdict(list)
            for c in self.left(i):
                if k := key(i, c):
                    g[k].append(c)
            groups.append(g)
        for k in groups[0].keys() & groups[1].keys():
            # Pagers and share bars are labelled differently from page to page.
            loose = k[1] in (NEXT, PREVIOUS) or k[1].startswith((SHARE, "jump "))
            self.match(k[1], k[0], groups[0][k], groups[1][k], names, loose)

    def match(self, fn, where, xs, ys, names=said, any_block=False) -> None:
        self.matches += _names(fn, where, xs, ys, names, any_block)
        self.done[0].update(c.k for c in xs)
        self.done[1].update(c.k for c in ys)

    def own_items(self, groups: list[dict], one_name: Any) -> None:
        for k in groups[0].keys() & groups[1].keys():
            if one_name(groups[0][k], 0) or one_name(groups[1][k], 1):
                # A description that names the item is no difference.
                self.match(
                    OWN_ITEM,
                    "content",
                    groups[0][k],
                    groups[1][k],
                    lambda c: norm(c.andi_name),
                )

    def by_address(self, i: int, c: Comp) -> tuple | None:
        """In the content, only the same build, outside running text."""
        to = address(c, self.pages[i].url)
        if not to or c.k in self.rel[i]:
            return None
        what = ("download " if c.act.get("download") else "go to ") + to
        if area(c) != "content":
            return area(c), what
        if not content_link(c, self.pages[i]):
            return None
        return "content", what, same_address_build(c)

    def by_code(self) -> None:
        """Steps 1 to 3, and the same control on both pages."""
        self.step(
            lambda i, c: (area(c), self.rel[i][c.k]) if c.k in self.rel[i] else None
        )
        if self.related:
            self.own_items(
                [
                    _builds(
                        [c for c in self.left(i) if c.k not in self.rel[i]],
                        self.pages[i],
                    )
                    for i in (0, 1)
                ],
                lambda cs, i: _one_name(cs, self.pages[i]),
            )
        self.step(
            lambda i, c: (area(c), form_or_field(c)) if form_or_field(c) else None
        )
        self.step(self.by_address)
        # The same control on both pages: no match, and nothing to ask.
        if self.related and any(m.result == "same" for m in self.matches):
            twins = same_controls(*self.pages)
            for i, p in enumerate(self.pages):
                self.done[i].update(
                    c.k
                    for c in self.comps[i]
                    if needs_click(c, p) and identity(c) in twins
                )

    def worth_a_click(self, i: int) -> list[Comp]:
        """The components of page `i` that the code does not explain and that
        the other page still has something for: one not explained either, a
        submit or reset button, or, in the same area, a next, previous or
        share link, or an address in a header, menu, search or footer."""
        other, page = self.left(1 - i), self.pages[1 - i]
        rel = self.rel[1 - i]
        anywhere = any(needs_click(x, page) or from_code(x, page) for x in other)
        areas = {
            area(x)
            for x in other
            if (
                not rel[x.k].startswith("jump ")
                if x.k in rel
                else area(x) != "content" and address(x, page.url)
            )
        }
        return [
            c
            for c in self.left(i)
            if needs_click(c, self.pages[i]) and (anywhere or area(c) in areas)
        ]

    def by_result(self, read_only: bool = False) -> None:
        """Step 4: what using each does, and what the code said of the rest.
        `read_only`: as far as the code alone says."""

        def key(i: int, c: Comp) -> tuple | None:
            p = self.pages[i]
            if read_only:
                # A click that did something else ends what the code said.
                said_so = c.read if c.result is None else None
                c = c.model_copy(update={"result": None, "read": said_so})
            fn = self.rel[i].get(c.k) or result(c, p)[0] or from_code(c, p)
            if fn:
                return area(c), fn
            return self.by_address(i, c) if area(c) != "content" else None

        self.step(key)
        # The card rule for buttons: one name repeated on a page, one build, and
        # a result of the same kind on both pages.
        groups: list[dict] = [defaultdict(list), defaultdict(list)]
        for i, p in enumerate(self.pages):
            for c in self.left(i):
                if read_only and (not c.read or c.result is not None):
                    continue
                if area(c) == "content" and (fn := result(c, p)[0]):
                    kind = re.split("[: ]", fn)[0]
                    groups[i][(c.act.get("build"), c.role, kind)].append(c)
        self.own_items(
            groups,
            lambda cs, i: (
                len(cs) >= 2 and len({norm(c.andi_name) for c in cs} - {""}) == 1
            ),
        )


def worth(
    main: AndiPage, other: AndiPage, related: bool = True
) -> tuple[list[Comp], list[Comp]]:
    """The components that the other page still has something for, once what
    the code says is matched (spec section 2, *Nothing left to match*)."""
    if not related:
        return [], []
    p = _Pages(main, other, related)
    p.by_code()
    p.by_result(read_only=True)
    return p.worth_a_click(0), p.worth_a_click(1)


def to_click(
    main: AndiPage, other: AndiPage, related: bool
) -> tuple[list[Comp], list[Comp]]:
    """What has to be clicked on each page to match these two (spec section 2)."""
    here, there = worth(main, other, related)
    new = lambda cs: [c for c in cs if c.read is None and c.result is None]  # noqa: E731
    return new(here), new(there)


def to_confirm(
    main: AndiPage, other: AndiPage, related: bool
) -> tuple[list[Comp], list[Comp]]:
    """What only its code explains, where a difference in names rests on it."""
    out: tuple[list[Comp], list[Comp]] = ([], [])
    for m in compare(main, other, related).matches:
        if m.result in ("differ", "one_unnamed"):
            for cs, side in zip(out, (m.here, m.there), strict=True):
                cs += [
                    c for c in side if c.read and c.result is None and not c.confirmed
                ]
    return out


CONFIRMED_SHARE = 0.5  # of what the code says it shows, seen after a click


def confirms(c: Comp, got: dict[str, Any], page: AndiPage) -> bool:
    """A click did what the code said: the same function, or most of the same
    content (a page's own movement adds and removes a text or two)."""
    clicked = c.model_copy(update={"result": got})
    (fn, seen), (fn2, seen2) = result(c, page), result(clicked, page)
    if seen and seen2:
        want = {norm(x) for x in seen}
        return len(want & {norm(x) for x in seen2}) >= CONFIRMED_SHARE * len(want)
    return fn == fn2


def compare(main: AndiPage, other: AndiPage, related: bool = True) -> Compared:
    """Every match, and what is left on both pages. `related` False: the other
    page shares almost nothing with this one (another template)."""
    p = _Pages(main, other, related)
    p.by_code()
    out = Compared(matches=p.matches)
    if not related:
        return out
    # Neither clicked nor asked about: the other page has nothing for them.
    used = [{c.k for c in cs} for cs in worth(main, other)]
    idle = [
        {c.k for c in p.left(i) if needs_click(c, p.pages[i]) and c.k not in used[i]}
        for i in (0, 1)
    ]
    p.by_result()
    for i, page in enumerate(p.pages):
        for c in p.left(i):
            if c.role in FIELD_ROLES or c.k in idle[i]:
                continue
            fn, seen = result(c, page)
            if seen:
                out.shown[i].append(c)
            elif needs_click(c, page) and not fn:
                out.unclear[i].append(c)
            elif fn or form_or_field(c):
                out.known_left[i].append(c)
    return out
