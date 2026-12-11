"""A failed test's run, kept for CI to upload (tests/conftest.py; #151)."""

from __future__ import annotations

from .conftest import keep_run_text


def test_keeps_the_text_evidence_only(tmp_path):
    runs = tmp_path / "runs"
    ev = runs / "r1" / "evidence"
    ev.mkdir(parents=True)
    (ev / "walk.json").write_text("{}")
    (runs / "r1" / "steps.jsonl").write_text("{}\n")
    (ev / "page.har.zip").write_bytes(b"x")
    (ev / "shot.png").write_bytes(b"x")
    dest = tmp_path / "kept"
    assert keep_run_text(runs, dest) == 2
    assert (dest / "r1" / "evidence" / "walk.json").is_file()
    assert (dest / "r1" / "steps.jsonl").is_file()
    assert not list(dest.rglob("*.har.zip")) and not list(dest.rglob("*.png"))
