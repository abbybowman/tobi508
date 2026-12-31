"""SCRATCH: every 9.C test page through the function-first design, beside the
outcome the test expects. Prints; asserts nothing. Set SCRATCH_9C_OUT."""

import json
import os
from pathlib import Path

import pytest

from tobi508.checks import t9c, t9c_functions
from tobi508.models import TestId

from .harness import run_shared
from .test_fixtures_9x import EXPECTED

OUT = os.getenv("SCRATCH_9C_OUT")
CASES = sorted(c for c, v in EXPECTED.items() if "9.C" in v[2])


@pytest.mark.skipif(not OUT, reason="scratch: set SCRATCH_9C_OUT")
@pytest.mark.parametrize("case", CASES)
async def test_beside(case, settings, server):
    page, others, want, _ = EXPECTED[case]
    page, hash_, frag = page.partition("#")
    res = await run_shared(
        settings,
        f"{server.base}/9x/{page}.html{hash_}{frag}",
        [TestId.T9C],
        [f"{server.base}/9x/{o}.html" for o in others],
    )
    ev = [
        f
        for f in (settings.runs_dir / res.run_id).rglob("*.json")
        if "9c" in f.name.lower()
    ]
    st = t9c.State9C.model_validate_json(ev[0].read_text()) if ev else None
    d = t9c_functions.decide(st) if st and len(st.pages) > 1 else None
    nm = lambda cs: [c.andi_name for c in cs]  # noqa: E731
    row = {
        "case": case,
        "want": want["9.C"],
        "old": [f.outcome.value for f in res.report.findings][0],
        "old_asks": len(t9c._asked(st)) if st else 0,
        "new": d and d.outcome,
        "why": d and d.why,
        "same": d and d.same,
        "names": d and [(m.known_by, nm(m.here), nm(m.there)) for _, m in d.ask_names],
        "functions": d and [(nm(a), nm(b)) for _, a, b in d.ask_functions],
        "content_links": d and [(nm(m.here), nm(m.there)) for _, m in d.content_links],
        "name_only": d and d.name_only,
    }
    with Path(OUT).open("a") as f:
        f.write(json.dumps(row) + "\n")
