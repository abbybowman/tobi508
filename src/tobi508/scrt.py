"""SCRT report files: the pre-SCRT format, reading SCRT and pre-SCRT files,
and writing a pre-SCRT file from a run's report.

SCRT (DHS's Section 508 Compliance Reporting Tool, third_party/scrt/) saves
a TT 5.1.3 test record as JSON: a one-item array with Product, System and
Tester blocks and one Criteria row per test (more rows for child issues).
pre-SCRT keeps SCRT's shape and field names where they mean the same thing,
typed for Python, plus what agent-assisted results need: the disclaimer,
who decided each row (a rule, a model or a person), which rows need a
person, and who reviewed each row. It is tool-agnostic: `runs` names the
tool, so another tool (axe-core, pa11y) could write one too. A row says
nothing it repeats from elsewhere in the file (issue #181): its spec and
tool versions are its run's, and a row with no `source` was not performed.
It is a top-level object, so SCRT (which reads `jsonData[0]`) cannot load
it as a formal report (tests/test_scrt_tool.py loads one in SCRT to check).

No outcome is decided here. A tool row copies the outcome the rules spec
produced (principle 2); a row read from an SCRT file is a person's.
Quirks of SCRT's files: docs/solutions/scrt-format.md.
"""

from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import re
from datetime import datetime
from enum import Enum
from functools import cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from tobi508 import catalog
from tobi508.config import REPO_ROOT
from tobi508.judgment import current_answer
from tobi508.models import (
    NOT_CERTIFIED_DISCLAIMER,
    TEST_NOT_PERFORMED_NOTE,
    DecidedBy,
    Finding,
    Outcome,
    Report,
)

# The pre-SCRT file's format, in semver. It stays 0.x, where any minor version
# may change the shape, until it is agreed with the DHS Trusted Tester lead;
# 1.0 is that agreed version. "pre-scrt/1" is 0.1's tag from before semver.
# Older files are converted when read (_from_0_1), never rewritten.
FORMAT = "pre-scrt/0.2"
_OLD_TAGS = {"pre-scrt/1", "pre-scrt/0.1"}
# A row with no source was not performed, by a person or a tool: the viewer's
# and a pre-SCRT comment's words. TOBI's own report note (TEST_NOT_PERFORMED_NOTE)
# says it could not perform the test.
NOT_PERFORMED = "This test was not performed"
TEMPLATE = (
    REPO_ROOT / "third_party" / "scrt" / "Resources" / "SuccessCriteriaTT5.1.3.json"
)
AGENT_EVAL = "Agent-assisted (not a Trusted Tester evaluation)"
EVAL_VERSION = "v.5.1.3"
# Inline screenshots per file, in bytes of image data. Past this, a row keeps
# a note pointing to the run's evidence instead of the image.
MAX_IMAGE_BYTES = 4_000_000
_IMAGE = re.compile(r"\.(png|jpe?g|gif)$", re.I)


class ScrtResult(str, Enum):
    """SCRT's result names (createReport.js). Blank is None, never a result."""

    PASS = "Pass"
    FAIL = "Fail"
    DNA = "Does Not Apply"
    NOT_TESTED = "Not Tested"


# The spec's outcome written in SCRT's words. NEEDS_REVIEW has no SCRT word:
# the row stays blank and is flagged for a person.
RESULT_OF: dict[Outcome, ScrtResult | None] = {
    Outcome.PASS: ScrtResult.PASS,
    Outcome.FAIL: ScrtResult.FAIL,
    Outcome.DNA: ScrtResult.DNA,
    Outcome.NOT_TESTED: ScrtResult.NOT_TESTED,
    Outcome.NEEDS_REVIEW: None,
}


class ScrtProduct(BaseModel):
    P_Name: str | None = None
    P_Version: str | None = None
    P_Owner: str | None = None
    P_Type: str | None = None
    P_Location: str | None = Field(default=None, description="The page URL.")
    P_Desc: str | None = None
    P_Notes: str | None = None


class Browser(BaseModel):
    name: str
    version: str | None = None


class ScrtSystem(BaseModel):
    os: list[str] = Field(default_factory=list)
    browsers: list[Browser] = Field(default_factory=list)


