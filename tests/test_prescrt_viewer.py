"""The demo viewer (demo/prescrt-viewer/viewer.html) opened from disk.

It shows SCRT and pre-SCRT files as text only, never as HTML, and makes no
network request. Offline: the page is a file:// URL and loads nothing else.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from tobi508 import scrt

from .conftest import FIXTURES

ROOT = Path(__file__).resolve().parents[1]
VIEWER_DIR = ROOT / "demo" / "prescrt-viewer"
VIEWER = VIEWER_DIR / "viewer.html"
SAMPLE = FIXTURES / "scrt" / "sample-scrt.json"
HOSTILE = '<img src=x onerror="window.__pwned=1"><script>window.__pwned=2</script>'
PNG = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
    "nGNgYGD4DwABBAEAwS2OUAAAAABJRU5ErkJggg=="
)


def _pre_scrt() -> str:
    tool = {"TestedBy": "tobi", "run": "r1"}
    people = [
        scrt.Contributor(C_Key="tobi", C_Type="Tool", C_Name="TOBI", C_Version="1.0"),
        scrt.Contributor(C_Key="claude", C_Type="Tool", C_Name="Claude Sonnet"),
        scrt.Contributor(
            C_Key="sam", C_Type="Person", C_Name=HOSTILE, C_ID="TT-SECRET"
        ),
    ]
    rows = [
        scrt.Row(TestID="4.A", TestResult=scrt.ScrtResult.PASS, **tool),
        scrt.Row(
            TestID="5.C",
            TestResult=scrt.ScrtResult.FAIL,
            TesterComment=HOSTILE,
            ImageSrc=PNG,
            **tool,
        ),
        scrt.Row(
            TestID="5.C",
            TestResult=scrt.ScrtResult.FAIL,
            location="javascript:alert(1)",
            ImageSrc="https://example.gov/x.png",
            parent=1,
            **tool,
        ),
        scrt.Row(
            TestID="9.A",
            needs_review=True,
            AssistedBy=["claude", "sam"],
            **tool,
        ),
        scrt.Row(
            TestID="1.A",
            needs_review=True,
            TesterComment="This test was not started: not yet.",
        ),
    ]
    return scrt.dump(scrt.PreScrt(Contributors=people, Criteria=rows))


async def _open(pw):
    browser = await pw.chromium.launch()
    page = await browser.new_page()
    errors: list[str] = []
    requests: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda m: errors.append(m.text) if m.type in ("error", "warning") else None,
    )
    page.on("request", lambda r: requests.append(r.url))
    await page.goto(VIEWER.as_uri())
    return browser, page, errors, requests


def test_viewer_html_is_built_from_its_sources():
    out = subprocess.run(
        [sys.executable, str(VIEWER_DIR / "build.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stdout + out.stderr


async def test_viewer_shows_scrt_and_pre_scrt_files_as_text(tmp_path):
    pre = tmp_path / "page.pre-scrt.json"
    pre.write_text(_pre_scrt())
    bad = tmp_path / "other.json"
    bad.write_text(json.dumps({"hello": "world"}))
    async with async_playwright() as pw:
        browser, page, errors, requests = await _open(pw)

        # An SCRT file: every row, a neutral line, no warning banner.
        await page.set_input_files("#primary-file", str(SAMPLE))
        await page.wait_for_selector("#results")
        rows = len(json.loads(SAMPLE.read_text())[0]["Criteria"])
        assert await page.locator("#results tbody tr").count() == rows
        assert "SCRT file" in await page.inner_text("#status")
        assert "a person's SCRT record" in await page.inner_text("#banner")
        assert await page.locator("#banner.warn").count() == 0

        # A pre-SCRT file: the banner with the file's disclaimer.
        await page.set_input_files("#primary-file", str(pre))
        await page.wait_for_selector("#results tbody tr >> nth=4")
        assert await page.locator("#results tbody tr").count() == 5
        assert "pre-SCRT file" in await page.inner_text("#status")
        banner = await page.inner_text("#banner.warn")
        assert "not a formal Trusted Tester report" in banner
        assert "no certified Trusted Tester is named" in banner
        assert scrt.PreScrt().disclaimer in banner

        needs = page.locator("#results tbody tr", has_text="9.A")
        assert "Not finished: a person needs to complete it" in await needs.inner_text()
        not_done = page.locator("#results tbody tr", has_text="1.A")
        assert "Not started" in await not_done.inner_text()

        # File text is shown as text and runs nothing; only data: images show.
        hostile = page.locator("#results tbody tr").nth(1)
        assert HOSTILE in await hostile.inner_text()
        assert await page.evaluate("window.__pwned") is None
        assert await page.locator("#results img[src='x']").count() == 0
        assert await page.locator("#results script").count() == 0
        assert await page.locator("#results img").count() == 1
        assert await page.locator("#results a").count() == 0
        child = page.locator("#results tbody tr.child")
        assert "https://example.gov/x.png" in await child.inner_text()

        # Filters: only rows needing a person.
        # A test someone started is told apart from one no one did; who is
        # behind "Who tested this", never with a Trusted Tester number.
        assert "Not finished" not in await not_done.inner_text()
        audit = await needs.locator("details.audit").text_content()
        assert "Tested by: TOBI 1.0" in audit and "r1" in audit
        assert "Assisted by: Claude Sonnet, " + HOSTILE in audit
        people = await page.locator("#contributors").text_content()
        assert "Given in the file (not shown)" in people
        assert "TT-SECRET" not in await page.content()
        assert await page.locator("#results details.audit[open]").count() == 0
        assert await page.locator("#results .c-rem:visible").count() == 0
        assert await page.locator("#results td.c-shot img:visible").count() == 1

        # Filters: only the tests left to do, started or not.
        await page.check("#filter-person")
        assert await page.locator("#results tbody tr:visible").count() == 2

        # Compare with the SCRT sample: results side by side, differences marked.
        await page.set_input_files("#compare-file", str(SAMPLE))
        await page.wait_for_selector("#results th.cmp")
        assert await page.locator("#results tr.differs").count() >= 1
        # The compare view fits the window; unticking it shows every column.
        await page.uncheck("#filter-person")
        wrap = page.locator(".tablewrap")
        assert await wrap.evaluate("e => e.scrollWidth <= e.clientWidth")
        assert await page.locator("#results th.c-cond:visible").count() == 0
        await page.uncheck("#view-compact")
        assert await page.locator("#results th.c-cond:visible").count() == 1

        # Not a report: an error, and nothing rendered.
        await page.set_input_files("#primary-file", str(bad))
        await page.wait_for_selector("#error:not(:empty)")
        assert "not a pre-SCRT file" in await page.inner_text("#error")
        assert await page.locator("#report").is_hidden()
        assert await page.locator("#results").count() == 0

        assert errors == []
        assert requests == [VIEWER.as_uri()]
        await browser.close()


def test_server_serves_the_built_viewer_under_its_own_policy():
    """GET /viewer: the built file as it is, its own policy as a header too
    (plus frame-ancestors), GET only."""
    import re

    from starlette.testclient import TestClient

    from tobi508.app import mcp
    from tobi508.routes import VIEWER_CSP

    http = TestClient(mcp.http_app(transport="streamable-http"))
    r = http.get("/viewer")
    assert r.status_code == 200 and r.text == VIEWER.read_text(encoding="utf-8")
    assert r.headers["content-type"].startswith("text/html")
    assert r.headers["x-content-type-options"] == "nosniff"
    header = {d.strip() for d in r.headers["content-security-policy"].split(";")}
    meta = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', r.text)
    assert {d.strip() for d in meta.group(1).split(";")} <= header  # no drift
    assert "frame-ancestors 'none'" in header and "default-src 'none'" in header
    assert VIEWER_CSP.count("connect-src") == 0  # default-src 'none': no requests
    assert http.post("/viewer", content=b"x").status_code == 405


async def test_served_viewer_opens_a_local_file_and_requests_nothing(tmp_path):
    """Served over HTTP, the viewer reads a file the person picks, shows it,
    and asks the server (or anyone) for nothing after the page itself."""
    import socket
    import threading
    import time

    import uvicorn

    from tobi508.app import mcp

    pre = tmp_path / "page.pre-scrt.json"
    pre.write_text(_pre_scrt())
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(
        uvicorn.Config(
            mcp.http_app(transport="streamable-http"),
            host="127.0.0.1",
            port=port,
            log_level="error",
        )
    )
    threading.Thread(target=srv.run, daemon=True).start()
    deadline = time.monotonic() + 10
    while not srv.started and time.monotonic() < deadline:
        time.sleep(0.05)
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            page = await browser.new_page()
            requests: list[str] = []
            page.on("request", lambda req: requests.append(req.url))
            await page.goto(f"http://127.0.0.1:{port}/viewer")
            await page.set_input_files("#primary-file", str(pre))
            await page.wait_for_selector("#results tbody tr >> nth=4")
            assert "pre-SCRT file" in await page.inner_text("#status")
            hostile = page.locator("#results tbody tr").nth(1)
            assert HOSTILE in await hostile.inner_text()
            assert await page.evaluate("window.__pwned") is None
            assert requests == [f"http://127.0.0.1:{port}/viewer"]
            await browser.close()
    finally:
        srv.should_exit = True


async def test_viewer_converts_a_file_tagged_before_0_2():
    # A saved round 2 record, tagged "pre-scrt/1" (0.1): shown as TOBI reads it.
    old = (
        ROOT
        / "evals/judging/round2/results/arm-a-g1-1/runs"
        / "20261108T013747Z-67aa10/pre-scrt.json"
    )
    doc = scrt.parse(old.read_text())
    tests = {r.TestID: r for r in doc.Criteria if r.parent is None}
    blank = [r for r in tests.values() if r.TestResult is None]
    not_done = sum(not r.started for r in blank)
    unfinished = len(blank) - not_done
    assert not_done and unfinished
    async with async_playwright() as pw:
        browser, page, errors, _ = await _open(pw)
        await page.set_input_files("#primary-file", str(old))
        await page.wait_for_selector("#results")
        counts = await page.inner_text("ul.summary")
        counts = counts.replace("\n", "")
        assert (
            f"{unfinished}Not finished" in counts and f"{not_done}Not started" in counts
        )
        [tobi] = doc.Contributors
        shown = await page.locator("#contributors").text_content()
        assert shown == f"TOBI {tobi.C_Version} (tool). {tobi.C_Desc}."
        details = await page.locator("dt", has_text="Format").first.evaluate(
            "e => e.nextElementSibling.textContent"
        )
        assert details == "pre-scrt/1, shown converted to pre-scrt/0.2"
        await browser.close()
    assert errors == []


async def test_viewer_tells_a_scrt_files_two_blanks_apart(tmp_path):
    file = tmp_path / "blank.json"
    rows = [
        {"TestID": "4.A", "TestResult": "", "TesterComment": "Could not reach it"},
        {"TestID": "4.C", "TestResult": ""},
    ]
    file.write_text(json.dumps([{"Criteria": rows}]))
    async with async_playwright() as pw:
        browser, page, _, _ = await _open(pw)
        await page.set_input_files("#primary-file", str(file))
        shown = await page.locator("#results td.c-result").all_text_contents()
        assert shown == ["Not finished: a person needs to complete it", "Not started"]
        await browser.close()


async def test_viewer_refuses_what_tobi_refuses(tmp_path):
    sam = {"C_Key": "sam", "C_Type": "Person"}
    row = {"TestID": "4.C", "TestResult": "Pass"}
    cases = [
        ([sam], row, "has a result but no TestedBy"),
        ([sam], {**row, "TestedBy": "lee"}, "not in Contributors"),
        ([sam], {**row, "TestedBy": "sam", "AssistedBy": "lee"}, "not in Contributors"),
        ([sam, sam], {"TestID": "4.C"}, "C_Key of its own"),
        ([{**sam, "C_Type": "AI"}], {"TestID": "4.C"}, "Person or Tool"),
    ]
    async with async_playwright() as pw:
        browser, page, _, _ = await _open(pw)
        for n, (people, r, message) in enumerate(cases):
            text = json.dumps(
                {"format": scrt.FORMAT, "Contributors": people, "Criteria": [r]}
            )
            with pytest.raises(scrt.NotAReport):
                scrt.parse(text)
            bad = tmp_path / f"bad{n}.json"
            bad.write_text(text)
            await page.set_input_files("#primary-file", str(bad))
            await page.locator("#error", has_text=message).wait_for()
            assert await page.locator("#results").count() == 0
        await browser.close()


async def test_viewer_shows_the_example_files_as_tobi_reads_them():
    async with async_playwright() as pw:
        browser, page, errors, _ = await _open(pw)
        for file in sorted((FIXTURES / "scrt").glob("*.pre-scrt.json")):
            doc = scrt.parse(file.read_text())
            await page.set_input_files("#primary-file", str(file))
            await page.locator("#status", has_text=file.name).wait_for()
            for n, r in enumerate(doc.Criteria):
                shown = await page.locator("#results tbody tr").nth(n).text_content()
                want = (
                    r.TestResult.value
                    if r.TestResult
                    else "Not finished"
                    if r.started
                    else "Not started"
                )
                assert want in shown
                for key in filter(None, [r.TestedBy, *r.AssistedBy]):
                    assert doc.contributor(key).C_Name in shown
        await browser.close()
    assert errors == []
