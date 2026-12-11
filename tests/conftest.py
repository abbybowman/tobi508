"""Shared fixtures: settings for tests, a browser, and a local HTTP server.

Tests use Playwright's bundled Chromium, headless, unless overridden:
  TEST_BROWSER_CHANNEL=chrome   use installed Google Chrome
  TEST_HEADED=1                 show the browser
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import random
import re
import shutil
import threading
import time
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import pytest_asyncio
from playwright.async_api import async_playwright

from tobi508 import egress
from tobi508.browser import launch_browser
from tobi508.config import Settings
from tobi508.egress import EgressProxy

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        allowed_domains=["127.0.0.1"],
        dev_mode=True,
        browser_channel=os.getenv("TEST_BROWSER_CHANNEL", "chromium"),
        headless=os.getenv("TEST_HEADED") != "1",
        browser_args=[
            "--disable-features=LocalNetworkAccessChecks",
            # Tests never use the network: the vendored Baseline page loads
            # jQuery from cdnjs (which its own wrong SRI hash blocks anyway).
            "--host-resolver-rules=MAP cdnjs.cloudflare.com ~NOTFOUND",
        ],
        runs_dir=tmp_path / "runs",
        # The fixture servers listen on 127.0.0.1 only (any port). 127.0.0.2
        # stays refused: tests use it as a sentinel for leaks.
        dev_allowed_addresses=["127.0.0.1/32"],
        # Tool tests read a finished result from one call, even on a loaded
        # machine; the job tests in test_tools.py lower it on purpose.
        call_wait_s=600,
        # The rule tests were built on the 120 s limit (a page refused early,
        # a walk cut short): keep it for them; the server's default is 600 s.
        run_limit_s=120,
        # Each test records its pages afresh; test_pagecache.py turns the
        # cache on for itself.
        page_cache_s=0,
    )


async def offline_resolver(host: str, port: int) -> list[str]:
    """Tests never use the network: only IP literals and localhost resolve."""
    import ipaddress

    if host == "localhost":
        return ["127.0.0.1"]
    try:
        return [str(ipaddress.ip_address(host))]
    except ValueError:
        raise OSError(f"offline: {host} not resolved") from None


@pytest.fixture(autouse=True)
def _offline_dns(monkeypatch):
    monkeypatch.setattr(egress, "RESOLVER", offline_resolver)


@pytest_asyncio.fixture
async def browser(settings: Settings):
    async with EgressProxy(settings) as proxy, async_playwright() as pw:
        b = await launch_browser(pw, settings, proxy)
        yield b
        await b.close()


@functools.lru_cache(maxsize=1)
def _big_jpeg() -> bytes:
    """A JPEG over 5 MB: noise at full quality (2.B 1.5.0)."""
    import io
    import os

    from PIL import Image

    img = Image.frombytes("RGB", (1800, 1800), os.urandom(1800 * 1800 * 3))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=100)
    assert out.tell() > 5_000_000
    return out.getvalue()


def _gif(forever: bool) -> bytes:
    """An animated GIF: 20 frames of 100 ms (2 s), looping forever or once."""
    import io

    from PIL import Image

    frames = [Image.new("RGB", (40, 40), (12 * i, 0, 255 - 12 * i)) for i in range(20)]
    out = io.BytesIO()
    extra = {"loop": 0} if forever else {}
    frames[0].save(
        out, "GIF", save_all=True, append_images=frames[1:], duration=100, **extra
    )
    return out.getvalue()


def _tone(seconds: int = 4, rate: int = 8000, loud: bool = True) -> bytes:
    import io
    import math
    import struct
    import wave

    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(
            b"".join(
                struct.pack(
                    "<h", int(12000 * loud * math.sin(2 * math.pi * 440 * i / rate))
                )
                for i in range(seconds * rate)
            )
        )
    return out.getvalue()


def _media_3a():
    """tests/fixtures/3a/make_media.py (its folder name is not a package)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "make_media_3a", FIXTURES / "3a" / "make_media.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_FIXTURE_FILES: dict[str, Path] = {}


def _fixture_file(path: str) -> Path | None:
    """The fixture file for a request path (`/4c/f01.html`), from a map of the
    .html and .js files under FIXTURES, rescanned when a path is not in it
    (a test may add a page while the server runs)."""
    global _FIXTURE_FILES
    key = path.lstrip("/")
    if key not in _FIXTURE_FILES:
        _FIXTURE_FILES = {
            f.relative_to(FIXTURES).as_posix(): f
            for f in FIXTURES.rglob("*")
            if f.suffix in (".html", ".js", ".json") and f.is_file()
        }
    return _FIXTURE_FILES.get(key)


