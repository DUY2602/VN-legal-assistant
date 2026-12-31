"""Unit tests for D5 thread-safe JSONL interaction logger."""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.bot.interaction_logger import log_interaction


def test_writes_expected_fields_and_truncates_question(tmp_path: Path) -> None:
    p = tmp_path / "d5.jsonl"
    ok = log_interaction(
        event_id="evt-secret-123",
        route="pair_check",
        question="Q" * 800,
        evidence_ids=["c1", "c2"],
        abstained=False,
        status="ok",
        timings_ms={"search": 120.44, "llm": 450.12},
        total_ms=600.78,
        kb_version=7,
        log_path=p,
    )
    assert ok is True
    row = json.loads(p.read_text(encoding="utf-8").strip())
    assert row["route"] == "pair_check"
    assert len(row["question"]) == 500
    assert row["evidence_ids"] == ["c1", "c2"]
    assert row["abstained"] is False
    assert row["status"] == "ok"
    assert row["kb_version"] == 7
    assert row["event_id_hash"] != "evt-secret-123"
    assert len(row["event_id_hash"]) == 16
    assert row["timings_ms"] == {"search": 120.4, "llm": 450.1}
    assert row["total_ms"] == 600.8


def test_multithreaded_writes_never_corrupt_lines(tmp_path: Path) -> None:
    p = tmp_path / "concurrent.jsonl"

    def _write(i: int) -> bool:
        return log_interaction(
            event_id=f"ev-{i}",
            route="standard",
            question=f"Câu hỏi {i}",
            evidence_ids=[f"id-{i}"],
            status="abstain" if i % 2 == 0 else "ok",
            abstained=(i % 2 == 0),
            total_ms=float(i),
            log_path=p,
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_write, range(40)))
    assert all(results)
    lines = p.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 40
    parsed = [json.loads(ln) for ln in lines]
    assert len({r["event_id_hash"] for r in parsed}) == 40


def test_invalid_path_swallows_error_and_returns_false(tmp_path: Path) -> None:
    # Passing an existing directory as a file path triggers an I/O error cleanly
    assert log_interaction(event_id="x", status="error", log_path=tmp_path) is False
