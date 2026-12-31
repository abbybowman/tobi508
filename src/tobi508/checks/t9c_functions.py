"""SCRATCH (not wired in): 9.C in the Trusted Tester's order.

1. Catalogue: what each link, button and field does, from the page's code,
   never from its name.
2. Match: the same function on this page and another page.
3. Compare: only then the names and descriptions.

A match by name alone is not a match by function: it is counted apart and
can never carry a PASS."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from urllib.parse import urljoin

from tobi508.checks.t9c import AndiPage, Comp, State9C, _norm, same_block
from tobi508.site import NAV_ROLES, norm_href

FIELD_ROLES = {
    "textbox",
    "searchbox",
    "combobox",
    "listbox",
    "checkbox",
    "radio",
    "slider",
}

# Their name is a value ("Mars (499)"), not what they do.
VALUE_ROLES = {"checkbox", "radio", "option"}


def function_of(c: Comp, page_url: str = "") -> tuple[str, str]:
    """(the function, how we know), or ("", "") when the code does not say.
    The name is never read here."""
    a = c.act
    raw = (a.get("raw") or "").strip()
    # A link that opens a menu often carries a dummy address ("/").
    opens = a.get("popup") or a.get("expands")
    if (
        c.role == "link"
        and not opens
        and raw not in ("", "#")
        and not raw.lower().startswith("javascript:")
    ):
        # `href` is empty for a link to the page it is on ("Home" on the home
        # page): the address is still what it does.
        to = c.href or norm_href(urljoin(page_url, raw), page_url)
        return ("download " if a.get("download") else "go to ") + to, "address"
    if a.get("submits"):
        return f"submit {a['form']} with {','.join(sorted(a['fields']))}", "form"
    if c.role in VALUE_ROLES:
        return "", ""
    if c.role in FIELD_ROLES and a.get("field"):
        return f"fill {a['field']} in {a.get('form') or 'no form'}", "field"
    if a.get("controls"):
        return f"open or close {a['controls']}", "controls"
    if a.get("code"):
        return f"run {a['code']}", "code"
    if c.id:
        return f"{c.role} #{c.id}", "id"
    # An icon is what a tester goes by when nothing else says ("same icon").
    if a.get("icon"):
        return f"{c.role} with icon {a['icon']}", "icon"
    return "", ""


def area(c: Comp) -> str:
    """A repeated component sits in the same kind of area on both pages: the
    header, menu, search or footer, or else the page's own content."""
    return c.region_role if c.region_role in NAV_ROLES else "content"


def said(c: Comp) -> tuple[str, str]:
    """What is announced; a description that repeats the name says nothing new."""
    n, d = _norm(c.andi_name), _norm(c.andi_desc)
    return n, "" if d == n else d


@dataclass
class Match:
    function: str
    known_by: str
    area: str
    here: list[Comp]
    there: list[Comp]
    result: str  # same | differ | no_name


@dataclass
class Compared:
    page: int
    matches: list[Match] = field(default_factory=list)
    # The code does not say what these do, but role, area and name agree.
    name_only: list[tuple[Comp, Comp]] = field(default_factory=list)
    # Buttons left on each page whose function matched nothing.
    left_here: list[Comp] = field(default_factory=list)
    left_there: list[Comp] = field(default_factory=list)