# A 1 x 1 PNG: guard CN's many-images page needs 31 distinct image addresses.
_DOT_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


_NOT_FOUND = (
    b"<!doctype html><html lang=en><head><title>Page not found</title></head>"
    b"<body><main><h1>Page not found</h1>"
    + b"<p>The page you asked for is not on this site.</p>" * 12
    + b"</main></body></html>"
)


class _Handler(http.server.BaseHTTPRequestHandler):
    hits: Counter  # set per server

    def log_message(self, *args) -> None:
        pass

    def _send(self, status: int, body: bytes = b"", ctype="text/html", **headers):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        port = self.server.server_address[1]
        self.hits[(self.headers.get("Host", "").split(":")[0], self.path)] += 1
        nonce = str(random.random())
        routes = {
            "/redir-ok": (302, {"Location": "/hop"}),
            "/hop": (301, {"Location": "/dyn"}),
            "/redir-bad": (302, {"Location": f"http://localhost:{port}/landed"}),
            "/redir-bad-2": (302, {"Location": "/hop-bad"}),
            "/hop-bad": (302, {"Location": f"http://localhost:{port}/landed"}),
            # 19.A 1.21.0: a page the site search lists that redirects to the
            # tested page (round 3: /home to /).
            "/19a/sr/old-feedback.html": (301, {"Location": "/19a/sr/fb2.html"}),
            # 19.A 1.11.0: a child page that leaves the site (not checked).
            "/19a/gone/away.html": (
                302,
                {"Location": f"http://localhost:{port}/landed"},
            ),
        }
        if self.path in routes:
            status, headers = routes[self.path]
            return self._send(status, **headers)
        if self.path == "/slow.html":  # answers after the run's time limit
            time.sleep(16)
            return self._send(200, b"<!doctype html><title>slow</title><p>late")
        if self.path == "/framed":  # a cross-site iframe (localhost vs 127.0.0.1)
            body = (
                "<!doctype html><html lang=en><title>framed</title>"
                "<a href='#top'>Top link</a>"
                f"<iframe title=inner src='http://localhost:{port}/inner'></iframe>"
            )
            return self._send(200, body.encode())
        if self.path == "/csp.html":  # a policy that forbids inline scripts
            body = "<!doctype html><html lang=en><title>csp</title><p>Policy</p>"
            return self._send(
                200, body.encode(), **{"Content-Security-Policy": "script-src 'self'"}
            )
        if self.path == "/inner":
            body = "<!doctype html><title>inner</title><button>Inner</button>"
            return self._send(200, body.encode())
        if self.path == "/tone.wav":  # 4 s, 440 Hz (2.A-2.D fixtures; no files)
            return self._send(200, _tone(), "audio/wav")
        if self.path.startswith("/3a/media/"):  # 3.A (fixtures/3a/make_media.py)
            name = self.path.removeprefix("/3a/media/")
            body = _media_3a().gif(name)
            if body is not None:
                return self._send(200, body, "image/gif")
            f = FIXTURES / "3a" / "media" / name
            if name.endswith(".webm") and f.is_file():
                return self._send(200, f.read_bytes(), "video/webm")
        if self.path in ("/anim-forever.gif", "/anim-once.gif"):  # 2.B, G152
            return self._send(
                200, _gif(forever=self.path == "/anim-forever.gif"), "image/gif"
            )
        tone = re.fullmatch(r"/(tone|silence)(\d+)\.wav", self.path)
        if tone:  # /tone20.wav: 20 s; /silence20.wav: 20 s of silence
            secs = int(tone.group(2))
            return self._send(
                200, _tone(secs, loud=tone.group(1) == "tone"), "audio/wav"
            )
        if self.path.split("?")[0] == "/dot.png":  # one tiny PNG, any query (count)
            return self._send(200, _DOT_PNG, "image/png")
        if self.path == "/big.jpg":  # a JPEG over 5 MB (2.B 1.5.0: read by type)
            return self._send(200, _big_jpeg(), "image/jpeg")
        if self.path == "/moved-dot.png":  # a 302 to the dot (2.B 1.5.0)
            self.send_response(302)
            self.send_header("Location", "/dot.png?n=moved")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path.startswith("/signin/auth?"):
            # A silent sign-in check, as Keycloak answers one for a visitor
            # who is not signed in: back to the page's own redirect address
            # with the request's state (step 10, round 3's Data Governance
            # pages). Only a path on this server is used as the target.
            q = parse_qs(urlsplit(self.path).query)
            target = urlsplit(q.get("redirect_uri", ["/"])[0]).path or "/"
            state = q.get("state", [""])[0]
            self.send_response(302)
            self.send_header("Location", f"{target}#error=login_required&state={state}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path == "/data.json":
            return self._send(
                200, json.dumps({"n": nonce}).encode(), "application/json"
            )
        if self.path in ("/dyn", "/landed"):
            body = (
                "<!doctype html><html lang=en><title>dyn</title>"
                f"<p id=srv>{nonce}</p><p id=xhr></p><button>Go</button>"
                "<script>fetch('/data.json').then(r=>r.json())"
                ".then(j=>{xhr.textContent=j.n})</script>"
            )
            return self._send(200, body.encode())
        route = self.path.split("?")[0]
        if route.startswith("/19a/api/"):  # 19.A 1.14.0: an API, not a page
            return self._send(200, b'{"items": []}', "application/json")
        if route in ("/stamp", "/listing"):  # K-01 (9.A-9.C, 19.A)
            # /stamp: one page whose bytes change on every request (a stamp),
            # whatever the query. /listing: one path, other content per
            # ?page= (the nearest case that must still be compared).
            nav = "".join(
                f'<li><a href="/nav{i}">Section {i} programs</a></li>'
                for i in range(25 if route == "/stamp" else 10)
            )
            if route == "/stamp":
                main = f"<h1>Stamped page</h1><p>Rendered at {nonce}</p>"
            else:
                page = parse_qs(urlsplit(self.path).query).get("page", ["1"])[0]
                items = "".join(
                    f'<li><a href="/item-{page}-{i}">Item {page} number {i}</a></li>'
                    for i in range(25)
                )
                main = f"<h1>Listing</h1><ul>{items}</ul>"
            body = (
                "<!doctype html><html lang=en><head><title>K-01</title></head><body>"
                f"<header><nav aria-label='Main'><ul>{nav}</ul></nav></header>"
                f"<main>{main}</main></body></html>"
            )
            return self._send(200, body.encode())
        path = self.path.split("?")[0]  # fixtures may add a query (F29 paging)
        # Only fixture files the server found by scanning the fixtures folder
        # are served: the request is looked up as a key, never joined into a
        # path, so no request can name a file outside it.
        fixture = _fixture_file(path)
        if path.endswith("/") and fixture is None:
            # A directory address, as most servers answer it (19.A aliases):
            # its dir.html when the fixture folder has one (a page that is
            # not its index.html), else its index.html.
            fixture = _fixture_file(path + "dir.html") or _fixture_file(
                path + "index.html"
            )
            if fixture is not None:
                return self._send(200, fixture.read_bytes())
        if path.endswith(".html") and fixture is not None:
            return self._send(200, fixture.read_bytes())
        if path.endswith(".js") and fixture is not None:  # lazy/ chunks
            return self._send(200, fixture.read_bytes(), "text/javascript")
        if path.endswith(".json") and fixture is not None:  # 19a/ search results
            return self._send(200, fixture.read_bytes(), "application/json")
        # A full "not found" page, as real sites send: Chrome replaces a
        # bare one with its own error page, and the HAR of that load never
        # finishes writing (19.A 1.11.0 loads a site's parent and home page;
        # docs/solutions/multi-page.md).
        self._send(404, _NOT_FOUND)


class LocalServer:
    def __init__(self) -> None:
        handler = type("H", (_Handler,), {"hits": Counter()})
        self.hits = handler.hits
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def server():
    s = LocalServer()
    yield s
    s.stop()


def noop_log(*args, **kwargs) -> None:
    pass


ACT_ROOT = FIXTURES / "act"


class _ActHandler(http.server.SimpleHTTPRequestHandler):
    """Serves tests/fixtures/act as the web root (ACT pages use /WAI/... paths)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ACT_ROOT), **kwargs)

    def log_message(self, *args) -> None:
        pass


@pytest.fixture(scope="session")
def act_server():
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _ActHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


BASELINE_ROOT = FIXTURES / "baseline"


class _BaselineHandler(http.server.SimpleHTTPRequestHandler):
    """Serves tests/fixtures/baseline (Section 508 Baseline Alignment pages)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASELINE_ROOT), **kwargs)

    def log_message(self, *args) -> None:
        pass


