"""SCRT report files: the pre-SCRT format, reading SCRT and pre-SCRT files,
and writing a pre-SCRT file from a run's report.

SCRT (DHS's Section 508 Compliance Reporting Tool, third_party/scrt/) saves
a TT 5.1.3 test record as JSON: a one-item array with Product, System and
Tester blocks and one Criteria row per test (more rows for child issues).
pre-SCRT keeps SCRT's shape and field names where they mean the same thing,
typed for Python, plus two kinds of field (issue #181):
- **Named in SCRT's style**, proposed as additions to SCRT itself, for any
  tool and any number of people: `Contributors`, and each row's `TestedBy`
  (who is responsible for it), `TestedDate` and `AssistedBy`. A blank row with
  a `TestedBy` is not finished; one without is not started.
- **Lowercase**, the pre-SCRT file's own: the disclaimer, `certified`, `runs`,
  each row's `run` and `needs_review`.
It is a top-level object, so SCRT (which reads `jsonData[0]`) cannot load
it as a formal report (tests/test_scrt_tool.py loads one in SCRT to check).

No outcome is decided here. A tool row copies the outcome the rules spec
produced (principle 2); a row read from an SCRT file is its tester's.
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

from pydantic import (
    BaseModel,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from tobi508 import catalog
from tobi508.config import REPO_ROOT
from tobi508.judgment import current_record
from tobi508.models import (
    NOT_CERTIFIED_DISCLAIMER,
    DecidedBy,
    Finding,
    Outcome,
    RecordedAnswer,
    Report,
)

# The pre-SCRT file's format, in semver. It stays 0.x, where any minor version
# may change the shape, until it is agreed with the DHS Trusted Tester lead;
# 1.0 is that agreed version. "pre-scrt/1" is 0.1's tag from before semver.
# Older files are converted when read (_from_0_1), never rewritten.
FORMAT = "pre-scrt/0.2"
_OLD_TAGS = ("pre-scrt/1", "pre-scrt/0.1")
# A blank row nobody tested: a pre-SCRT comment's words. Never "not tested":
# "Not Tested" is one of SCRT's results.
NOT_STARTED = "This test was not started"
TEMPLATE = (
    REPO_ROOT / "third_party" / "scrt" / "Resources" / "SuccessCriteriaTT5.1.3.json"
)
AGENT_EVAL = "Agent-assisted (not a Trusted Tester evaluation)"
EVAL_VERSION = "v.5.1.3"
# A bad file's own text can be in an error, and an agent reads the error: cut.
ERROR_CHARS = 200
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


class Contributor(BaseModel):
    """A person or a tool that worked on the file. SCRT names one tester for
    the whole file; rows point here by `C_Key`."""

    C_Key: str = Field(
        pattern=r"^[^\s,]+$", description="Unique in the file; no spaces or commas."
    )
    C_Type: Literal["Person", "Tool"] = Field(
        description="A language model is a tool with its own entry."
    )
    C_Name: str | None = None
    C_Version: str | None = Field(default=None, description="A tool's version.")
    C_ID: str | None = Field(
        default=None,
        description="A person's Trusted Tester number, as T_ID. None means not "
        'stated, never "not certified".',
    )
    C_Desc: str | None = None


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
    TestedBy: str | None = Field(
        default=None,
        description="C_Key of whoever is responsible for the row. A person here "
        "performed the test themselves. None: not started.",
    )
    TestedDate: datetime | None = Field(
        default=None, description="When the row was last worked on."
    )
    AssistedBy: list[str] = Field(
        default_factory=list,
        description="C_Keys of everyone and everything else that contributed. "
        "Text separated by commas, as SCRT would hold it, is read too.",
    )
    run: str | None = Field(default=None, description="A run_id in the file's runs.")

    @field_validator("AssistedBy", mode="before")
    @classmethod
    def _split_keys(cls, v: Any) -> Any:
        return [k.strip() for k in v.split(",") if k.strip()] if type(v) is str else v

    @model_validator(mode="after")
    def _result_has_a_tester(self) -> Row:
        if self.TestResult is not None and self.TestedBy is None:
            raise ValueError(
                f"{self.TestID[:20]!r} has a result but no TestedBy: say who tested it"
            )
        return self

    @property
    def started(self) -> bool:
        """Someone tested the row, finished or not."""
        return self.TestedBy is not None


class RunRef(BaseModel):
    run_id: str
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
    Contributors: list[Contributor] = Field(default_factory=list)
    Criteria: list[Row] = Field(default_factory=list)

    @model_validator(mode="after")
    def _rows_name_contributors(self) -> PreScrt:
        keys = [c.C_Key for c in self.Contributors]
        if len(set(keys)) != len(keys):
            raise ValueError("two Contributors have the same C_Key")
        for n, r in enumerate(self.Criteria, 1):
            named = [r.TestedBy, *r.AssistedBy]
            if any(k is not None and k not in keys for k in named):
                raise ValueError(f"row {n} names someone who is not in Contributors")
        return self

    def contributor(self, key: str | None) -> Contributor | None:
        return next((c for c in self.Contributors if c.C_Key == key), None)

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
        raise NotAReport(f"Unknown TT 5.1.3 test ID {raw[:20]!r}")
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
    """One SCRT record (the array's first item) as pre-SCRT. SCRT names one
    tester, so they are the one contributor. A blank row they left a comment
    or a screenshot on is not finished; any other blank row is not started."""
    p = record.get("Product") or {}
    s = record.get("System") or {}
    t = record.get("Tester") or {}
    name = " ".join(x for x in (_text(t.get("T_fstnm")), _text(t.get("T_lstnm"))) if x)
    tester = Contributor(
        C_Key="tester", C_Type="Person", C_Name=name or None, C_ID=_text(t.get("T_ID"))
    )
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
        comment, shot = _text(c.get("TesterComment")), _text(c.get("ImageSrc"))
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
                TesterComment=comment,
                location=_text(c.get("location")),
                GlobalIssue=_global(c.get("GlobalIssue")),
                ImageSrc=shot,
                ImageSrc2=_text(c.get("ImageSrc2")),
                RemediationDetails=_text(c.get("RemediationDetails")),
                RemediationDate=_text(c.get("RemediationDate")),
                parent=parent,
                TestedBy=tester.C_Key if result or comment or shot else None,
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
        Contributors=[tester],
        Criteria=rows,
    )


TOBI_DESC = "Runs Trusted Tester checks in Chrome and applies fixed rules"
# 0.1 said "rule" on every row, so whether a model helped is lost.
OLD_DESC = (
    TOBI_DESC + ". This file is in an older format that does not record "
    "whether a language model answered any of its open questions"
)


def _tobi(version: str | None, desc: str = TOBI_DESC) -> Contributor:
    return Contributor(
        C_Key="tobi", C_Type="Tool", C_Name="TOBI", C_Version=version, C_Desc=desc
    )


def _from_0_1(data: dict[str, Any]) -> dict[str, Any]:
    """A pre-scrt/0.1 file (or pre-scrt/1, the same) in 0.2's shape. Only TOBI
    wrote 0.1, from its own runs; anything else is refused, never guessed at.
    TOBI tested a row whose spec was run (it has spec rows), even where 0.1
    said "not performed". The demo viewer does the same (fromOld in
    viewer.js)."""
    rows = []
    for c in data["Criteria"]:
        s = c["source"]
        if s["by"] != "tool" or s.get("decided_by") not in (None, "rule"):
            raise ValueError("a row that TOBI's rules did not decide")
        if c.get("review"):
            raise ValueError("a reviewed row")
        ran = s.get("performed") is not False or bool(s.get("rows"))
        who = {"TestedBy": "tobi", "run": s.get("run_id")} if ran else {}
        rows.append({**c, **who})
    runs = data.get("runs") or []
    version = next(
        (v for r in runs if (v := (r.get("versions") or {}).get("tobi508"))), None
    )
    tobi = _tobi(version, OLD_DESC).model_dump()
    return {**data, "format": FORMAT, "Criteria": rows, "Contributors": [tobi]}


def parse(text: str) -> PreScrt:
    """Read an SCRT or pre-SCRT file. Raises NotAReport for anything else."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise NotAReport(f"Not JSON: {exc.msg} at line {exc.lineno}") from None
    if isinstance(data, dict):
        tag = data.get("format")
        if tag != FORMAT and tag not in _OLD_TAGS:
            raise NotAReport(f"Not a pre-SCRT file (format {str(tag)[:40]!r})")
        if tag != FORMAT:
            try:
                data = _from_0_1(data)
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                why = f"{type(exc).__name__}: {exc}"[:ERROR_CHARS]
                raise NotAReport(f"Not a valid {tag} file: {why}") from None
        try:
            doc = PreScrt.model_validate(data)
        except ValidationError as exc:
            e = exc.errors(include_url=False, include_input=False)[0]
            where = ".".join(str(x) for x in e["loc"])
            why = f"{where}: {e['msg']}"[:ERROR_CHARS]
            raise NotAReport(f"Not a valid pre-SCRT file: {why}") from None
        for r in doc.Criteria:
            r.TestID = normalize_id(r.TestID)
        return doc
    if (
        isinstance(data, list)
        and data
        and isinstance(data[0], dict)
        and isinstance(data[0].get("Criteria"), list)
    ):
        try:
            return from_scrt(data[0])
        except NotAReport:
            raise
        except (AttributeError, TypeError, ValueError) as exc:
            why = f"{type(exc).__name__}: {exc}"[:ERROR_CHARS]
            raise NotAReport(f"Not a valid SCRT file: {why}") from None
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


def _answers_used(f: Finding, report: Report) -> list[RecordedAnswer]:
    """The answers in force that a finding's rules read: to its own test's
    questions, and to another test's where the check says so (5.B reads
    5.A's)."""
    ids = dict.fromkeys(
        r.question.question_id
        for r in report.answers
        if r.question.test_id == f.test_id
    )
    return [
        r
        for i in dict.fromkeys([*ids, *f.other_answers])
        if (r := current_record(report, i))
    ]


def _answerer(r: RecordedAnswer, report: Report) -> Contributor:
    """Who gave an answer. A model's name comes from the server or its
    settings, never from the caller."""
    if r.answer.decided_by is DecidedBy.HUMAN:
        # The review page (#185) will say who; until then no name reaches here.
        return Contributor(
            C_Key="person", C_Type="Person", C_Desc="Answered TOBI's open questions"
        )
    server, _, model = r.answer.answered_by.partition(":")
    if server == "server" and model:
        return Contributor(
            C_Key=re.sub(r"[\s,]+", "-", model),
            C_Type="Tool",
            C_Name=model,
            C_Desc="Language model that answered TOBI's open questions on the server",
        )
    known = report.versions.judging_model
    named = known not in ("", "none") and not known.startswith("server:")
    return Contributor(
        C_Key="agent",
        C_Type="Tool",
        C_Name="Calling agent",
        C_Desc="Agent that ran TOBI and answered its open questions; "
        + (f"model: {known}" if named else "its model was not recorded"),
    )


def _started(f: Finding, report: Report) -> bool:
    """TOBI ran the test, whether or not it could finish it."""
    return (
        f.outcome is not Outcome.NEEDS_REVIEW
        or bool(f.rows or f.instances)
        or f.test_id.value in report.test_times
    )


def from_report(
    report: Report, run_dir: Path, report_sha256: str | None = None
) -> PreScrt:
    """One page's run as a pre-SCRT file: the template's 61 rows in order,
    each carrying the spec's outcome in SCRT's words. A FAIL with several
    instances becomes a parent row and child rows, one per instance."""
    findings = {f.test_id.value: f for f in report.findings}
    images = _Images(run_dir, report.run_id)
    finished = report.finished_at or report.started_at
    people = {"tobi": _tobi(report.versions.tobi508)}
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
                    TesterComment=f"{NOT_STARTED}: "
                    + _not_run_reason(tmpl.TestID, report),
                )
            )
            continue
        started = _started(f, report)
        who: dict[str, Any] = {}
        if started:
            used = _answers_used(f, report)
            helped = [_answerer(r, report) for r in used]
            people |= {c.C_Key: c for c in helped}
            # Attribution is the whole test's: a failing place is not linked
            # to its questions, so child rows say the same as their parent.
            who = {
                "TestedBy": "tobi",
                "TestedDate": max([finished, *(r.recorded_at for r in used)]),
                "AssistedBy": list(dict.fromkeys(c.C_Key for c in helped)),
            }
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
                    run=report.run_id if started else None,
                    **who,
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
                report_sha256=report_sha256,
                versions=v.model_dump(mode="json"),
            )
        ],
        Contributors=list(people.values()),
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