def compare(main: AndiPage, other: AndiPage) -> Compared:
    out = Compared(page=other.n)
    a = [c for c in main.comps if c.andi_name is not None]
    b = [c for c in other.comps if c.andi_name is not None]
    ga, gb = defaultdict(list), defaultdict(list)
    for src, dst, url in ((a, ga, main.url), (b, gb, other.url)):
        for c in src:
            fn, how = function_of(c, url)
            if fn:
                dst[(area(c), fn, how)].append(c)
    done_a, done_b = set(), set()
    for key in ga.keys() & gb.keys():
        xs, ys = ga[key], gb[key]
        done_a |= {c.k for c in xs}
        done_b |= {c.k for c in ys}
        # A name used on both pages for this function is consistent. Only names
        # with no partner on BOTH sides can be one component named two ways.
        nx, ny = {said(c) for c in xs}, {said(c) for c in ys}
        lx = [c for c in xs if said(c) not in ny]
        ly = [c for c in ys if said(c) not in nx]
        # In different named blocks (a logo, a breadcrumb trail) they are two
        # components that share an address, not one named two ways.
        lx = [x for x in lx if any(same_block(x, y) for y in ly)]
        ly = [y for y in ly if any(same_block(x, y) for x in lx)]
        if lx and ly:
            named = any(said(c)[0] for c in lx) and any(said(c)[0] for c in ly)
            blank = not any(said(c)[0] for c in lx + ly)
            res = "no_name" if blank else ("differ" if named else "one_unnamed")
            out.matches.append(Match(key[1], key[2], key[0], lx, ly, res))
        if nx & ny - {("", "")}:
            out.matches.append(Match(key[1], key[2], key[0], xs, ys, "same"))

    # Links and fields whose function is known did not match: different things.
    # What is left is what the code says nothing about, and buttons.
    def open_(c: Comp) -> bool:
        return c.role not in VALUE_ROLES and (
            c.role not in FIELD_ROLES | {"link"} or not function_of(c, "http://x/")[0]
        )

    ra = [c for c in a if c.k not in done_a and open_(c)]
    rb = [c for c in b if c.k not in done_b and open_(c)]
    blank_a = [c for c in ra if not _norm(c.andi_name)]
    blank_b = [c for c in rb if not _norm(c.andi_name)]
    if blank_a and blank_b:
        out.matches.append(
            Match("not known", "no name", "", blank_a, blank_b, "no_name")
        )
    ra = [c for c in ra if _norm(c.andi_name)]
    rb = [c for c in rb if _norm(c.andi_name)]
    by = defaultdict(list)
    for c in rb:
        by[(c.role, area(c), said(c))].append(c)
    for c in ra:
        ys = by.get((c.role, area(c), said(c)))
        if ys:
            out.name_only.append((c, ys[0]))
    hit = {(x.role, area(x), said(x)) for x, _ in out.name_only}
    out.left_here = [c for c in ra if (c.role, area(c), said(c)) not in hit]
    out.left_there = [c for c in rb if (c.role, area(c), said(c)) not in hit]
    return out


@dataclass
class Decision:
    outcome: str  # before any answer: FAIL | NEEDS REVIEW | PASS | DOES NOT APPLY
    why: str
    # Same function, different names: "is this still consistent?"
    ask_names: list[tuple[int, Match]] = field(default_factory=list)
    # Function not known from the code: "do any of these do the same thing?"
    ask_functions: list[tuple[int, list[Comp], list[Comp]]] = field(
        default_factory=list
    )
    # Links in the pages' own content to one address, worded differently: not
    # the same repeated component (W3C, Understanding 3.2.4). Listed, not judged.
    content_links: list[tuple[int, Match]] = field(default_factory=list)
    same: int = 0
    name_only: int = 0
    unnamed: int = 0


def decide(st: State9C) -> Decision:
    d = Decision("", "")
    fails = 0
    for other in st.pages[1:]:
        got = compare(st.pages[0], other)
        for m in got.matches:
            if m.result == "same":
                d.same += 1
            elif m.result == "no_name":
                d.unnamed += 1
            elif m.area == "content" and m.known_by == "address":
                d.content_links.append((other.n, m))
            elif m.result == "one_unnamed" and m.known_by in ("address", "id"):
                fails += 1
            else:
                d.ask_names.append((other.n, m))
        if st.kinship is not None and st.kinship.almost_nothing(other.n):
            continue  # another template: only a known function matches
        d.name_only += len(got.name_only)
        if got.left_here and got.left_there:
            d.ask_functions.append((other.n, got.left_here, got.left_there))
    if fails:
        d.outcome, d.why = (
            "FAIL",
            "a component has a name on one page and none on the other",
        )
    elif d.ask_names or d.ask_functions:
        d.outcome, d.why = "NEEDS REVIEW", "a question is open"
    elif any(p.truncated for p in st.pages):
        d.outcome, d.why = "NEEDS REVIEW", "a page is over the read limit"
    elif d.same:
        d.outcome, d.why = "PASS", "same function, same names"
    elif d.name_only or d.unnamed:
        d.outcome, d.why = "NEEDS REVIEW", "matched by name only, or no names"
    elif st.kinship is not None and st.kinship.own_navigation:
        d.outcome, d.why = "NEEDS REVIEW", "has a menu, and nothing matched (A3o)"
    else:
        d.outcome, d.why = "DOES NOT APPLY", "no function on both pages"
    return d
