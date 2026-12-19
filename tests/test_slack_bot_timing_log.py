"""TDD test verifying SlackBot logs non-secret per-stage timing metrics."""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.bot.slack_bot as sb


def test_format_timing_log_contains_all_stages_and_no_secrets() -> None:
    line = sb._format_timing_log(ack_ms=120.5, search_ms=9485.2, fmt_ms=1.9, update_ms=210.4, total_ms=9818.0)
    assert "ack_ms=120.5" in line
    assert "search_ms=9485.2" in line
    assert "fmt_ms=1.9" in line
    assert "update_ms=210.4" in line
    assert "total_ms=9818.0" in line
    assert "TOKEN" not in line.upper()
    assert "KEY" not in line.upper()
    assert "PASSWORD" not in line.upper()