class ScrtTester(BaseModel):
    T_fstnm: str | None = None
    T_lstnm: str | None = None
    T_companyname: str | None = None
    T_cntc: str | None = None
    T_ID: str | None = Field(default=None, description="Trusted Tester number.")
    T_Role: str | None = None
    T_scope: str | None = None
    T_Date: str | None = None
    T_eval: str | None = None
    T_evalMthd_Vrsn: str | None = None


class Person(BaseModel):
    name: str | None = None
    certified_tt: bool = Field(
        default=False,
        description="Whether the person is a certified Trusted Tester. A fact "
        "about the person, never about the page (principle 1).",
    )


class Source(BaseModel):
    """Who decided a row's result. A row with no source was not performed."""

    by: Literal["rule", "model", "person"] = Field(
        description="rule: deterministic code alone (a rules spec, axe-core); "
        "model: an LLM's answers were used (TOBI's judge's or the calling "
        "agent's); person: a person."
    )
    run: str | None = Field(default=None, description="A run_id in the file's runs.")
    person: Person | None = Field(default=None, description="Set when by is person.")
    at: datetime | None = None

    @model_validator(mode="after")
    def _person_iff_by_person(self) -> Source:
        if (self.by == "person") != (self.person is not None):
            raise ValueError("source.person is set exactly when source.by is person")
        return self


class Review(BaseModel):
    """A person's review of a row. A row with none is not reviewed."""

    by: Person
    at: datetime


class Row(BaseModel):
    TestID: str
    TestName: str | None = None
    Test: str | None = None
    CrtID: str | None = None
    Guideline: str | None = None
    TestCondition: str | None = None
    DisabilityImpact: list[str] = Field(default_factory=list)
    TestResult: ScrtResult | None = None
    needs_review: bool = Field(
        default=False, description="The tool could not decide: a person must."
    )
    TesterComment: str | None = None
    location: str | None = None
    GlobalIssue: Literal["Yes", "No"] | None = None
    ImageSrc: str | None = Field(default=None, description="Screenshot data URL.")
    ImageSrc2: str | None = Field(default=None, description="Remediation screenshot.")
    RemediationDetails: str | None = None
    RemediationDate: str | None = None
    parent: int | None = Field(
        default=None, description="Index of the row this is a child issue of."
    )
    source: Source | None = Field(default=None, description="None: not performed.")
    review: Review | None = None

    @model_validator(mode="after")
    def _result_has_source(self) -> Row:
        if self.TestResult is not None and self.source is None:
            raise ValueError(
                f"{self.TestID} has a result but no source: say who decided it"
            )
        return self

    @property
    def performed(self) -> bool:
        return self.source is not None


class Tool(BaseModel):
    name: str
    version: str | None = None


class RunRef(BaseModel):
    run_id: str
    tool: Tool | None = None
    report_sha256: str | None = None
    versions: dict[str, Any] = Field(
        default_factory=dict,
        description="Everything the run recorded: for TOBI, each spec's version "
        "and the judging model.",
    )


class Site(BaseModel):
    name: str | None = None
    pages: list[str] = Field(default_factory=list)


class PreScrt(BaseModel):
    format: Literal["pre-scrt/0.2"] = FORMAT
    disclaimer: str = NOT_CERTIFIED_DISCLAIMER
    certified: Literal[False] = False
    origin: Literal["pre-scrt", "scrt"] = Field(
        default="pre-scrt", description="The format the file was read from."
    )
    Product: ScrtProduct = Field(default_factory=ScrtProduct)
    System: ScrtSystem = Field(default_factory=ScrtSystem)
    Tester: ScrtTester = Field(default_factory=ScrtTester)
    site: Site | None = None
    runs: list[RunRef] = Field(default_factory=list)
    Criteria: list[Row] = Field(default_factory=list)

    def results(self) -> dict[str, list[Row]]:
        """Rows by test ID, in file order (a parent and its child issues)."""
        out: dict[str, list[Row]] = {}
        for r in self.Criteria:
            out.setdefault(r.TestID, []).append(r)
        return out


class NotAReport(ValueError):
    """The text is neither an SCRT nor a pre-SCRT file."""


# ── Reading ──────────────────────────────────────────────────────────────────


