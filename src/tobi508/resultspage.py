"""A local, read-only page of the runs in `runs/` (#184): `tobi508 results`.

For a person with no agent: the list of runs, and for each run every test's
result, its explanation, its screenshots and what a person needs to check.
What it says comes from runview.py; this module only draws it, in the style of
DHS's SCRT (its stylesheet, as the pre-SCRT viewer uses it), and serves it.
Nothing can be changed from it.

It is an app of its own, never part of the MCP server, so a hosted server
does not have it. How it is kept safe (docs/SECURITY-CONTROLS.md):

  * it listens on 127.0.0.1 only, answers only GET, and refuses a Host that
    is not this machine (a web page that points its own name here);
  * it answers only a browser that opened the address the command printed: the
    address holds a key, new each time, which becomes a cookie. Another user
    signed in to the same computer can reach the port but not the results;
  * the pages have no script, and their Content-Security-Policy allows none.
    Every value goes through `h`, which escapes it: names, quotes and
    addresses in a report come from tested pages;
  * of a run's files it serves its screenshots, report.json and
    pre-scrt.json, the last two only as downloads.
"""

from __future__ import annotations

import hashlib
import html
import re
import secrets
import socket
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import quote, urlsplit

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, RedirectResponse, Response
from starlette.routing import Route

from tobi508.config import REPO_ROOT, Settings
from tobi508.models import Outcome, Report
from tobi508.resources.runs import RUN_ID, run_file
from tobi508.runview import (
    GROUPS,
    IMAGES,
    Group,
    Picture,
    Place,
    PlaceList,
    RunView,
    Test,
    address,
    load,
    view,
    when,
)

HOST = "127.0.0.1"
PORT = 8508
# SCRT's stylesheet and the viewer's additions to it, as they are, so this
# page and the viewer look alike; then what only this page needs.
HERE = Path(__file__).resolve().parent
STYLES = (
    REPO_ROOT / "third_party" / "scrt" / "CSS" / "acrt_styles.css",
    REPO_ROOT / "demo" / "prescrt-viewer" / "src" / "viewer.css",
    HERE / "results" / "style.css",
)
CSP = (
    "default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'none'"
)
HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    # Another site cannot show a run's screenshots in its own page.
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": CSP,
}
MARKDOWN = "uv run tobi508 results --format markdown --run "
DOWNLOADS = ("pre-scrt.json", "report.json")
FILES = (
    (
        "pre-scrt.json",
        "Pre-SCRT file",
        "the rows of DHS's SCRT report; opens in TOBI's viewer",
    ),
    (
        "report.json",
        "Full record",
        "everything TOBI found, and the versions it used",
    ),
)
# The viewer's class for each result's tag. The tag's words carry the result.
TAGS = {
    Outcome.FAIL: "res-fail",
    Outcome.NEEDS_REVIEW: "res-needs",
    Outcome.PASS: "res-pass",
    Outcome.DNA: "res-dna",
    Outcome.NOT_TESTED: "res-nt",
}


# ── HTML ─────────────────────────────────────────────────────────────────────


class Html(str):
    """Markup `h` built; any other string is text and gets escaped."""


def h(tag: str, *children: object, **attrs: object) -> Html:
    """One element. A child that is not Html is escaped, and so is every
    attribute. `class_` is class; an attribute that is None is left out."""
    names = {k: k.rstrip("_").replace("_", "-") for k in attrs}
    a = "".join(
        f' {names[k]}="{html.escape(str(v), quote=True)}"'
        for k, v in attrs.items()
        if v is not None
    )
    if tag in ("img", "link", "meta"):
        return Html(f"<{tag}{a}>")
    return Html(f"<{tag}{a}>{_join(children)}</{tag}>")


def _join(children: Iterable[object]) -> str:
    out = []
    for c in children:
        if c is None:
            continue
        if isinstance(c, (list, tuple)):
            out.append(_join(c))
        else:
            out.append(c if isinstance(c, Html) else html.escape(str(c)))
    return "".join(out)


