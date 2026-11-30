"""cause.py (5.D 1.16.0, #167): who moved focus, the page by itself or the
action, on a page with one field for each way a page can move focus. Expected
tags live here, never in the page."""

from __future__ import annotations

import pytest

from tobi508 import cause

# Field -> (keys pressed after the mark, who moved focus).
CASES = {
    "a1": (["T"], "action"),  # a key handler, at once
    "a2": (["T"], "action"),  # an input handler, then a timer
    "a3": (["T"], "action"),  # an input handler, then a promise
    "a4": (["T"], "unknown"),  # an input handler that waits with await
    "a5": (["T"], "action"),  # an inline oninput attribute
    "a6": (["T"], "unknown"),  # a setInterval poll set at load
    "a7": (["T", "Tab"], "action"),  # change on leaving, then a frame
    "a8": (["T"], "unknown"),  # a setTimeout poll that reads the field
    "a9": (["T"], "unknown"),  # a setTimeout poll of a flag the handler sets
}


@pytest.fixture
async def page(browser, server):
    ctx = await browser.new_context()
    await ctx.add_init_script(cause.CAUSE_JS)
    p = await ctx.new_page()
    await p.goto(f"{server.base}/cause/f01-who-moved-focus.html")
    # 5.D types seconds after load; a poll has ticked (and re-armed) by then.
    # One whose first tick falls in the action is not caught (KNOWN-LIMITS).
    await p.wait_for_timeout(300)
    yield p
    await ctx.close()


@pytest.mark.parametrize("field", sorted(CASES))
async def test_who_moved_focus(page, field):
    keys, expected = CASES[field]
    await page.focus(f"#{field}")
    start = await cause.mark(page)
    for k in keys:
        await page.keyboard.press(k)
    await page.wait_for_timeout(600)
    calls = await cause.calls(page, start)
    assert calls and {c["by"] for c in calls} == {expected}, calls


async def test_a_timer_set_before_the_action_is_the_pages(page):
    """The Artemis III pop-up's case: a timer set before the action opens a
    new layer and takes focus while the field is typed in."""
    await page.evaluate("() => setTimeout(window.openPop, 300)")
    await page.focus("#a6")
    start = await cause.mark(page)
    await page.wait_for_timeout(600)
    calls = await cause.calls(page, start)
    assert [c["by"] for c in calls] == ["page"], calls
    assert (await cause.layer(page)) == {"css": "#pop", "new": True}


async def test_without_the_hook_nothing_is_read(browser, server):
    ctx = await browser.new_context()
    p = await ctx.new_page()
    await p.goto(f"{server.base}/cause/f01-who-moved-focus.html")
    assert await cause.calls(p, await cause.mark(p)) is None
    await ctx.close()