def normalize_id(raw: str) -> str:
    """'7. D' and ' 1.A' -> '7.D', '1.A'; must be a TT 5.1.3 test ID."""
    tid = re.sub(r"\s+", "", raw or "")
    if tid not in catalog.tests():
        raise NotAReport(f"Unknown TT 5.1.3 test ID {raw!r}")
    return tid


def _text(v: Any) -> str | None:
    """SCRT writes empty as '' or ' ' (and sometimes 'undefined')."""
    if v is None:
        return None
    s = str(v)
    if s.strip() in ("", "undefined", "null"):
        return None
    # SCRT saves a newline as a literal " \\n " (createReport.js escapes).
    return s.replace(" \\n ", "\n").replace("\\n", "\n").strip()


def impacts(raw: str | None) -> list[str]:
    """ "'Without Vision', 'With Limited Vision'" -> a list, duplicates dropped.

    SCRT quotes each name, and one name has commas of its own ('With Limited
    Language, Cognitive, and Learning Abilities'), so a quoted list is split
    between the quotes, never at a bare comma."""
    text = (raw or "").strip()
    parts = re.split(r"'\s*,\s*'", text) if "'" in text else text.split(",")
    out: list[str] = []
    for part in parts:
        name = part.strip().strip("'").strip()
        if name and name not in out:
            out.append(name)
    return out


def _result(v: Any) -> ScrtResult | None:
    s = _text(v)
    if s is None or s == "No Selection":
        return None
    try:
        return ScrtResult(s)
    except ValueError:
        raise NotAReport(f"Unknown SCRT test result {s!r}") from None


def _global(v: Any) -> Literal["Yes", "No"] | None:
    s = _text(v)
    return s if s in ("Yes", "No") else None


def from_scrt(record: dict[str, Any]) -> PreScrt:
    """One SCRT record (the array's first item) as pre-SCRT; every result in
    it is the tester's, and a row they left blank was not performed. SCRT's
    T_ID is the tester's Trusted Tester number, so a tester with one is a
    certified Trusted Tester."""
    p = record.get("Product") or {}
    s = record.get("System") or {}
    t = record.get("Tester") or {}
    name = " ".join(x for x in (_text(t.get("T_fstnm")), _text(t.get("T_lstnm"))) if x)
    tester = Person(name=name or None, certified_tt=_text(t.get("T_ID")) is not None)
    browsers = [
        Browser(name=b.strip(), version=None)
        for b in str(s.get("S_selectedBrowser") or "").split(",")
        if b.strip()
    ]
    rows: list[Row] = []
    first: dict[str, int] = {}
    for c in record.get("Criteria") or []:
        tid = normalize_id(c.get("TestID", ""))
        parent = first.get(tid)
        first.setdefault(tid, len(rows))
        result = _result(c.get("TestResult"))
        rows.append(
            Row(
                TestID=tid,
                TestName=_text(c.get("TestName")),
                Test=_text(c.get("Test")),
                CrtID=_text(c.get("CrtID")),
                Guideline=_text(c.get("Guideline")),
                TestCondition=_text(c.get("TestCondition")),
                DisabilityImpact=impacts(c.get("DisabilityImpact")),
                TestResult=result,
                TesterComment=_text(c.get("TesterComment")),
                location=_text(c.get("location")),
                GlobalIssue=_global(c.get("GlobalIssue")),
                ImageSrc=_text(c.get("ImageSrc")),
                ImageSrc2=_text(c.get("ImageSrc2")),
                RemediationDetails=_text(c.get("RemediationDetails")),
                RemediationDate=_text(c.get("RemediationDate")),
                parent=parent,
                source=None if result is None else Source(by="person", person=tester),
            )
        )
    return PreScrt(
        origin="scrt",
        Product=ScrtProduct(**{k: _text(p.get(k)) for k in ScrtProduct.model_fields}),
        System=ScrtSystem(
            os=[
                o.strip()
                for o in str(s.get("S_selectedOS") or "").split(",")
                if o.strip()
            ],
            browsers=browsers,
        ),
        Tester=ScrtTester(**{k: _text(t.get(k)) for k in ScrtTester.model_fields}),
        Criteria=rows,
    )


_BY = {"rule": "rule", "model": "model", "human": "person"}