def _page(title: str, *body: object, status: int = 200) -> Response:
    doc = h(
        "html",
        h(
            "head",
            h("meta", charset="utf-8"),
            h("meta", name="viewport", content="width=device-width, initial-scale=1"),
            h("title", f"{title} - TOBI"),
            h("link", rel="stylesheet", href="/style.css"),
        ),
        h(
            "body",
            h("a", "Skip to main content", href="#main", class_="skip skiplink"),
            h(
                "nav",
                h("a", "TOBI results on this computer", href="/"),
                class_="brandbar",
                aria_label="TOBI",
            ),
            h("main", *body, id="main", tabindex="-1"),
        ),
        lang="en",
    )
    return Response(
        "<!doctype html>\n" + doc,
        status_code=status,
        media_type="text/html",
        headers=HEADERS,
    )


def _not_found() -> Response:
    return _page(
        "Not found",
        h("h1", "Not found"),
        h("p", "There is no such run. A run's files are deleted after a while."),
        status=404,
    )


def _no_key() -> Response:
    return _page(
        "Open the address the command printed",
        h("h1", "Open the address the command printed"),
        h(
            "p",
            "Only you can open these results. Go to the address that ",
            h("code", "uv run tobi508 results"),
            " printed when it started. It is different each time.",
        ),
        status=403,
    )


# ── Runs ─────────────────────────────────────────────────────────────────────


def _table(head: list[str], rows: list[Html], caption: str | None = None) -> Html:
    """A table in the viewer's style. It scrolls sideways by itself in a
    narrow window, so it can take focus."""
    return h(
        "div",
        h(
            "table",
            h("caption", caption) if caption else None,
            h("thead", h("tr", [h("th", c, scope="col") for c in head])),
            h("tbody", rows),
            id="results",
        ),
        class_="tablewrap",
        tabindex="0",
        role="region",
        aria_label="Table of results",
    )


def runs(s: Settings) -> list[Path]:
    """Run folders, newest first (a run id starts with its UTC time)."""
    if not s.runs_dir.is_dir():
        return []
    found = [d for d in s.runs_dir.iterdir() if d.is_dir() and RUN_ID.match(d.name)]
    return sorted(found, key=lambda d: d.name, reverse=True)


def _runs_page(s: Settings) -> Response:
    rows = []
    for d in runs(s):
        r = load(d)
        link = f"/runs/{d.name}"
        if isinstance(r, str):
            cells = [h("td", r, colspan=len(GROUPS) + 1)]
            rows.append(h("tr", h("th", d.name, scope="row"), cells))
            continue
        n = Counter(f.outcome for f in r.findings)
        rows.append(
            h(
                "tr",
                h("th", h("a", address(r), href=link), scope="row"),
                h("td", when(r.started_at)),
                [h("td", n[o]) for o, _ in GROUPS],
            )
        )
    title = "Tested pages"
    if not rows:
        return _page(
            title,
            h("h1", title),
            h(
                "p",
                "No runs yet. Test a page with ",
                h("code", "uv run tobi508 test https://www.section508.gov/"),
                ", then reload this page.",
            ),
        )
    head = ["Page", "Tested", *(name for _, name in GROUPS)]
    table = _table(head, rows, "Newest first. The numbers count tests.")
    return _page(title, h("h1", title), table, _expiry_note(s))


def _expiry_note(s: Settings) -> Html:
    return h(
        "p",
        f"Runs are working files: a new run deletes those older than "
        f"{s.run_ttl_hours:g} hours. Open a run to see how to keep it.",
        class_="note",
    )


# ── One run ──────────────────────────────────────────────────────────────────


def _figures(run_id: str, pictures: list[Picture]) -> Html | None:
    if not pictures:
        return None
    figures = []
    for p in pictures:
        src = f"/runs/{run_id}/{quote(p.path)}"
        # The caption names the picture; what it shows is in the text before.
        img = h("img", src=src, alt=p.caption, loading="lazy")
        figures.append(
            h("figure", h("figcaption", p.caption + ":"), h("a", img, href=src))
        )
    return h("div", figures, class_="figures")


def _places(run_id: str, places: list[Place]) -> Html:
    items = [
        h(
            "li",
            p.text,
            [h("p", h("strong", f"{k}: "), x) for k, x in p.facts],
            [h("p", h("strong", "Why the LLM was unsure: "), x) for x in p.unsure],
            _figures(run_id, p.pictures),
        )
        for p in places
        if p.text or p.facts or p.unsure or p.pictures
    ]
    return h("ul", items, class_="plain") if items else Html("")


