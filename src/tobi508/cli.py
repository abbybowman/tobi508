"""The `tobi508` command (#182, #183).

    tobi508              start the MCP server, as before (app.main)
    tobi508 test <url>   test one page here, with no agent and no MCP client
    tobi508 results      a local page that shows the results (resultspage.py)

`tobi508 test` calls the same pipeline as tobi_run_tt_tests, with the same
settings, allowlist, recording and rules, so a page gets the same outcomes
either way. It differs in one thing: with no other pages it runs, and says
that 9.A-9.C need them, where the tool refuses so that the agent asks the
user first. Here the user is the one typing.

Open questions go to the server's judge when one is configured (.env), as
they do for the tool. Otherwise they stay NEEDS REVIEW for a person.

Page text is printed only through person.printable. No outcome is decided
here.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
import textwrap
from pathlib import Path

from tobi508.config import Settings
from tobi508.models import (
    REVIEW_HEAD,
    FindingView,
    Outcome,
    Report,
    RunResult,
    TestId,
    first_sentence,
)
from tobi508.person import command, for_person, printable
from tobi508.resultspage import PORT
from tobi508.runview import to_settle

WIDTH = 78
# In the order a person reads them: what to fix, what to check, the rest.
HEADINGS = (
    (Outcome.FAIL, "FAIL"),
    (Outcome.NEEDS_REVIEW, "NEEDS REVIEW: a person needs to check these"),
    (Outcome.PASS, "PASS"),
    (Outcome.DNA, "DOES NOT APPLY"),
    (Outcome.NOT_TESTED, "NOT TESTED"),
)
# Named on one line each, without their summaries.
NAMES_ONLY = (Outcome.PASS, Outcome.DNA)
COMPARE = ("9.A", "9.B", "9.C")


def _built() -> list[TestId]:
    from tobi508.checks import REGISTRY

    return [t for t in TestId if t in REGISTRY]


def test_id(text: str) -> TestId:
    """'4.C' or '4c' as a test ID."""
    m = re.fullmatch(r"(\d{1,2})\.?([A-Za-z])", text.strip())
    try:
        return TestId(f"{m.group(1)}.{m.group(2).upper()}" if m else text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a Trusted Tester test ID; they look like 4.C"
        ) from None


def address(text: str) -> str:
    """An address with its scheme; the pipeline decides whether it is allowed."""
    if "://" not in text:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a full address; start it with https://"
        )
    return text


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tobi508",
        description="TOBI runs parts of the DHS Trusted Tester 5.1.3 web tests "
        "in a real browser. With no command it starts the MCP server.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser(
        "test",
        help="test one web page; no LLM needed",
        description="Test one web page. Prints a short summary and saves the full "
        "results.",
        epilog="Exit status: 0 when the page was tested, whatever the results; "
        "1 when it was not; 130 when stopped with Ctrl+C.",
    )
    t.add_argument(
        "url",
        type=address,
        help="the page's full address, such as https://www.section508.gov/",
    )
    t.add_argument(
        "--tests",
        nargs="+",
        type=test_id,
        metavar="ID",
        help="run only these Trusted Tester tests, such as 4.C 5.A (default: all "
        f"{len(_built())} that TOBI can perform)",
    )
    t.add_argument(
        "--other-pages",
        nargs="+",
        type=address,
        default=[],
        metavar="URL",
        help="2 to 4 other pages of the same site, such as its home page. Tests "
        "9.A, 9.B and 9.C compare the page with them",
    )
    t.add_argument(
        "--no-time-limit",
        action="store_true",
        help="test large pages and media files in full, however long it takes "
        "(up to the server's MAX_RUN_S)",
    )
    r = sub.add_parser(
        "results",
        help="show the results of runs in a browser",
        description="Show the runs kept on this computer. By default, serve a "
        "read-only page that only this computer can open. With --format markdown, "
        "write one run's results as a Markdown file instead.",
    )
    r.add_argument(
        "--format",
        choices=("html", "markdown"),
        default="html",
        help="html: the page in a browser (default). markdown: a results.md "
        "file in the run's folder, beside its screenshots",
    )
    r.add_argument(
        "--run",
        metavar="ID",
        help="which run: open its page, or write its Markdown (default: every run "
        "on the page; the newest finished one as Markdown)",
    )
    r.add_argument(
        "--port",
        type=int,
        help=f"the port the page listens on (default: {PORT})",
    )
    return parser


def _wrap(text: str, indent: str = "  ") -> str:
    return textwrap.fill(
        text,
        WIDTH,
        initial_indent=indent,
        subsequent_indent=indent,
        break_long_words=False,
        break_on_hyphens=False,
    )


def _line(view: FindingView, report: Report) -> str:
    """What a finding says, in short. For a test that needs a person, what to
    check: its first question, as the results page asks it, or what comes after
    the head every unfinished test starts with (its heading says that)."""
    if view.outcome is Outcome.NEEDS_REVIEW:
        found = next(f for f in report.findings if f.test_id == view.test_id)
        if questions := to_settle(report, found):
            n = len(questions) - 1
            more = f" And {n} more question{'s' if n > 1 else ''}." if n else ""
            return for_person(questions[0] + more)
        whole = found.summary
        rest = whole.removeprefix(REVIEW_HEAD).strip()
        if rest and rest != whole:
            return for_person(first_sentence(rest))
    return for_person(view.summary)


def summary(result: RunResult, run_dir: Path) -> str:
    """What the command prints when a run is done."""
    lines = [
        "",
        f"Results for {printable(result.final_url or result.target)}",
    ]
    for outcome, heading in HEADINGS:
        found = [f for f in result.findings if f.outcome is outcome]
        if not found:
            continue
        lines += ["", f"{heading} ({len(found)})"]
        for f in found:
            lines.append(_wrap(f.name))
            if outcome not in NAMES_ONLY:
                lines.append(_wrap(_line(f, result.report), "      "))
    if result.errors:
        lines += ["", "Problems during the run"]
        lines += [_wrap(for_person(e)) for e in result.errors]
    calls = [c for c in (command(c) for c in result.follow_up_calls) if c]
    if calls:
        lines += ["", "To finish more tests, run the command again with"]
        lines += [f"  {c}" for c in calls]
    until = result.expires_at.astimezone().strftime("%Y-%m-%d %H:%M")
    lines += [
        "",
        "To read them in a browser, with screenshots: uv run tobi508 results",
        "",
        "Saved in " + str(run_dir),
        "  pre-scrt.json  the results in the rows of DHS's SCRT report",
        "  report.json    the full record, with the evidence",
        _wrap(
            f"These are working files. A run after {until} deletes them, so copy "
            "what you want to keep.",
            "",
        ),
    ]
    return "\n".join(lines)


def _problem(exc: Exception, channel: str) -> str:
    """Why nothing was tested, on one redacted line."""
    from tobi508.pipeline import RunRefused
    from tobi508.redact import safe_error

    if isinstance(exc, RunRefused):
        return for_person(str(exc))
    if "BrowserType.launch" in str(exc):
        return (
            f"The browser did not start (BROWSER_CHANNEL={channel}). With no "
            "Google Chrome, or no display, set BROWSER_CHANNEL=chromium and "
            "HEADLESS=true in .env and run: uv run playwright install chromium"
        )
    return for_person(safe_error(exc))


def run_test(args: argparse.Namespace) -> int:
    from tobi508 import config
    from tobi508.pipeline import run_tt_tests

    s = config.settings
    tests = args.tests or _built()
    compared = [t.value for t in tests if t.value in COMPARE]
    notes = ["Testing takes minutes, not seconds. Ctrl+C stops it and keeps nothing."]
    if compared and not args.other_pages:
        notes.append(
            f"To run {', '.join(compared)} too, stop and add --other-pages: "
            "without other pages of the same site to compare, a person needs to "
            "check them."
        )

    def say(text: str) -> None:
        print(text, file=sys.stderr, flush=True)

    async def progress(step: float, total: float | None, message: str) -> None:
        while notes:  # once the page is allowed and the browser has started
            say(notes.pop(0))
        say(printable(message))

    async def run() -> RunResult:
        try:
            return await run_tt_tests(
                s,
                args.url,
                tests,
                progress,
                args.no_time_limit or s.no_time_limit_default,
                args.other_pages,
                lift_media_cap=args.no_time_limit,
            )
        except asyncio.CancelledError:
            # Ctrl+C: the run's own tasks end with their browser closed, and
            # asyncio would print a stack trace for each.
            asyncio.get_running_loop().set_exception_handler(lambda *_: None)
            raise

    try:
        result = asyncio.run(run())
    except KeyboardInterrupt:
        say("Stopped. Nothing from this run was kept.")
        return 130
    except Exception as exc:
        say(f"Nothing was tested. {_problem(exc, s.browser_channel)}")
        return 1
    print(summary(result, s.runs_dir / result.run_id), flush=True)
    return 0


def write_markdown(s: Settings, run_id: str | None) -> int:
    """Write a run's results.md: the run asked for, or the newest finished."""
    from tobi508 import resultspage, runmarkdown, runview

    for d in resultspage.runs(s):
        if run_id is not None and d.name != run_id:
            continue
        r = runview.load(d)
        if run_id is None and not runview.finished(d):
            continue  # its judge may still change the results
        if isinstance(r, str):
            if run_id is None:
                continue
            print(f"{run_id}: {r}.", file=sys.stderr)
            return 1
        v = runview.view(r, d, s.run_ttl_hours)
        print(f"Wrote {runmarkdown.write(v, d)}")
        print("Its screenshots are files in that folder: to keep it, copy the folder.")
        return 0
    print(f"No finished run{f' {run_id}' if run_id else ''} here.", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        from tobi508.app import main as serve

        serve()
        return
    for stream in (sys.stdout, sys.stderr):
        # A page's text may hold characters this console cannot show.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "results":
        from tobi508 import config, resultspage

        if args.format == "markdown":
            if args.port is not None:
                parser.error("--port is for the page; --format markdown has none")
            raise SystemExit(write_markdown(config.settings, args.run))
        raise SystemExit(
            resultspage.serve(
                config.settings, PORT if args.port is None else args.port, args.run
            )
        )
    raise SystemExit(run_test(args))


if __name__ == "__main__":
    main()