def _from_0_1(data: dict[str, Any]) -> dict[str, Any]:
    """A pre-scrt/0.1 file (or pre-scrt/1, the same) in 0.2's shape: the
    rule, model or person that decided a row; none when it was not performed;
    a review only when a person is named. Its outcome, spec version and spec
    rows are dropped: the row and its run's versions and report hold them."""
    rows = []
    for c in data.get("Criteria") or []:
        if not isinstance(c, dict):
            rows.append(c)
            continue
        c = dict(c)
        s, r = c.get("source"), c.get("review")
        src = None
        if isinstance(s, dict) and s.get("by") == "person":
            if c.get("TestResult") not in (None, "", "No Selection"):
                src = {"by": "person", "person": {}}
        elif isinstance(s, dict) and s.get("performed") is not False:
            by = _BY.get(s.get("decided_by") or "rule", "rule")
            src = {"by": by, "run": s.get("run_id")}
            if by == "person":
                src["person"] = {}
        c["source"] = src
        ok = isinstance(r, dict) and r.get("checked") and r.get("by") and r.get("at")
        c["review"] = {"by": {"name": r["by"]}, "at": r["at"]} if ok else None
        rows.append(c)
    runs = []
    for run in data.get("runs") or []:
        if isinstance(run, dict) and "tool" not in run:
            v = run.get("versions")
            if isinstance(v, dict) and v.get("tobi508"):
                run = {**run, "tool": {"name": "tobi508", "version": v["tobi508"]}}
        runs.append(run)
    return {**data, "format": FORMAT, "Criteria": rows, "runs": runs}