def _more(label: str, *body: object) -> Html:
    return h("details", h("summary", label), *body, class_="audit")


def _list(run_id: str, p: PlaceList) -> list[object]:
    """Places under their heading; those to check under their question."""
    asks = [
        (
            h("h4", a.question),
            h(
                "ul",
                [h("li", h("strong", k), " ", x) for k, x in a.decide],
                class_="plain",
            ),
        )
        for a in p.asks
    ]
    places = _places(run_id, p.first)
    return [
        asks or h("h4", p.title),
        h("p", h("strong", "Where to look:")) if asks and places else None,
        places,
        _more(f"{len(p.more)} more like these", _places(run_id, p.more))
        if p.more
        else None,
    ]


def _tag(g: Group) -> Html:
    return h("span", g.word, class_=f"res {TAGS[g.outcome]}")


def _test(run_id: str, g: Group, t: Test) -> Html:
    links = [
        h("li", h("a", f"W3C: understanding {name}", href=url)) for name, url in t.links
    ]
    return h(
        "section",
        h("h3", t.name, id=f"t{t.id}"),
        h("p", _tag(g), " ", t.summary),
        [_list(run_id, p) for p in t.places],
        _more(t.quiet_label, _places(run_id, t.quiet)) if t.quiet else None,
        _more(
            "About this test",
            h("p", h("strong", "What TOBI does: "), t.coverage),
            h("ul", links, class_="plain") if links else None,
        ),
        class_="test",
    )


def _index(v: RunView) -> Html:
    """Every test in SCRT's order and columns, linked to its detail below."""
    rows = [
        h(
            "tr",
            h("th", t.id, scope="row", class_="c-id"),
            h("td", h("a", t.short_name, href=f"#t{t.id}"), class_="c-name"),
            h("td", t.condition, class_="c-cond"),
            h("td", _tag(g), class_="c-result"),
        )
        for t, g in v.in_order()
    ]
    return _table(["Test ID", "Test Name", "Test Condition", "Test Result"], rows)


def _run_page(s: Settings, run_id: str) -> Response:
    run_dir = s.runs_dir / run_id
    if not RUN_ID.match(run_id) or not run_dir.is_dir():
        return _not_found()
    r = load(run_dir)
    if isinstance(r, str):
        return _page(run_id, h("h1", run_id), h("p", r + "."))
    v = view(r, run_dir, s.run_ttl_hours)
    title = f"Results for {v.address}"
    facts = [(h("dt", k), h("dd", x)) for k, x in v.facts]
    files = [
        h("li", h("a", name, href=f"/runs/{run_id}/{file}"), f": {what}")
        for file, name, what in FILES
    ]
    return _page(
        title,
        h("h1", "Results for ", h("a", v.link, href=v.link) if v.link else v.address),
        h("p", v.disclaimer, class_="note"),
        h("dl", facts, class_="fields"),
        h("h2", "Keep these results"),
        h(
            "p",
            "To keep everything on this page, with its pictures, write it as Markdown "
            "and then copy the run's folder:",
        ),
        h(
            "ul",
            h("li", h("code", MARKDOWN + run_id)),
            h("li", h("code", run_dir)),
            class_="plain",
        ),
        h("p", "Or download one file, without the pictures or the questions below:"),
        h("ul", files, class_="plain"),
        [
            h("h2", "Problems during the run"),
            h("ul", [h("li", e) for e in v.errors], class_="plain"),
        ]
        if v.errors
        else None,
        [
            h("h2", "To finish more tests"),
            h("p", "Test the page again with these options:"),
            h("ul", [h("li", h("code", c)) for c in v.again], class_="plain"),
        ]
        if v.again
        else None,
        h("h2", "Test Results"),
        _index(v),
        [
            (
                h("h2", f"{g.word} ({len(g.tests)})"),
                [_test(run_id, g, t) for t in g.tests],
            )
            for g in v.groups
        ],
    )


# ── Files ────────────────────────────────────────────────────────────────────


