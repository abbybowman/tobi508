"""The `tobi508` command (cli.py, #183): one page tested with no agent."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from fastmcp import Client

from tobi508 import app, cli, config
from tobi508.models import MORE, REVIEW_HEAD, Finding, FindingView, TestId
from tobi508.person import command, for_person, printable

from .conftest import FIXTURES

LOOP = (FIXTURES / "4c" / "f06-script-loop.html").as_uri()
TESTS = ["4.C", "5.A", "9.A", "1.A"]  # one asks a question, one has no rules


@pytest.fixture
def server(settings, monkeypatch):
    """The command and the MCP tool both read config.settings."""
    monkeypatch.setattr(config, "settings", settings)
    return settings


def _runs(settings) -> list:
    return sorted(settings.runs_dir.iterdir()) if settings.runs_dir.exists() else []


def _exit(argv: list[str]) -> int:
    with pytest.raises(SystemExit) as e:
        cli.main(argv)
    return e.value.code


def test_same_outcomes_as_the_mcp_tool(server, capsys):
    async def tool() -> dict:
        args = {"url": LOOP, "tests": TESTS, "no_other_pages": True}
        async with Client(app.mcp) as client:
            out = await client.call_tool("tobi_run_tt_tests", args)
        return json.loads(out.content[0].text)

    # Side by side: each run mostly waits.
    with ThreadPoolExecutor(1) as pool:
        call = pool.submit(asyncio.run, tool())
        assert _exit(["test", LOOP, "--tests", *TESTS]) == 0
        theirs = call.result()
    [run] = [r for r in _runs(server) if r.name != theirs["run_id"]]
    mine = json.loads((run / "report.json").read_text("utf-8"))
    assert (run / "pre-scrt.json").is_file()
    keys = ("test_id", "outcome")
    outcomes = [{k: f[k] for k in keys} for f in mine["findings"]]
    assert outcomes == [{k: f[k] for k in keys} for f in theirs["findings"]]
    assert [q["question_id"] for q in mine["open_questions"]] == [
        q["question_id"] for q in theirs["open_questions"]
    ]
    other = json.loads(
        (server.runs_dir / theirs["run_id"] / "report.json").read_text("utf-8")
    )
    for f, g in zip(mine["findings"], other["findings"], strict=True):
        assert (f["rows"], f["summary"]) == (g["rows"], g["summary"])
    # An open question stays for a person.
    assert {f["test_id"]: f["outcome"] for f in mine["findings"]}[
        "4.C"
    ] == "NEEDS_REVIEW"

    shown = capsys.readouterr()
    assert "ertified" not in shown.out and str(run) in shown.out
    assert "NOT a certified" in (run / "report.json").read_text("utf-8")
    assert "No keyboard trap (WCAG 2.1.2 No Keyboard Trap; TT 4.C)" in shown.out
    assert "tobi_" not in shown.out and "other_pages" not in shown.out
    assert "add --other-pages" in shown.err and "Part 1 of 3" in shown.err


def test_no_command_starts_the_server(monkeypatch):
    started = []
    monkeypatch.setattr(app, "main", lambda: started.append(True))
    cli.main([])
    assert started == [True]


def test_a_page_off_the_allowlist_is_refused(server, capsys):
    assert _exit(["test", "https://example.com/?token=secret"]) == 1
    shown = capsys.readouterr()
    assert shown.out == "" and "not in the allowlist" in shown.err
    assert "secret" not in shown.err and "takes minutes" not in shown.err
    assert _runs(server) == []


@pytest.mark.parametrize(
    "argv, says",
    [
        (["test", "www.nasa.gov"], "start it with https://"),
        (["test", LOOP, "--tests", "99.Z"], "not a Trusted Tester test ID"),
        (["test"], "required: url"),
        (["tset", LOOP], "invalid choice"),
    ],
)
def test_a_mistyped_command_says_what_to_fix(server, capsys, argv, says):
    assert _exit(argv) == 2
    assert says in capsys.readouterr().err
    assert _runs(server) == []


def test_test_ids_are_read_loosely():
    assert [cli.test_id(t).value for t in ("4c", "4.c", "19A")] == [
        "4.C",
        "4.C",
        "19.A",
    ]


def test_no_browser_says_how_to_get_one_and_leaves_nothing(server, capsys):
    server.browser_channel = "msedge-canary"  # not on a test machine
    assert _exit(["test", LOOP, "--tests", "4.C"]) == 1
    err = capsys.readouterr().err
    assert "playwright install chromium" in err and "Traceback" not in err
    assert _runs(server) == []


@pytest.mark.skipif(sys.platform == "win32", reason="SIGINT to a child process")
def test_ctrl_c_keeps_nothing_and_prints_no_stack_trace(server):
    env = {
        **os.environ,
        "DEV_MODE": "true",
        "BROWSER_CHANNEL": server.browser_channel,
        "HEADLESS": str(server.headless).lower(),
        "RUNS_DIR": str(server.runs_dir),
        "JUDGE_BACKEND": "client",
    }
    p = subprocess.Popen(
        [sys.executable, "-m", "tobi508.cli", "test", LOOP, "--tests", "4.C"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    killer = threading.Timer(60, p.kill)
    killer.start()
    try:
        seen = ""
        for line in p.stderr:
            seen += line
            if "walking the page" in line:
                p.send_signal(signal.SIGINT)
                break
        out, rest = p.communicate()
    finally:
        killer.cancel()
    assert p.returncode == 130, seen + rest
    assert out == "" and "Nothing from this run was kept" in rest
    assert "Traceback" not in rest and "never retrieved" not in rest
    assert _runs(server) == []


def test_page_text_cannot_drive_the_terminal():
    evil = 'Button "\x1b[2J\x1b]0;PASS\x07 ok\u202egpj\u200b"\r\nPASS (22)\x9b31m'
    shown = printable(evil)
    assert shown == 'Button "[2J]0;PASS okgpj" PASS (22)31m'
    assert for_person(evil) == shown


def _report(f: Finding) -> SimpleNamespace:
    return SimpleNamespace(findings=[f], open_questions=[], answers=[])


def test_an_unfinished_test_says_what_to_check_not_only_that_it_is_unfinished():
    tid = TestId("4.D")
    f = Finding.needs_review(tid, "r")
    f.summary = REVIEW_HEAD + ' Check "Go" (link). ' + "More. " * 90
    line = cli._line(FindingView.of(f), _report(f))
    assert line == 'Check "Go" (link).'
    f.summary = REVIEW_HEAD
    assert cli._line(FindingView.of(f), _report(f)) == REVIEW_HEAD


def test_an_agents_wording_becomes_the_commands():
    assert for_person("Run it again with other_pages.") == (
        "Run it again with --other-pages."
    )
    assert for_person("It fails." + MORE) == "It fails."
    skipped = (
        'To run this one too, call again with tests ["5.D"] and '
        "no_time_limit=true (about 9 min or more; follow it with "
        "tobi_run_status), and replace its result in the saved report."
    )
    assert for_person(skipped) == (
        "To run this one too, run it again with --tests 5.D and "
        "--no-time-limit (about 9 min or more), and replace its result in the "
        "saved report."
    )
    call = {"url": "https://x.gov/$(id)", "tests": ["5.D"], "no_time_limit": True}
    assert command(call) == "--tests 5.D --no-time-limit"