def parse(text: str) -> PreScrt:
    """Read an SCRT or pre-SCRT file. Raises NotAReport for anything else."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise NotAReport(f"Not JSON: {exc.msg} at line {exc.lineno}") from None
    if isinstance(data, dict):
        if data.get("format") in _OLD_TAGS:
            data = _from_0_1(data)
        if data.get("format") != FORMAT:
            raise NotAReport(
                f"Not a pre-SCRT file (format {str(data.get('format'))[:40]!r})"
            )
        try:
            doc = PreScrt.model_validate(data)
        except ValidationError as exc:
            e = exc.errors(include_url=False, include_input=False)[0]
            where = ".".join(str(x) for x in e["loc"])
            raise NotAReport(
                f"Not a valid pre-SCRT file: {where}: {e['msg']}"
            ) from None
        for r in doc.Criteria:
            r.TestID = normalize_id(r.TestID)
        return doc
    if (
        isinstance(data, list)
        and data
        and isinstance(data[0], dict)
        and isinstance(data[0].get("Criteria"), list)
    ):
        return from_scrt(data[0])
    raise NotAReport("Not an SCRT or pre-SCRT file")


@cache
def template_rows() -> tuple[Row, ...]:
    """The TT 5.1.3 template's rows: SCRT's text for each test, no results."""
    doc = from_scrt(json.loads(TEMPLATE.read_text("utf-8"))[0])
    return tuple(doc.Criteria)


# ── Writing from a run ───────────────────────────────────────────────────────


def _data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


class _Images:
    """Screenshots inlined up to MAX_IMAGE_BYTES per file."""

    def __init__(self, run_dir: Path, run_id: str):
        self.run_dir, self.run_id, self.used = run_dir.resolve(), run_id, 0

    def first(self, refs: list[str]) -> tuple[str | None, str | None]:
        """(data URL, note) for the first screenshot in refs."""
        for ref in refs:
            if not _IMAGE.search(ref):
                continue
            path = (self.run_dir / ref).resolve()
            if not path.is_relative_to(self.run_dir) or not path.is_file():
                continue
            size = path.stat().st_size
            if self.used + size > MAX_IMAGE_BYTES:
                return None, (
                    "Screenshot left out to keep this file small: "
                    f"run://{self.run_id}/{ref} (while the run is kept)."
                )
            self.used += size
            return _data_url(path), None
        return None, None


def _not_run_reason(test_id: str, report: Report) -> str:
    from tobi508.checks import REGISTRY
    from tobi508.models import TestId

    if TestId(test_id) not in REGISTRY:
        return "the tool does not perform this test yet."
    return "it was not selected for this run."


def _decided_by(f: Finding, report: Report) -> DecidedBy:
    """Who decided a finding, for its row. A spec row always sets the outcome
    (principle 2), so a finding says "rule" even when the spec used answers to
    open questions; the row says so: a model if any answer in force is a
    model's, else a person if any is a person's."""
    ids = {
        r.question.question_id
        for r in report.answers
        if r.question.test_id == f.test_id
    }
    by = {a.decided_by for i in ids if (a := current_answer(report, i))}
    for who in (DecidedBy.MODEL, DecidedBy.HUMAN):
        if who in by:
            return who
    return f.decided_by or DecidedBy.RULE


def from_report(
    report: Report, run_dir: Path, report_sha256: str | None = None
) -> PreScrt:
    """One page's run as a pre-SCRT file: the template's 61 rows in order,
    each carrying the spec's outcome in SCRT's words. A FAIL with several
    instances becomes a parent row and child rows, one per instance."""
    findings = {f.test_id.value: f for f in report.findings}
    images = _Images(run_dir, report.run_id)
    finished = report.finished_at or report.started_at
    rows: list[Row] = []
    for tmpl in template_rows():
        base = tmpl.model_dump(
            include={
                "TestID",
                "TestName",
                "Test",
                "CrtID",
                "Guideline",
                "TestCondition",
                "DisabilityImpact",
            }
        )
        f = findings.get(tmpl.TestID)
        if f is None:
            rows.append(
                Row(
                    **base,
                    needs_review=True,
                    TesterComment=f"{NOT_PERFORMED}: "
                    + _not_run_reason(tmpl.TestID, report),
                )
            )
            continue
        # Checked in part counts as performed (Abby, 2026-11-23); only a test
        # with nothing checked is not, and has no source.
        performed = f.note != TEST_NOT_PERFORMED_NOTE or bool(f.partly_checked)
        who = _decided_by(f, report)
        source = (
            Source(
                by=_BY[who.value],
                run=report.run_id,
                person=Person() if who is DecidedBy.HUMAN else None,
                at=finished,
            )
            if performed
            else None
        )
        result = RESULT_OF[f.outcome]
        # A FAIL's rows are the places a developer must fix: places with an
        # outcome of their own (4.D lists every stop it checked) count only
        # when that outcome is FAIL. Places with none are the failing ones.
        places = (
            [i for i in f.instances if i.outcome in (Outcome.FAIL, None)]
            if f.outcome is Outcome.FAIL
            else []
        )
        parent = len(rows)
        for n, inst in enumerate(places or [None]):
            refs = (inst.evidence_refs if inst else []) + (
                f.evidence_refs if n == 0 else []
            )
            img, img_note = images.first(refs)
            comment = f.summary if n == 0 else None
            if img_note:
                comment = f"{comment}\n{img_note}" if comment else img_note
            rows.append(
                Row(
                    **base,
                    TestResult=result,
                    needs_review=result is None,
                    TesterComment=comment or None,
                    location=(inst.description or inst.selector) if inst else None,
                    ImageSrc=img,
                    parent=None if n == 0 else parent,
                    source=source,
                )
            )
    v = report.versions
    return PreScrt(
        Product=ScrtProduct(
            P_Name=report.final_url or report.target,
            P_Location=report.final_url or report.target,
            P_Desc=f"Agent-assisted test run {report.run_id}",
            P_Notes=NOT_CERTIFIED_DISCLAIMER,
        ),
        System=ScrtSystem(
            os=[v.os],
            browsers=[Browser(name=v.browser_channel, version=v.browser)],
        ),
        Tester=ScrtTester(
            T_Date=finished.isoformat(),
            T_eval=AGENT_EVAL,
            T_evalMthd_Vrsn=EVAL_VERSION,
        ),
        runs=[
            RunRef(
                run_id=report.run_id,
                tool=Tool(name="tobi508", version=v.tobi508),
                report_sha256=report_sha256,
                versions=v.model_dump(mode="json"),
            )
        ],
        Criteria=rows,
    )


def dump(doc: PreScrt) -> str:
    return doc.model_dump_json(indent=1, exclude_none=False) + "\n"


def write_for_run(run_dir: Path, report_path: Path, report: Report) -> Path:
    """Write <run>/pre-scrt.json beside report.json."""
    sha = hashlib.sha256(report_path.read_bytes()).hexdigest()
    out = run_dir / "pre-scrt.json"
    out.write_text(dump(from_report(report, run_dir, sha)), encoding="utf-8")
    return out
