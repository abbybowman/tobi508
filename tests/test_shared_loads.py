"""Reads that only look at a page share one load of it, and the shared load
reads what a load of its own reads (docs/ARCHITECTURE.md, "One load for what
only reads")."""

import json

import pytest

from tobi508 import pagecache, pipeline, site
from tobi508.checks import t9c
from tobi508.models import TestId
from tobi508.pipeline import evidence_name, run_tt_tests


@pytest.fixture
def opened(monkeypatch):
    """The address of every page load of a recording, in order."""
    got: list[str] = []
    real = pipeline._opener

    def counting(get_browser, settings, har, final_url, *a, **k):
        new_page = real(get_browser, settings, har, final_url, *a, **k)

        async def one():
            got.append(final_url.rpartition("/")[2])
            return await new_page()

        return one

    monkeypatch.setattr(pipeline, "_opener", counting)
    return got


async def read(settings, server):
    """9.C's state, from a run of its own (harness.run_shared keeps runs)."""
    pagecache.clear()
    here, there = (
        f"{server.base}/9x/{p}.html" for p in ("u25-menu-words-on-page", "u26-menu")
    )
    res = await run_tt_tests(settings, here, [TestId.T9C], other_pages=[there])
    assert res.errors == [], res.errors
    ev = settings.runs_dir / res.run_id / "evidence" / evidence_name(TestId.T9C)
    return t9c.State9C.model_validate_json(ev.read_text())


async def test_9c_reads_each_page_on_the_site_reads_load(opened, settings, server):
    """9.C alone: one load of each page, one for each click, and the one a run
    without the Tab walk counts the page on (pipeline._own_count)."""
    st = await read(settings, server)
    assert all(p.ran for p in st.pages) and st.clicks
    assert len(opened) == len(st.pages) + st.clicks + 1, opened


async def test_the_shared_load_reads_what_its_own_load_reads(
    settings, server, monkeypatch
):
    def facts(st):
        return [
            [(c.css, c.role, c.href, c.andi_name, c.andi_desc, c.read) for c in p.comps]
            for p in st.pages
        ]

    shared = await read(settings, server)
    monkeypatch.setattr(site, "_after", lambda ctx, ref=None: None)
    own = await read(settings, server)
    assert facts(shared) == facts(own) and facts(own)[0]


@pytest.mark.parametrize(
    "page",
    [
        "4a/f01-click-only-text",
        "4b/f02-hold-with-alternative",
        "9x/u25-menu-words-on-page",
    ],
)
async def test_the_walks_first_load_reads_what_a_load_of_its_own_reads(
    page, opened, settings, server, monkeypatch
):
    """4.A, 4.B and 4.C: the page's text, and what the keyboard cannot reach."""
    from tobi508 import count

    async def states():
        res = await run_tt_tests(
            settings,
            f"{server.base}/{page}.html",
            [TestId.T4A, TestId.T4B, TestId.T4C],
        )
        assert res.errors == [], res.errors
        ev = settings.runs_dir / res.run_id / "evidence"
        b, c = (
            json.loads((ev / evidence_name(t)).read_text())
            for t in (TestId.T4B, TestId.T4C)
        )
        n = len(opened)
        opened.clear()
        return (
            b["texts"],
            b["matches"],
            c["texts"],
            c["keyboard_unreachable"],
            [f.outcome for f in res.report.findings],
        ), n

    shared, fewer = await states()

    async def none(_page):
        return None

    monkeypatch.setattr(count, "read_as_loaded", none)
    own, more = await states()
    assert shared == own and shared[0]
    assert more == fewer + 1


async def test_9c_reads_a_page_that_draws_itself_after_load(settings, server):
    """On a load of its own the ANDI read did not wait, and found nothing on
    round 3's applications."""
    pagecache.clear()
    here, there = (f"{server.base}/9x/app/{p}.html" for p in ("late-home", "forum"))
    res = await run_tt_tests(settings, there, [TestId.T9C], other_pages=[here])
    ev = settings.runs_dir / res.run_id / "evidence" / evidence_name(TestId.T9C)
    st = t9c.State9C.model_validate_json(ev.read_text())
    assert [len(p.comps) > 5 for p in st.pages] == [True, True]
    assert st.matches
