"""Pages with cross-site iframes replay in full Chromium, never the headless
shell (docs/solutions/full-chromium-iframes.md): the shell runs those frames
in-process, unlike the Chrome people use."""

from __future__ import annotations

import json
from urllib.parse import urlsplit

import pytest
from playwright.async_api import async_playwright

from tobi508.browser import (
    FULL_CHROMIUM,
    launch_browser,
    new_context,
    replay_browser_name,
    replay_in_full_chromium,
)
from tobi508.capture import cross_site_frames, record, replay_context
from tobi508.egress import EgressProxy
from tobi508.models import TestId
from tobi508.pipeline import run_tt_tests
from tobi508.traverse import INIT_JS, Traversal

from .conftest import noop_log


def test_cross_site_frames_are_other_hosts_without_query():
    top = "https://www.example.gov/a?x=1"
    got = cross_site_frames(
        top,
        [
            "https://www.example.gov/same",
            "about:blank",
            "data:text/html,hi",
            "https://www.youtube.com/embed/abc?autoplay=1#t",
            "https://cdn.example.gov/x",  # same site to Chrome; counted anyway
        ],
    )
    assert got == ["https://cdn.example.gov/x", "https://www.youtube.com/embed/abc"]


def test_which_browser_replays(settings):
    frames = ["https://www.youtube.com/embed/abc"]
    assert settings.browser_channel == "chromium" and settings.headless
    assert replay_in_full_chromium(settings, frames)
    assert not replay_in_full_chromium(settings, [])
    assert replay_browser_name(settings, frames) == FULL_CHROMIUM
    assert replay_browser_name(settings, []) == "headless shell"
    chrome = settings.model_copy(update={"browser_channel": "chrome"})
    assert not replay_in_full_chromium(chrome, frames)  # already out-of-process
    assert replay_browser_name(chrome, frames) == "chrome"
    headed = settings.model_copy(update={"headless": False})
    assert not replay_in_full_chromium(headed, frames)
    assert replay_browser_name(headed, []) == FULL_CHROMIUM


async def _iframe_targets(browser) -> int:
    cdp = await browser.new_browser_cdp_session()
    targets = (await cdp.send("Target.getTargets"))["targetInfos"]
    return sum(t["type"] == "iframe" for t in targets)


async def test_full_chromium_puts_the_frame_out_of_process(settings, server, tmp_path):
    """Why the rule exists: the same recording, replayed in each browser."""
    url = f"{server.base}/framed"
    async with EgressProxy(settings) as proxy, async_playwright() as pw:
        shell = await launch_browser(pw, settings, proxy)
        cap = await record(shell, settings, url, tmp_path / "p.har.zip", noop_log)
        assert cap.cross_site_frames == [f"http://localhost:{server.port}/inner"]
        full = await launch_browser(pw, settings, proxy, full_chromium=True)
        counts = []
        for b in (shell, full):
            r = await replay_context(b, settings, cap.har_path, noop_log)
            page = await r.context.new_page()
            await r.guard.goto(page, cap.final_url)
            await page.frame_locator("iframe").locator("button").wait_for()
            counts.append(await _iframe_targets(b))
            await r.context.close()
        await shell.close()
        await full.close()
    assert counts == [0, 1]  # in-process in the shell, out-of-process in full


async def test_run_records_and_uses_full_chromium(settings, server):
    res = await run_tt_tests(settings, f"{server.base}/framed", [TestId.T4C])
    run_dir = settings.runs_dir / res.run_id
    report = (run_dir / "report.json").read_text()
    assert f'"replay_browser": "{FULL_CHROMIUM}"' in report
    assert "/inner" in report
    steps = (run_dir / "steps.jsonl").read_text()
    assert '"kind":"full Chromium"' in steps.replace(": ", ":")


async def test_page_without_frames_stays_in_the_shell(settings, server):
    res = await run_tt_tests(settings, f"{server.base}/dyn", [TestId.T4C])
    run_dir = settings.runs_dir / res.run_id
    assert '"replay_browser": "headless shell"' in (run_dir / "report.json").read_text()
    # Pass T's own browser is full Chromium (plan Q1); the replays are not.
    kinds = [
        e["detail"].get("kind")
        for e in map(json.loads, (run_dir / "steps.jsonl").read_text().splitlines())
        if e["step"] == "browser_launched"
    ]
    assert FULL_CHROMIUM not in kinds, kinds


NESTED = {
    # The top page, a frame from its own site, and in it one from another.
    "outer.html": "<h1>Outer</h1><iframe id=mid width=500 height=300 "
    "src='http://127.0.0.1:{port}/held/mid.html'></iframe>",
    "mid.html": "<h1>Middle</h1><iframe id=deep width=300 height=150 "
    "src='http://localhost:{port}/held/deep.html'></iframe>",
    "deep.html": "<p><a href='#d1' id=d1>One</a></p><p><a href='#d2' id=d2>Two</a>",
}


@pytest.mark.parametrize("path", ["grid/frame-other.html", "held/outer.html"])
async def test_focus_in_another_sites_frame_is_not_out(path, settings, server):
    """#151: once focus has left the page and come back into another site's
    frame, Chrome can say the top page has no focus while Tab moves through
    the frame. Each such press is read as the control it is on, the same as
    when the top page has focus, never as OUT."""
    port = urlsplit(server.base).port

    async def nested(route):
        name = route.request.url.rsplit("/", 1)[1]
        body = NESTED[name].replace("{port}", str(port))
        await route.fulfill(content_type="text/html", body=body)

    async with EgressProxy(settings) as proxy, async_playwright() as pw:
        browser = await launch_browser(pw, settings, proxy, full_chromium=True)
        ctx = await new_context(browser, settings)
        await ctx.add_init_script(INIT_JS)
        await ctx.route("**/held/*.html", nested)
        page = await ctx.new_page()
        await page.goto(f"{server.base}/{path}")
        await page.wait_for_timeout(300)
        t = Traversal(ctx, page, 50)
        await t.start()
        seen: dict[str, list] = {"top has focus": [], "it says it has none": []}
        for _ in range(24):
            step = await t.press("Tab")
            in_frame = [
                await f.evaluate("document.hasFocus()") for f in page.frames[1:]
            ]
            assert not (step.stop.kind == "OUT" and any(in_frame)), step.n
            if step.stop.kind == "element":
                where = "top has focus" if step.top_has_focus else "it says it has none"
                seen[where].append(step.stop.model_dump())
        await browser.close()
    held = seen["it says it has none"]
    assert held, "Chrome no longer does this: the test checks nothing"
    assert all(stop in seen["top has focus"] for stop in held)
