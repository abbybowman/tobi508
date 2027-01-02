"""One run's results as a Markdown file (#184): `tobi508 results --format
markdown`. Draws runview.py's records, as resultspage.py does in HTML.

The file goes in the run's folder, because its pictures are links to files
there. Text from tested pages goes through `esc`, so that it cannot become a
link, a picture, a heading, HTML or, pasted into GitHub, a mention.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageOps

from tobi508.runview import Picture, Place, PlaceList, RunView, Test

NAME = "results.md"
# Copies of the pictures with a border, since Markdown cannot draw one.
PICTURES = "results-pictures"
BORDER, GRAY = 2, (200, 200, 200)  # pixels; light gray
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


def _name(path: str) -> str:
    """The bordered copy of a picture, relative to the run's folder."""
    return f"{PICTURES}/{path.removeprefix('evidence/shots/').replace('/', '-')}"


def _pictures(pictures: list[Picture], indent: str) -> list[str]:
    """Each picture under its caption."""
    out = []
    for p in pictures:
        out += ["", f"{indent}{esc(p.caption)}:"]
        out += ["", f"{indent}![{esc(p.caption)}]({quote(_name(p.path))})"]
    return out


def _places(places: list[Place], pictures: bool = True) -> list[str]:
    out = []
    for p in places:
        notes = [f"{k}: {esc(x)}" for k, x in p.facts]
        notes += [f"Why the LLM was unsure: {esc(x)}" for x in p.unsure]
        # A question about the whole page has no place to name.
        text, *notes = [esc(p.text), *notes] if p.text else notes or ["The page"]
        out.append(f"- {text}")
        for n in notes:
            out += ["", f"  {n}"]
        shown = p.pictures if pictures else []
        out += _pictures(shown, "  ")
        if notes or shown:
            out.append("")
    return out


def _list(p: PlaceList) -> list[str]:
    out = [] if p.asks else ["", f"#### {p.title}", ""]
    for a in p.asks:
        out += ["", f"#### {esc(a.question)}", ""]
        out += [f"- **{k}** {esc(x)}" for k, x in a.decide]
    if p.asks and any(x.text or x.facts or x.pictures or x.unsure for x in p.first):
        out += ["", "**Where to look:**", ""]
    elif p.asks:
        return out
    out += _places(p.first)
    if p.more:
        left_out = any(x.pictures for x in p.more)
        where = " Their pictures are on the results page." if left_out else ""
        out += ["", f"**{len(p.more)} more like these:**{where}", ""]
        out += _places(p.more, pictures=False)
    return out


def _test(t: Test, word: str) -> list[str]:
    out = ["", f"### {esc(t.name)}", "", f"**{word}.** {esc(t.summary)}".strip()]
    for p in t.places:
        out += _list(p)
    if t.quiet and t.places:
        out += ["", f"{t.quiet_label}."]
    if t.links:
        links = ", ".join(f"[{esc(name)}]({url})" for name, url in t.links)
        out += ["", f"W3C: understanding {links}"]
    return out


def markdown(v: RunView) -> str:
    out = [
        f"# Results for {esc(v.address)}",
        "",
        esc(v.disclaimer),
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


def _bordered(source: Path, target: Path) -> None:
    """A copy of a screenshot with a light gray border. The original, which is
    evidence, is not changed."""
    target.parent.mkdir(exist_ok=True)
    try:
        with Image.open(source) as image:
            ImageOps.expand(image.convert("RGB"), BORDER, GRAY).save(target)
    except (OSError, ValueError, SyntaxError):
        shutil.copyfile(source, target)  # better without a border than missing


def write(v: RunView, run_dir: Path) -> Path:
    for g in v.groups:
        for t in g.tests:
            for p in [x for shown in t.places for x in shown.first]:
                for picture in p.pictures:
                    _bordered(run_dir / picture.path, run_dir / _name(picture.path))
    path = run_dir / NAME
    path.write_text(markdown(v), encoding="utf-8")
    return path