@pytest.fixture(scope="session")
def baseline_server():
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _BaselineHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_auto_num_workers(config):
    """-n auto: one worker per CPU this container may use, not per CPU it sees.

    xdist counts the CPUs the scheduler shows (sched_getaffinity), which in a
    Kubernetes pod is every core of the node; the pod's CPU limit lives in the
    cgroup. On VAST (4-CPU limit) that started a Chromium per node core and the
    run stalled with no output. PYTEST_XDIST_AUTO_NUM_WORKERS still wins."""
    if os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS"):
        return None  # xdist's own hook reads it
    seen = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else 0
    seen = seen or os.cpu_count() or 1
    try:  # cgroup v2: "max 100000" or "<quota> <period>"
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        limit = int(quota) // int(period) if quota != "max" else seen
    except (OSError, ValueError):
        try:  # cgroup v1
            cg = Path("/sys/fs/cgroup/cpu")
            quota = int((cg / "cpu.cfs_quota_us").read_text())
            period = int((cg / "cpu.cfs_period_us").read_text())
            limit = quota // period if quota > 0 else seen
        except (OSError, ValueError):
            limit = seen
    return max(1, min(seen, limit))


def pytest_report_header(config):
    """What the machine gives the run, on the log's first lines: a flaky test
    on a CI runner can then be read beside its CPUs and load (#151)."""
    seen = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else 0
    try:
        quota = Path("/sys/fs/cgroup/cpu.max").read_text().strip()
    except OSError:
        quota = "not set"
    try:
        load = " ".join(f"{x:.2f}" for x in os.getloadavg())
    except OSError:
        load = "unknown"
    cpus = seen or os.cpu_count()
    return f"machine: {cpus} CPUs seen, cgroup cpu.max {quota}, load {load}"


