"""TDD tests for Neo4j health check, tight timeout budget, circuit-breaker, and Supabase fallback."""
from __future__ import annotations

import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.database.vbpl_hybrid_search as hs


def _reset_cb(monkeypatch) -> None:
    hs.reset_neo4j_state()
    monkeypatch.setenv("ENABLE_NEO4J_GRAPH", "1")
    monkeypatch.setenv("NEO4J_URI", "neo4j+s://fake.databases.neo4j.io")
    monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
    monkeypatch.setenv("NEO4J_PASSWORD", "dummy")


def test_healthy_graph_uses_neo4j_without_fallback(monkeypatch) -> None:
    _reset_cb(monkeypatch)
    fb_called = []
    monkeypatch.setattr(hs, "_neo4j_query_superseding", lambda ids, lim: ["new-doc-1"])
    monkeypatch.setattr(hs, "_supabase_query_superseding", lambda ids, lim: (fb_called.append(1) or ["sb-doc"]))

    out = hs._get_neo4j_superseding_docs(["old-1"])
    assert out == ["new-doc-1"]
    assert fb_called == []
    assert hs.get_neo4j_health()["status"] == "healthy"


def test_graph_error_opens_circuit_breaker_and_falls_back(monkeypatch) -> None:
    _reset_cb(monkeypatch)
    calls = []

    def boom(ids, lim):
        calls.append(1)
        raise RuntimeError("Unable to retrieve routing information")

    monkeypatch.setattr(hs, "_neo4j_query_superseding", boom)
    monkeypatch.setattr(hs, "_supabase_query_superseding", lambda ids, lim: ["sb-doc-1"])

    assert hs._get_neo4j_superseding_docs(["old-1"]) == ["sb-doc-1"]
    assert len(calls) == 1
    assert hs.get_neo4j_health()["status"] == "open"

    # Second call within cooldown must skip Neo4j entirely (no retry hang)
    assert hs._get_neo4j_superseding_docs(["old-1"]) == ["sb-doc-1"]
    assert len(calls) == 1


def test_circuit_breaker_recovers_after_cooldown(monkeypatch) -> None:
    _reset_cb(monkeypatch)
    monkeypatch.setattr(hs, "NEO4J_CB_COOLDOWN_S", 0.05)

    def boom(ids, lim):
        raise TimeoutError("timed out")

    monkeypatch.setattr(hs, "_neo4j_query_superseding", boom)
    monkeypatch.setattr(hs, "_supabase_query_superseding", lambda ids, lim: ["sb-doc-1"])
    assert hs._get_neo4j_superseding_docs(["old-1"]) == ["sb-doc-1"]
    assert hs.get_neo4j_health()["status"] == "open"

    time.sleep(0.08)
    monkeypatch.setattr(hs, "_neo4j_query_superseding", lambda ids, lim: ["recovered-doc"])
    assert hs._get_neo4j_superseding_docs(["old-1"]) == ["recovered-doc"]
    assert hs.get_neo4j_health()["status"] == "healthy"


def test_check_neo4j_health_returns_status(monkeypatch) -> None:
    _reset_cb(monkeypatch)
    monkeypatch.setattr(hs, "_neo4j_query_superseding", lambda ids, lim: [])
    res = hs.check_neo4j_health()
    assert res["status"] == "healthy"
    assert "cooldown_s" in res
