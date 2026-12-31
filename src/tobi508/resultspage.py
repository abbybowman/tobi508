"""A local, read-only page of the runs in `runs/` (#184): `tobi508 results`.

For a person with no agent: the list of runs, and for each run every test's
result, its explanation, its screenshots and what a person needs to check.
It shows what report.json says; no outcome is decided here, and nothing can
be changed from it.

It is an app of its own, never part of the MCP server, so a hosted server
does not have it. How it is kept safe (docs/SECURITY-CONTROLS.md):

  * it listens on 127.0.0.1 only, answers only GET, and refuses a Host that
    is not this machine (a web page that points its own name here);
  * the pages have no script, and their Content-Security-Policy allows none.
    Every value goes through `h`, which escapes it: names, quotes and
    addresses in a report come from tested pages;
  * of a run's files it serves its screenshots, report.json and
    pre-scrt.json, the last two only as downloads.
"""

from __future__ import annotations

import html
import re
import socket
from collections import Counter
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlsplit

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, Response
from starlette.routing import Route

from tobi508 import catalog
from tobi508.config import Settings
from tobi508.explain import (
    BRIEF_PLACES,
    QUIET,
    place_text,
    summary_text,
    tool_coverage,
)
from tobi508.models import (
    NOT_CERTIFIED_DISCLAIMER,
    Finding,
    Instance,
    OpenQuestion,
    Outcome,
    Report,
    unsure_by_server,
)
from tobi508.person import command, for_person, printable
from tobi508.resources.runs import RUN_ID, SCHEME, run_file
from tobi508.runlog import expires_at

HOST = "127.0.0.1"
PORT = 8508
CSS = Path(__file__).resolve().parent / "results" / "style.css"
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
# Pictures a page may show. Not SVG, which can hold script.
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif"}
DOWNLOADS = ("pre-scrt.json", "report.json")

