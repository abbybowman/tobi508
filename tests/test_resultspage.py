"""The local results page (resultspage.py, #184): it shows what a run's report
says to a person with no agent, and a hostile page's text stays text."""

from __future__ import annotations

import io
import os
import re
import socket
import threading
import time
from html import escape
from pathlib import Path

import pytest
import uvicorn
from markdown_it import MarkdownIt
from PIL import Image
from playwright.async_api import async_playwright
from starlette.testclient import TestClient

from tobi508 import cli, config, resultspage, runmarkdown, runview
from tobi508.models import (
    NOT_CERTIFIED_DISCLAIMER,
    Answer,
    ChoiceAnswer,
    Finding,
    Instance,
    OpenQuestion,
    OtherPage,
    Outcome,
    RecordedAnswer,
    Report,
    TestId,
    utcnow,
)
from tobi508.versions import collect_versions

RUN = "20261231T120000Z-abc123"
KEY = "the-key"
EVIL = (
    '"\'><img src=x onerror="window.pwned=1"><script>window.pwned=2</script>'
    '<a href="javascript:window.pwned=3">x</a><style>*{display:none}</style>\u202e'
)
PIXEL = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d49444154789c6360606060f80f0001040100b1d8e5140000000049454e44ae426082"
)


def _finding(test: str, outcome: Outcome, **kw) -> Finding:
    tid = TestId(test)
    return Finding(test_id=tid, test_name=tid.tt_name, outcome=outcome, **kw)


def _question(qid: str, text: str) -> OpenQuestion:
    """As 4.D asks it, or one with no words for a person (J9)."""
    return OpenQuestion(
        question_id=qid,
        test_id=TestId("4.D"),
        kind="choice",
        choices=["yes", "no", "unsure"],
        instance=qid.split("-")[1],
        question=text,
        rubric="Rubric " + text,
        input={},
        evidence_paths=[f"run://{RUN}/evidence/shots/q.png", f"run://{RUN}/x.json"],
    )


