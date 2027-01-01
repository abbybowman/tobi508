"""One run's results as a Markdown file (#184): `tobi508 results --format
markdown`. Draws runview.py's records, as resultspage.py does in HTML.

The file goes in the run's folder, because its pictures are links to files
there. Text from tested pages goes through `esc`, so that it cannot become a
link, a picture, a heading, HTML or, pasted into GitHub, a mention.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote

from tobi508.runview import Picture, Place, RunView, Test

NAME = "results.md"
QUESTIONS_AT = (
    "To read the full wording and how to decide, run `uv run tobi508 results` and "
    "open this run."
)
_SPECIAL = re.compile(r"([\\`*_\[\]<>|~&$#])")
# A list, heading or rule that would start at the beginning of a line.
_START = re.compile(r"^(\s*)(?:([-+=])|(\d+)([.)]))")


def esc(text: str) -> str:
    """Text (one line) that Markdown shows as it is."""
    text = _SPECIAL.sub(r"\\\1", text)
    text = _START.sub(
        lambda m: f"{m[1]}\\{m[2]}" if m[2] else f"{m[1]}{m[3]}\\{m[4]}", text
    )
    # Bare addresses would become links in many viewers.
    text = text.replace("://", "\\://")
    text = re.sub(r"\b(www)\.", r"\1\\.", text, flags=re.I)
    # GitHub notifies people named with @; a comment after it stops that.
    return text.replace("@", "@<!-- -->")


def _pictures(pictures: list[Picture], indent: str) -> list[str]:
    out = []
    for p in pictures:
        out += ["", f"{indent}![{esc(p.caption)}]({quote(p.path)})"]
        if len(pictures) > 1:
            out += ["", f"{indent}{esc(p.caption)}"]
    return out


def _places(places: list[Place]) -> list[str]:
    out = []
    for p in places:
        out += [f"- {esc(p.text)}", *_pictures(p.pictures, "  ")]
        if p.pictures:
            out.append("")
    return out


def _test(t: Test, word: str) -> list[str]:
    out = ["", f"### {esc(t.name)}", "", f"**{word}.** {esc(t.summary)}"]
    if t.partly:
        out += ["", esc(t.partly)]
    for p in t.places:
        out += ["", f"**{p.title}**", "", *_places(p.first)]
        if p.more:
            # The rest as text: their pictures are on the results page.
            out += ["", f"**{len(p.more)} more like these**", ""]
            out += [f"- {esc(x.text)}" for x in p.more]
    if t.quiet:
        out += ["", f"{t.quiet_label}."]
    if t.questions:
        # Not their text, which is long and written for a model.
        n = len(t.questions)
        out += ["", f"**{n} open question{'s' if n != 1 else ''}.** {QUESTIONS_AT}"]
        out += [""] + [
            f"- The model was unsure: {esc(q.unsure)}" for q in t.questions if q.unsure
        ]
    if t.links:
        links = ", ".join(f"[{esc(name)}]({url})" for name, url in t.links)
        out += ["", f"W3C: understanding {links}"]
    return out


def markdown(v: RunView) -> str:
    out = [
        f"# Results for {esc(v.address)}",
        "",
    ]
    out += [f"- **{k}:** {esc(x)}" for k, x in v.facts]
    if v.errors:
        out += ["", "## Problems during the run", ""]
        out += [f"- {esc(e)}" for e in v.errors]
    if v.again:
        out += ["", "## To finish more tests", ""]
        out += ["Test the page again with these options:", ""]
        out += [f"- `{c}`" for c in v.again]
    out += ["", "## Test results", "", "| Test ID | Test name | Result |"]
    out.append("| --- | --- | --- |")
    out += [f"| {t.id} | {esc(t.short_name)} | {g.word} |" for t, g in v.in_order()]
    for g in v.groups:
        out += ["", f"## {g.word} ({len(g.tests)})"]
        for t in g.tests:
            out += _test(t, g.word)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)) + "\n"


def write(v: RunView, run_dir: Path) -> Path:
    path = run_dir / NAME
    path.write_text(markdown(v), encoding="utf-8")
    return path