def _download_name(run_dir: Path, name: str) -> str:
    """'www.nasa.gov-missions.report.json': the page's address, so that saved
    files can be told apart."""
    r = load(run_dir)
    stem = run_dir.name
    if isinstance(r, Report):
        p = urlsplit(r.final_url or r.target)
        words = f"{p.hostname or ''}{p.path}" if p.hostname else Path(p.path).stem
        stem = re.sub(r"[^A-Za-z0-9.]+", "-", words).strip("-.")[:80] or stem
    return f"{stem}.{name}"


def _file(s: Settings, run_id: str, path: str) -> Response:
    media = IMAGES.get(Path(path).suffix.lower())
    if media is None and path not in DOWNLOADS:
        return _not_found()
    try:
        target = run_file(run_id, path, s.runs_dir)
    except ValueError:
        return _not_found()
    if media:
        return FileResponse(target, media_type=media, headers=HEADERS)
    return FileResponse(
        target,
        media_type="application/json",
        headers=HEADERS,
        filename=_download_name(s.runs_dir / run_id, path),
    )


# ── The app ──────────────────────────────────────────────────────────────────


def _keyed(key: str) -> Middleware:
    """Answers a request that holds the key, in its address once and then in a
    cookie. The cookie is named for its key, so two servers on one computer
    (cookies ignore the port) do not replace each other's."""
    cookie = "tobi-results-" + hashlib.sha256(key.encode()).hexdigest()[:12]

    def same(given: str | None) -> bool:
        return secrets.compare_digest((given or "").encode(), key.encode())

    async def check(request: Request, call_next) -> Response:
        if same(request.query_params.get("key")):
            # Off the address, so that it is not in the history or a bookmark.
            # One leading slash: "//host" would be another site.
            to = quote("/" + request.url.path.lstrip("/"))
            r = RedirectResponse(to, status_code=303, headers=HEADERS)
            r.set_cookie(cookie, key, httponly=True, samesite="lax")
            return r
        if same(request.cookies.get(cookie)):
            return await call_next(request)
        return _no_key()

    return Middleware(BaseHTTPMiddleware, dispatch=check)


def build(s: Settings, key: str) -> Starlette:
    # Plain functions: Starlette runs them in a thread, so a large report
    # does not hold up the rest of a page's pictures.
    def listing(request: Request) -> Response:
        return _runs_page(s)

    def run(request: Request) -> Response:
        return _run_page(s, request.path_params["run_id"])

    def file(request: Request) -> Response:
        return _file(s, request.path_params["run_id"], request.path_params["path"])

    def style(request: Request) -> Response:
        text = "\n".join(p.read_text("utf-8") for p in STYLES)
        return Response(text, media_type="text/css", headers=HEADERS)

    return Starlette(
        routes=[
            Route("/", listing),
            Route("/style.css", style),
            Route("/runs/{run_id}", run),
            Route("/runs/{run_id}/{path:path}", file),
        ],
        middleware=[
            Middleware(
                TrustedHostMiddleware,
                allowed_hosts=[HOST, "localhost"],
                www_redirect=False,
            ),
            _keyed(key),
        ],
    )


def serve(s: Settings, port: int = PORT, run_id: str | None = None) -> int:
    """Serve the page until Ctrl+C, and print its address, or one run's.
    Returns the exit status."""
    import uvicorn

    if s.auth != "none":
        # A signed-in server's runs belong to the people who made them.
        print("The results page shows every run, so it is not for a server with AUTH.")
        return 1
    if run_id is not None and run_id not in [d.name for d in runs(s)]:
        print(f"No run {run_id} here.")
        return 1
    try:
        sock = socket.create_server((HOST, port))
    except (OSError, OverflowError):
        print(f"Port {port} is in use or not allowed; choose another with --port.")
        return 1
    key = secrets.token_urlsafe(24)
    page = f"runs/{run_id}" if run_id else ""
    address = f"http://{HOST}:{sock.getsockname()[1]}/{page}?key={key}"
    print(f"Results: open {address} in a browser. Ctrl+C stops it.", flush=True)
    server = uvicorn.Server(
        uvicorn.Config(build(s, key), log_level="warning", access_log=False)
    )
    try:
        server.run(sockets=[sock])
    except KeyboardInterrupt:
        pass
    return 0