def make_run(settings, run_id: str = RUN, text: str = "", **kw) -> Path:
    """A finished run whose page-derived text all carries `text`."""
    d = settings.runs_dir / run_id
    shots = d / "evidence" / "shots"
    shots.mkdir(parents=True)
    for name in ("a-on.png", "a-off.png", "q.png"):
        (shots / name).write_bytes(PIXEL)
    (shots / "bad.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    (d / "evidence" / "4d.json").write_text("{}")
    unsure = _question("4.D-page-J9", "Second question " + text)
    report = Report(
        run_id=run_id,
        target="https://www.example.gov/a?b=1",
        final_url="https://www.example.gov/missions/" + text,
        other_pages=[
            OtherPage(n=1, url="https://www.example.gov/" + text, har="p1.zip")
        ],
        started_at=utcnow(),
        finished_at=utcnow(),
        versions=collect_versions(settings, None),
        findings=[
            _finding("2.A", Outcome.DNA, summary="No sound."),
            _finding("4.C", Outcome.PASS, summary="Focus moves on. " + text),
            _finding(
                "4.D",
                Outcome.NEEDS_REVIEW,
                summary="This test is not finished yet: 2 questions about it are "
                "still open. Two buttons need a look. " + text,
                partly_checked="Partly checked: 1 place(s) still need a person",
                instances=[
                    Instance(
                        outcome=Outcome.NEEDS_REVIEW,
                        description="i1 [M11 NEEDS_REVIEW] button",
                        plain="Button one shows a faint ring. " + text,
                        evidence_refs=[
                            "evidence/4d.json",
                            "evidence/shots/a-on.png",
                            "evidence/shots/a-off.png",
                            "evidence/shots/bad.svg",
                            "https://evil.example/" + text + ".png",
                        ],
                    ),
                    Instance(outcome=Outcome.PASS, plain="Button two is clear."),
                ],
            ),
            _finding(
                "5.A",
                Outcome.FAIL,
                summary="The search field has no label. " + text,
                instances=[Instance(plain=f"Field {n}. {text}") for n in range(10)]
                + [Instance(outcome=Outcome.NEEDS_REVIEW, plain="a field to check")],
            ),
            _finding("9.A", Outcome.NEEDS_REVIEW, summary="Run with other_pages."),
        ],
        open_questions=[_question("4.D-i1-J1", "First question " + text)],
        answers=[
            RecordedAnswer(
                question=unsure,
                answer=Answer(
                    question_id=unsure.question_id,
                    answered_by="server:model",
                    rationale="See reasons.",
                    choice=ChoiceAnswer(choice="unsure", reasons="Too dark. " + text),
                ),
                recorded_at=utcnow(),
            )
        ],
        follow_up_calls=[{"tests": ["5.D"], "no_time_limit": True, "url": text}],
        errors=["2.B: ran out of its time " + text],
        evidence_dir="evidence",
        **kw,
    )
    (d / "report.json").write_text(report.model_dump_json(), encoding="utf-8")
    (d / "pre-scrt.json").write_text("{}")
    return d


@pytest.fixture
def web(settings):
    client = TestClient(resultspage.build(settings, KEY), base_url="http://127.0.0.1")
    assert client.get(f"/?key={KEY}").status_code == 200  # now it has the cookie
    return client


def test_no_runs_says_how_to_make_one(web):
    r = web.get("/")
    assert r.status_code == 200 and "tobi508 test https://" in r.text


def test_lists_every_run_newest_first(settings, web):
    make_run(settings)
    make_run(settings, "20261231T130000Z-abc124")
    (settings.runs_dir / "20261231T140000Z-abc125").mkdir()
    old = settings.runs_dir / "20261231T110000Z-abc126"
    old.mkdir()
    (old / "report.json").write_text('{"not": "a report"}')
    text = web.get("/").text
    order = [text.index(x) for x in ("T140000Z", "T130000Z", "T120000Z", "T110000Z")]
    assert order == sorted(order)
    assert "Still running, or stopped before it finished" in text
    assert "cannot be read by this version" in text
    assert web.get("/runs/" + old.name).status_code == 200


def test_a_run_shows_results_explanations_pictures_and_what_to_check(settings, web):
    make_run(settings)
    text = web.get(f"/runs/{RUN}").text
    assert text.count(NOT_CERTIFIED_DISCLAIMER) == 1
    # What failed comes first, then what needs a person.
    heads = ["Failed (1)", "Needs a person (2)", "Passed (1)", "Does not apply (1)"]
    order = [text.index(x) for x in heads]
    assert order == sorted(order)
    assert "Focus visible (WCAG 2.4.7 Focus Visible; TT 4.D)" in text
    assert "The search field has no label." in text
    assert "Button one shows a faint ring." in text
    assert f'src="/runs/{RUN}/evidence/shots/a-on.png"' in text
    assert "<figcaption>Screenshot:</figcaption><a " in text  # above its picture
    assert "2 more like these" in text  # 8 shown, all 10 there
    assert "Field 9." in text
    assert "1 other place passed or did not apply" in text
    # Both kinds of question a person settles, and their own picture.
    assert "<h4>When keyboard focus is on this element, can you see that it is?" in text
    assert "<h4>Second question" in text
    assert "Why the LLM was unsure: </strong>Too dark" in text
    assert "/evidence/shots/q.png" in text
    # The command's words, not the agent's.
    assert "--tests 5.D --no-time-limit" in text and "--other-pages" in text
    assert "other_pages" not in text and "tobi_" not in text
    # Only this run's pictures, never an address from the report.
    assert "bad.svg" not in text and "evil.example" not in text


def test_results_are_words_not_only_color(settings, web):
    make_run(settings)
    text = web.get(f"/runs/{RUN}").text
    for tag in ("fail", "needs", "pass", "dna"):
        assert re.search(rf'<span class="res res-{tag}">[A-Z][a-z ]+</span>', text)
    # SCRT's order in the table, whatever the result.
    ids = re.findall(r'<th scope="row" class="c-id">([^<]+)</th>', text)
    assert ids == ["2.A", "4.C", "4.D", "5.A", "9.A"]


def test_focus_visible_names_the_element_and_compares_two_pictures(settings):
    d = make_run(settings)
    shots = d / "evidence" / "shots" / "4d"
    shots.mkdir()
    ends = ("on", "off", "diff", "on-marked", "before")
    for end in ends:
        (shots / f"P1-0002-{end}.png").write_bytes(PIXEL)
    r = runview.load(d)
    q = r.open_questions[0]
    q.input = {"element": {"role": "link", "name": "<b>Programs"}}
    q.evidence_paths = [f"evidence/shots/4d/P1-0002-{end}.png" for end in ends]
    f = next(f for f in r.findings if f.test_id is TestId("4.D"))
    f.instances[0].evidence_refs = []
    v = runview.view(r, d, settings.run_ttl_hours)
    lists = next(t for g in v.groups for t in g.tests if t.id == "4.D").places
    [asked] = [x for x in lists if x.first[0].text]
    want = 'When keyboard focus is on "<b>Programs", can you see that it is?'
    assert asked.asks[0].question == want
    assert [p.caption for p in asked.first[0].pictures] == [
        '1 of 2. Focus is on "<b>Programs"',
        "2 of 2. For comparison, focus is on the next element",
    ]
    # Its name is page text, now in a heading too.
    assert r"\<b\>Programs" in runmarkdown.markdown(v)


def test_a_place_still_to_check_is_not_listed_as_failed(settings, web):
    d = make_run(settings)
    r = runview.load(d)
    v = runview.view(r, d, settings.run_ttl_hours)
    [failed] = v.groups[0].tests
    where, check = failed.places
    assert (where.title, len(where.first), len(where.more)) == ("Where it failed", 8, 2)
    assert check.title == "What to check"
    assert [p.text for p in check.first] == ["A field to check"]


def _markdown(settings, capsys, monkeypatch, *argv) -> str:
    monkeypatch.setattr(config, "settings", settings)
    with pytest.raises(SystemExit) as e:
        cli.main(["results", "--format", "markdown", *argv])
    assert e.value.code == 0
    path = settings.runs_dir / RUN / "results.md"
    assert str(path) in capsys.readouterr().out
    return path.read_text("utf-8")


def test_markdown_says_what_the_page_says(settings, capsys, monkeypatch):
    make_run(settings)
    (settings.runs_dir / "20261231T140000Z-abc125").mkdir()  # not finished
    text = _markdown(settings, capsys, monkeypatch)
    assert text.count(NOT_CERTIFIED_DISCLAIMER) == 1
    assert text.index("## Failed (1)") < text.index("## Needs a person (2)")
    assert "| 4.D | Focus visible | Needs a person |" in text
    assert (
        "1 of 3. Screenshot:\n\n  ![1 of 3. Screenshot](results-pictures/a-on.png)"
        in text
    )
    assert "Button one shows a faint ring." in text and "Field 9." in text
    # The question comes with the place it is about, in a person's words.
    asked = text.index("#### When keyboard focus is on this element")
    assert asked < text.index("- **Passes if** something") < text.index("Button one")
    assert "First question" not in text and "#### Second" in text
    assert "Why the LLM was unsure: Too dark." in text
    # The result says once that the test is not finished.
    assert "not finished" not in text and "Partly checked" not in text
    assert "`--tests 5.D --no-time-limit`" in text and "other_pages" not in text


def test_markdown_pictures_are_copies_with_a_gray_border(settings, capsys, monkeypatch):
    shot = make_run(settings) / "evidence" / "shots" / "a-on.png"
    Image.new("RGB", (20, 10), "white").save(shot)
    before = shot.read_bytes()
    _markdown(settings, capsys, monkeypatch)
    with Image.open(shot.parents[2] / "results-pictures" / "a-on.png") as copy:
        assert copy.size == (24, 14)
        assert copy.getpixel((0, 0)) == runmarkdown.GRAY
        assert copy.getpixel((2, 2)) == (255, 255, 255)
    assert shot.read_bytes() == before  # the evidence itself is not changed


def test_markdown_shows_a_hostile_pages_text_as_text(settings, capsys, monkeypatch):
    evil = EVIL + (
        " ![p](https://evil.example/p.png) [link](javascript:alert(1)) `code` "
        "https://evil.example/ www.evil.example <https://evil.example/> @octocat "
        r"&lt;b&gt; | cell \[x](https://evil.example)"
    )
    make_run(settings, text=evil)
    text = _markdown(settings, capsys, monkeypatch, "--run", RUN)
    tokens = MarkdownIt("commonmark", {"html": True}).enable("table").parse(text)
    inline = [c for t in tokens for c in (t.children or [])]
    links = {c.attrs["href"] for c in inline if c.type == "link_open"}
    assert links and all(u.startswith("https://www.w3.org/WAI/") for u in links)
    pictures = {c.attrs["src"] for c in inline if c.type == "image"}
    assert pictures == {f"results-pictures/{n}.png" for n in ("a-on", "a-off", "q")}
    raw = {c.content for c in inline + tokens if "html" in c.type}
    assert raw == {"<!-- -->"}  # after each @, so that GitHub notifies no one
    assert "@octocat" not in text and "https://evil" not in text
    assert "www.evil" not in text
    shown = "".join(c.content for c in inline if c.type.startswith("text"))
    assert "<script>window.pwned=2</script>" in shown


@pytest.mark.parametrize("start", ["# h", "- x", "+ x", "1. x", "2) x", "> q", "==="])
def test_markdown_text_cannot_start_a_block(start):
    html = MarkdownIt("commonmark").render("- " + runmarkdown.esc(start))
    assert html == f"<ul>\n<li>{escape(start)}</li>\n</ul>\n"


def test_markdown_for_a_run_that_is_not_there(settings, monkeypatch, capsys):
    monkeypatch.setattr(config, "settings", settings)
    for argv in ([], ["--run", "nope"], ["--run", ".."]):
        with pytest.raises(SystemExit) as e:
            cli.main(["results", "--format", "markdown", *argv])
        assert e.value.code == 1
        assert "No finished run" in capsys.readouterr().err


def test_serves_only_pictures_and_the_two_files(settings, web):
    d = make_run(settings)
    pic = web.get(f"/runs/{RUN}/evidence/shots/a-on.png")
    assert pic.status_code == 200 and pic.headers["content-type"] == "image/png"
    for name in ("report.json", "pre-scrt.json"):
        r = web.get(f"/runs/{RUN}/{name}")
        assert r.content == (d / name).read_bytes()
        assert r.headers["content-disposition"] == (
            f'attachment; filename="www.example.gov-missions.{name}"'
        )
    (settings.runs_dir.parent / "outside.png").write_bytes(PIXEL)
    for path in (
        "evidence/4d.json",
        "evidence/shots/bad.svg",
        "steps.jsonl",
        "evidence/report.json",
        "..%2f..%2foutside.png",
        "%2fetc%2fpasswd",
        "evidence/shots/none.png",
    ):
        assert web.get(f"/runs/{RUN}/{path}").status_code == 404, path
    for run in ("nope", "a%2fb", "x" * 65, ".hidden"):
        assert web.get(f"/runs/{run}").status_code == 404, run
        assert web.get(f"/runs/{run}/report.json").status_code == 404, run


def test_every_answer_has_the_policy_and_only_get_is_answered(settings, web):
    make_run(settings)
    paths = ["/", f"/runs/{RUN}", "/style.css", "/runs/none"]
    paths += [f"/runs/{RUN}/{p}" for p in ("report.json", "evidence/shots/q.png")]
    for path in paths:
        r = web.get(path)
        csp = r.headers["content-security-policy"]
        assert "default-src 'none'" in csp and "script-src" not in csp, path
        assert "unsafe" not in csp and "frame-ancestors 'none'" in csp
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["cross-origin-resource-policy"] == "same-origin"
        assert web.post(path).status_code == 405, path


def test_a_foreign_host_name_is_refused(settings, web):
    make_run(settings)
    for path in ("/", f"/runs/{RUN}/report.json"):
        r = web.get(path, headers={"host": "evil.example"})
        assert r.status_code == 400 and RUN not in r.text
    assert web.get("/", headers={"host": "localhost:8508"}).status_code == 200


@pytest.fixture
def served(settings):
    """The page as `tobi508 results` serves it, under uvicorn."""
    sock = socket.create_server((resultspage.HOST, 0))
    server = uvicorn.Server(
        uvicorn.Config(resultspage.build(settings, KEY), log_level="error")
    )
    thread = threading.Thread(target=server.run, args=([sock],), daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{sock.getsockname()[1]}"
    server.should_exit = True
    thread.join(5)


@pytest.mark.parametrize("policy", ["with the policy", "escaping alone"])
async def test_a_hostile_pages_text_cannot_run_script(settings, served, policy):
    """Page text with markup and script stays text (CONTRIBUTING.md principle
    5), and would even without the Content-Security-Policy."""
    make_run(settings, text=EVIL)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        context = await browser.new_context(bypass_csp=policy == "escaping alone")
        page = await context.new_page()
        asked: list[str] = []
        page.on("request", lambda r: asked.append(r.url))
        await page.goto(f"{served}/?key={KEY}")
        assert page.url == served + "/"  # the key is off the address
        for path in ("/", f"/runs/{RUN}"):
            await page.goto(served + path)
            for d in await page.query_selector_all("details"):
                await d.evaluate("d => d.open = true")
            await page.wait_for_load_state("networkidle")
            assert await page.evaluate("window.pwned") is None
            assert await page.locator("script, style, [onerror]").count() == 0
            assert await page.locator("a[href^=javascript]").count() == 0
            body = await page.locator("main").inner_text()
            assert "<script>window.pwned=2</script>" in body
            assert "\u202e" not in body
        assert await page.locator("img").count() == 4  # a-on, a-off, q twice
        loaded = "[...document.images].every(i => i.naturalWidth === 1)"
        assert await page.evaluate(loaded)
        assert all(u.startswith(served + "/") for u in asked), asked
        await browser.close()


def test_the_command_serves_loopback_only(settings, monkeypatch, capsys):
    seen = {}

    def run(self, sockets):
        seen["at"] = sockets[0].getsockname()
        sockets[0].close()
        raise KeyboardInterrupt

    monkeypatch.setattr(uvicorn.Server, "run", run)
    monkeypatch.setattr(config, "settings", settings)
    with pytest.raises(SystemExit) as e:
        cli.main(["results", "--port", "0"])
    assert e.value.code == 0 and seen["at"][0] == "127.0.0.1"
    assert f"http://127.0.0.1:{seen['at'][1]}/?key=" in capsys.readouterr().out


def test_a_busy_port_or_a_signed_in_server_is_refused(settings, capsys):
    with socket.create_server((resultspage.HOST, 0)) as busy:
        assert resultspage.serve(settings, busy.getsockname()[1]) == 1
    assert "--port" in capsys.readouterr().out
    settings.auth = "oidc"
    assert resultspage.serve(settings, 0) == 1
    assert "AUTH" in capsys.readouterr().out


def test_only_a_browser_with_the_key_is_answered(settings):
    """Another user signed in to this computer can reach the port (#210)."""
    make_run(settings)
    web = TestClient(resultspage.build(settings, KEY), base_url="http://127.0.0.1")
    for path in ("/", f"/runs/{RUN}", f"/runs/{RUN}/report.json", "/?key=wrong"):
        r = web.get(path)
        assert r.status_code == 403 and RUN not in r.text, path
    r = web.get(f"http://127.0.0.1//evil.example/?key={KEY}", follow_redirects=False)
    assert r.headers["location"] == "/evil.example/"
    r = web.get(f"/runs/{RUN}?key={KEY}", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (303, f"/runs/{RUN}")
    assert "HttpOnly" in r.headers["set-cookie"]
    assert web.get(f"/runs/{RUN}").status_code == 200


def test_the_list_shows_a_page_that_flashes(settings, web):
    """3.A is NOT TESTED exactly when it finds flashing."""
    d = make_run(settings)
    r = runview.load(d)
    r.findings.append(_finding("3.A", Outcome.NOT_TESTED, summary="It flashes."))
    (d / "report.json").write_text(r.model_dump_json(), encoding="utf-8")
    text = web.get("/").text
    assert "Not tested</th>" in text
    counts = [int(n) for n in re.findall(r"<td>(\d+)</td>", text)]
    assert sum(counts) == len(r.findings) and counts[-1] == 1


def test_a_run_its_judge_still_answers_says_so(settings, web, monkeypatch, capsys):
    steps = make_run(settings) / "steps.jsonl"
    steps.write_text('{"step":"collected"}\n')
    assert "This run is not finished" in web.get(f"/runs/{RUN}").text
    monkeypatch.setattr(config, "settings", settings)
    assert cli.write_markdown(settings, None) == 1  # not taken as the newest
    assert cli.write_markdown(settings, RUN) == 0
    md = settings.runs_dir / RUN / "results.md"
    assert "This run is not finished" in md.read_text("utf-8")
    steps.write_text('{"step":"run_end"}\n')
    assert "This run is not finished" not in web.get(f"/runs/{RUN}").text


def test_an_agents_unsure_answer_still_leaves_its_question(settings):
    d = make_run(settings)
    r = runview.load(d)
    r.answers[0].answer.answered_by = "client:agent"
    lists = [
        p for g in runview.view(r, d, 24).groups for t in g.tests for p in t.places
    ]
    [asked] = [p for p in lists if p.asks and "Second" in p.asks[0].question]
    assert asked.first[0].unsure == ["Too dark."]


def test_markdown_says_everything_about_a_place_but_its_pictures():
    pic = runview.Picture("evidence/shots/a.png", "Screenshot")
    place = runview.Place('"X" (button)', [pic], [("Text near it", "row 9")], ["Dim."])
    text = "\n".join(runmarkdown._list(runview.PlaceList("Check", (), [], [place])))
    assert "Text near it: row 9" in text and "Why the LLM was unsure: Dim." in text
    assert "Their pictures are on the results page." in text and "![" not in text


def test_run_opens_that_runs_page_and_options_that_do_nothing_are_refused(
    settings, monkeypatch, capsys
):
    make_run(settings)
    monkeypatch.setattr(config, "settings", settings)
    monkeypatch.setattr(uvicorn.Server, "run", lambda self, sockets: sockets[0].close())
    for argv, code in (
        (["--port", "0", "--run", RUN], 0),
        (["--port", "0", "--run", "nope"], 1),
        (["--format", "markdown", "--port", "1"], 2),
    ):
        with pytest.raises(SystemExit) as e:
            cli.main(["results", *argv])
        assert e.value.code == code
    assert f"/runs/{RUN}?key=" in capsys.readouterr().out


async def test_a_visited_skip_link_can_still_be_read(settings, served, tmp_path):
    make_run(settings)
    viewer = resultspage.REPO_ROOT / "demo" / "prescrt-viewer" / "viewer.html"
    async with async_playwright() as pw:
        for url in (f"{served}/?key={KEY}", viewer.as_uri()):
            context = await pw.chromium.launch_persistent_context(
                str(tmp_path / url.split(":")[0]),
                channel=os.getenv("TEST_BROWSER_CHANNEL", "chromium"),
            )
            page = await context.new_page()
            await page.goto(url)
            link = page.locator(".skiplink")
            await link.focus()
            await page.keyboard.press("Enter")
            await page.goto("about:blank")
            await page.goto(url)
            await link.focus()
            # getComputedStyle hides a visited link's color: look at the pixels.
            await page.wait_for_timeout(300)
            shot = Image.open(io.BytesIO(await link.screenshot())).convert("L")
            inner = shot.crop((6, 6, shot.width - 6, shot.height - 6))
            assert inner.getextrema()[0] < 120, url
            await context.close()