# A failed test's evidence, kept for CI to upload (#151: flaky tests that fail
# only on GitHub's runners, whose logs say only the outcome). Set
# TOBI_KEEP_FAILED_RUNS to a folder; each failed test's run folders are
# copied there, text only (no recordings or pictures).
KEEP_SUFFIXES = (".json", ".jsonl")
KEEP_MAX_BYTES = 5_000_000


def keep_run_text(runs: Path, dest: Path) -> int:
    """Copy the .json and .jsonl files under `runs` to `dest`, keeping their
    paths; returns how many."""
    n = 0
    for f in sorted(runs.rglob("*")):
        if not f.is_file() or f.suffix not in KEEP_SUFFIXES:
            continue
        if f.stat().st_size > KEEP_MAX_BYTES:
            continue
        out = dest / f.relative_to(runs)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, out)
        n += 1
    return n


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    rep = yield
    keep = os.environ.get("TOBI_KEEP_FAILED_RUNS")
    if keep and rep.when == "call" and rep.failed:
        s = getattr(item, "funcargs", {}).get("settings")
        runs = getattr(s, "runs_dir", None)
        if runs is not None and Path(runs).is_dir():
            name = re.sub(r"[^A-Za-z0-9._-]+", "_", item.nodeid)[:150]
            keep_run_text(Path(runs), Path(keep) / name)
    return rep


def pytest_sessionstart(session):
    # Only the controller clears the scores (pytest-xdist workers have a
    # workerinput); a worker clearing them would delete the others' results.
    if not hasattr(session.config, "workerinput"):
        from .scoring import clear_scores

        clear_scores()


# Progress for long and headed runs, which print only dots under -q (Abby,
# 2026-11-02). Only the controller writes: xdist forwards every worker's reports.
PROGRESS = Path(__file__).parent.parent / "runs" / "test-progress.txt"
_progress = {"t0": time.monotonic(), "total": 0, "done": 0, "failed": []}


def pytest_collection_finish(session):
    _progress["total"] = len(session.items)  # serial runs


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_node_collection_finished(node, ids):
    _progress["total"] = len(ids)


def pytest_runtest_logreport(report):
    if os.environ.get("PYTEST_XDIST_WORKER"):
        return
    if report.failed:
        _progress["failed"].append(f"{report.nodeid} ({report.when})")
    if report.when == "call" or (report.when == "setup" and not report.passed):
        _progress["done"] += 1
    p = _progress
    took = time.monotonic() - p["t0"]
    eta = took / p["done"] * (p["total"] - p["done"]) if p["done"] else 0
    lines = [
        f"{p['done']} of {p['total']} done, {took / 60:.1f} min elapsed,"
        f" about {eta / 60:.0f} min left",
        f"last: {report.nodeid}",
        f"failed ({len(p['failed'])}):",
        *p["failed"],
    ]
    PROGRESS.parent.mkdir(exist_ok=True)
    PROGRESS.write_text("\n".join(lines) + "\n")


def pytest_terminal_summary(terminalreporter):
    from .scoring import report_lines

    for line in report_lines():
        terminalreporter.write_line(line)