# Each outcome's words, in the order a person reads them.
SECTIONS = (
    (Outcome.FAIL, "Failed", "fail"),
    (Outcome.NEEDS_REVIEW, "Needs a person", "review"),
    (Outcome.PASS, "Passed", "pass"),
    (Outcome.DNA, "Does not apply", "dna"),
    (Outcome.NOT_TESTED, "Not tested", "nt"),
)
# What 4.D's pictures show, by the end of their file names.
CAPTIONS = {
    "-on": "With keyboard focus",
    "-on-marked": "With keyboard focus, element outlined",
    "-off": "Without keyboard focus",
    "-diff": "What changed",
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
            h("a", "Skip to the results", href="#main", class_="skip"),
            h(
                "header",
                h("p", h("a", "TOBI results on this computer", href="/")),
                h("p", NOT_CERTIFIED_DISCLAIMER, class_="warn"),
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


def _when(t: datetime) -> str:
    return t.astimezone().strftime("%Y-%m-%d %H:%M")


# ── Runs ─────────────────────────────────────────────────────────────────────


def _load(run_dir: Path) -> Report | str:
    """The run's report, or why there is none to show."""
    path = run_dir / "report.json"
    if not path.is_file():
        return "Still running, or stopped before it finished"
    try:
        return Report.model_validate_json(path.read_text("utf-8"))
    except (OSError, ValueError):
        return "Its report cannot be read by this version of TOBI"


def _runs(s: Settings) -> list[Path]:
    """Run folders, newest first (a run id starts with its UTC time)."""
    if not s.runs_dir.is_dir():
        return []
    found = [d for d in s.runs_dir.iterdir() if d.is_dir() and RUN_ID.match(d.name)]
    return sorted(found, key=lambda d: d.name, reverse=True)


def _address(r: Report) -> str:
    return printable(r.final_url or r.target)


def _runs_page(s: Settings) -> Response:
    rows = []
    for d in _runs(s):
        r = _load(d)
        link = f"/runs/{d.name}"
        if isinstance(r, str):
            cells = [h("td", r, colspan=len(SECTIONS))]
            rows.append(h("tr", h("th", d.name, scope="row"), cells))
            continue
        n = Counter(f.outcome for f in r.findings)
        rows.append(
            h(
                "tr",
                h("th", h("a", _address(r), href=link), scope="row"),
                h("td", _when(r.started_at)),
                [h("td", n[o]) for o, _, _ in SECTIONS[:4]],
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
    head = ["Page", "Tested", *(name for _, name, _ in SECTIONS[:4])]
    table = h(
        "table",
        h("caption", "Newest first. The numbers count tests."),
        h("thead", h("tr", [h("th", c, scope="col") for c in head])),
        h("tbody", rows),
    )
    return _page(
        title, h("h1", title), h("div", table, class_="scroll"), _expiry_note(s)
    )


def _expiry_note(s: Settings) -> Html:
    return h(
        "p",
        f"Runs are working files: a new run deletes those older than "
        f"{s.run_ttl_hours:g} hours. Open a run and download its files to keep it.",
        class_="note",
    )


# ── One run ──────────────────────────────────────────────────────────────────


def _pictures(run_id: str, refs: Iterable[str]) -> list[str]:
    """The pictures among evidence paths (relative to the run, or run://
    links to this same run), once each, in order."""
    mine = f"{SCHEME}{run_id}/"
    out: dict[str, None] = {}
    for ref in refs:
        path = ref.removeprefix(mine)
        if "://" not in path and Path(path).suffix.lower() in IMAGES:
            out[path] = None
    return list(out)


def _figures(run_id: str, paths: list[str]) -> Html | None:
    if not paths:
        return None
    figures = []
    for n, path in enumerate(paths, 1):
        stem = Path(path).stem
        end = max((e for e in CAPTIONS if stem.endswith(e)), key=len, default="")
        caption = CAPTIONS.get(end, "Screenshot")
        if len(paths) > 1:
            caption = f"{n} of {len(paths)}: {caption}"
        src = f"/runs/{run_id}/{quote(path)}"
        figures.append(
            h(
                "figure",
                h(
                    "a",
                    # The caption beside it names the picture; what it shows
                    # is in the text before it.
                    h("img", src=src, alt=caption, loading="lazy"),
                    href=src,
                ),
                h("figcaption", caption),
            )
        )
    return h("div", figures, class_="figures")


def _place(run_id: str, i: Instance) -> Html:
    return h(
        "li",
        for_person(place_text(i)),
        _figures(run_id, _pictures(run_id, i.evidence_refs)),
    )


def _places(run_id: str, f: Finding) -> list[Html]:
    loud = [i for i in f.instances if i.outcome not in QUIET]
    quiet = [i for i in f.instances if i.outcome in QUIET]
    if f.outcome in QUIET:
        loud, quiet = [], f.instances
    out = []
    if loud:
        failed = f.outcome is Outcome.FAIL
        out.append(h("h4", "Where it failed" if failed else "What to check"))
        out.append(h("ul", [_place(run_id, i) for i in loud[:BRIEF_PLACES]]))
    if more := loud[BRIEF_PLACES:]:
        out.append(_more(run_id, f"{len(more)} more places like these", more))
    if quiet:
        noun = "place" if len(quiet) == 1 else "places"
        label = f"{len(quiet)} {noun} that passed or did not apply"
        out.append(_more(run_id, label, quiet))
    return out


def _more(run_id: str, label: str, places: list[Instance]) -> Html:
    return h(
        "details",
        h("summary", label),
        h("ul", [_place(run_id, i) for i in places]),
    )


def _questions(r: Report, f: Finding) -> list[Html]:
    """What is still to be judged: questions nobody answered, and those the
    judge model was unsure about, with its reasons."""
    waiting: list[tuple[OpenQuestion, str]] = [
        (q, "") for q in r.open_questions if q.test_id == f.test_id
    ]
    unsure = set(unsure_by_server(r))
    for a in r.answers:
        if a.question.question_id in unsure and a.question.test_id == f.test_id:
            why = (a.answer.choice.reasons if a.answer.choice else "") or (
                a.answer.rationale
            )
            waiting.append((a.question, why))
    if not waiting:
        return []
    shown = {p for i in f.instances for p in _pictures(r.run_id, i.evidence_refs)}
    items = []
    for q, why in waiting:
        extra = [p for p in _pictures(r.run_id, q.evidence_paths) if p not in shown]
        items.append(
            h(
                "li",
                h("p", printable(q.question)),
                h("p", h("strong", "How to decide: "), printable(q.rubric)),
                h("p", h("strong", "The model was unsure: "), printable(why))
                if why
                else None,
                _figures(r.run_id, extra),
            )
        )
    n = len(waiting)
    label = f"{n} question{'s' if n != 1 else ''} to settle, as written for a model"
    return [h("details", h("summary", label), h("ol", items))]


def _about(test_id: str) -> Html:
    links = [
        h("li", h("a", f"W3C: understanding {_topic(url)}", href=url))
        for url in catalog.understanding_urls(test_id)
    ]
    return h(
        "details",
        h("summary", "About this test"),
        h("p", h("strong", "Trusted Tester condition: "), _condition(test_id)),
        h("p", h("strong", "What TOBI does: "), tool_coverage(test_id)),
        h("ul", links) if links else None,
    )


def _topic(url: str) -> str:
    """'.../Understanding/headings-and-labels.html' -> 'headings and labels'."""
    return Path(urlsplit(url).path).stem.replace("-", " ")


def _condition(test_id: str) -> str:
    return catalog.tests()[test_id]["condition"]


def _finding(r: Report, f: Finding, word: str, css: str) -> Html:
    return h(
        "section",
        h("h3", catalog.display_name(f.test_id.value)),
        h("p", h("strong", f"{word}. "), for_person(summary_text(f))),
        h("p", for_person(f.partly_checked) + ".") if f.partly_checked else None,
        _places(r.run_id, f),
        _questions(r, f),
        _about(f.test_id.value),
        class_=f"test {css}",
    )


def _run_page(s: Settings, run_id: str) -> Response:
    run_dir = s.runs_dir / run_id
    if not RUN_ID.match(run_id) or not run_dir.is_dir():
        return _not_found()
    r = _load(run_dir)
    if isinstance(r, str):
        return _page(run_id, h("h1", run_id), h("p", r + "."))
    address = _address(r)
    scheme = urlsplit(address).scheme
    facts = [
        (
            "Page",
            h("a", address, href=address) if scheme in ("http", "https") else address,
        ),
        ("Tested", _when(r.started_at)),
        (
            "Compared with",
            ", ".join(printable(p.url) for p in r.other_pages) or "No other pages",
        ),
        ("Browser", f"{r.versions.browser_channel} {r.versions.browser or ''}".strip()),
        ("Run", run_id),
        (
            "Kept until",
            f"{_when(expires_at(run_dir, s.run_ttl_hours))}; a later run deletes it",
        ),
    ]
    present = [
        (o, word, css, [f for f in r.findings if f.outcome is o])
        for o, word, css in SECTIONS
    ]
    present = [p for p in present if p[3]]
    calls = [c for c in (command(c) for c in r.follow_up_calls) if c]
    return _page(
        f"Results for {address}",
        h("h1", f"Results for {address}"),
        h("dl", [(h("dt", k), h("dd", v)) for k, v in facts]),
        h(
            "ul",
            [
                h("li", h("a", f"{word}: {len(fs)}", href=f"#{css}"))
                for _, word, css, fs in present
            ],
            class_="counts",
        ),
        h("p", "Download to keep:"),
        h(
            "ul",
            h(
                "li",
                h("a", "pre-SCRT file", href=f"/runs/{run_id}/pre-scrt.json"),
                ": the rows of DHS's SCRT report; opens in TOBI's viewer",
            ),
            h(
                "li",
                h("a", "Full record", href=f"/runs/{run_id}/report.json"),
                ": everything TOBI found, and the versions it used",
            ),
        ),
        [
            h("h2", "Problems during the run"),
            h("ul", [h("li", for_person(e)) for e in r.errors]),
        ]
        if r.errors
        else None,
        [
            h("h2", "To finish more tests"),
            h("p", "Test the page again with these options:"),
            h("ul", [h("li", h("code", c)) for c in calls]),
        ]
        if calls
        else None,
        [
            (
                h("h2", f"{word} ({len(fs)})", id=css),
                [_finding(r, f, word, css) for f in fs],
            )
            for _, word, css, fs in present
        ],
    )


# ── Files ────────────────────────────────────────────────────────────────────


def _download_name(run_dir: Path, name: str) -> str:
    """'www.nasa.gov-missions.report.json': the page's address, so that saved
    files can be told apart."""
    r = _load(run_dir)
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


def build(s: Settings) -> Starlette:
    # Plain functions: Starlette runs them in a thread, so a large report
    # does not hold up the rest of a page's pictures.
    def runs(request: Request) -> Response:
        return _runs_page(s)

    def run(request: Request) -> Response:
        return _run_page(s, request.path_params["run_id"])

    def file(request: Request) -> Response:
        return _file(s, request.path_params["run_id"], request.path_params["path"])

    def style(request: Request) -> Response:
        return FileResponse(CSS, media_type="text/css", headers=HEADERS)

    return Starlette(
        routes=[
            Route("/", runs),
            Route("/style.css", style),
            Route("/runs/{run_id}", run),
            Route("/runs/{run_id}/{path:path}", file),
        ],
        middleware=[
            Middleware(
                TrustedHostMiddleware,
                allowed_hosts=[HOST, "localhost"],
                www_redirect=False,
            )
        ],
    )


def serve(s: Settings, port: int = PORT) -> int:
    """Serve the page until Ctrl+C. Returns the exit status."""
    import uvicorn

    if s.auth != "none":
        # A signed-in server's runs belong to the people who made them.
        print("The results page shows every run, so it is not for a server with AUTH.")
        return 1
    try:
        sock = socket.create_server((HOST, port))
    except (OSError, OverflowError):
        print(f"Port {port} is in use or not allowed; choose another with --port.")
        return 1
    address = f"http://{HOST}:{sock.getsockname()[1]}/"
    print(f"Results: open {address} in a browser. Ctrl+C stops it.", flush=True)
    server = uvicorn.Server(
        uvicorn.Config(build(s), log_level="warning", access_log=False)
    )
    try:
        server.run(sockets=[sock])
    except KeyboardInterrupt:
        pass
    return 0
