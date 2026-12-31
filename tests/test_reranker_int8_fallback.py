"""TDD tests for reranker dynamic INT8 quantization and FP32 fallback."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.database.vbpl_hybrid_search as hs


def test_get_reranker_status_includes_mode() -> None:
    status = hs.get_reranker_status()
    assert "mode" in status
    assert status["mode"] in ("int8", "fp32", "unavailable")
