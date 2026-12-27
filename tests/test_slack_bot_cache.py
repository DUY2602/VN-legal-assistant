"""TDD tests for short-lived bounded SlackBot reply cache."""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.bot.slack_bot as sb


class _DummyClient:
    def __init__(self) -> None:
        self.updated: list[str] = []

    def chat_postMessage(self, **kwargs):
        if not str(kwargs.get("text") or "").startswith("Đang tìm trong kho tri thức"):
            self.updated.append(kwargs["text"])
        return {"ts": "123.456"}

    def chat_update(self, **kwargs):
        self.updated.append(kwargs["text"])
        return {"ok": True}


def _fake_res(text: str) -> dict:
    return {
        "query": text,
        "gate_decision": {"abstained": False},
        "pack12": [{"vbpl_id": "v1", "so_ky_hieu": "91/2025/QH15", "article_number": "3", "content": "Nội dung."}],
    }


def test_cache_hit_on_normalized_duplicate_query(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []
    monkeypatch.setattr(sb, "extract_doc_article_pairs", lambda _q: [])
    monkeypatch.setattr(sb, "load_policy_sections", lambda **_kw: [])
    monkeypatch.setattr(sb, "handle_query", lambda t: (calls.append(t) or _fake_res(t)))
    c = _DummyClient()

    sb.reply_with_ack(c, "C1", "  Điều 3   91/2025/QH15  ")
    sb.reply_with_ack(c, "C1", "điều 3 91/2025/qh15")

    assert len(calls) == 1
    assert c.updated[0] == c.updated[1]


def test_cache_miss_on_different_query(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []
    monkeypatch.setattr(sb, "extract_doc_article_pairs", lambda _q: [])
    monkeypatch.setattr(sb, "load_policy_sections", lambda **_kw: [])
    monkeypatch.setattr(sb, "handle_query", lambda t: (calls.append(t) or _fake_res(t)))
    c = _DummyClient()

    sb.reply_with_ack(c, "C1", "Điều 3 91/2025/QH15")
    sb.reply_with_ack(c, "C1", "Điều 4 91/2025/QH15")

    assert len(calls) == 2


def test_default_cache_ttl_is_one_hour() -> None:
    assert sb.CACHE_TTL_S == 3600.0
    assert sb.CACHE_MAX_SIZE == 128


def test_cache_skips_abstained_responses(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []

    def fake_abstain(t: str):
        calls.append(t)
        return {"query": t, "gate_decision": {"abstained": True}, "pack12": []}

    monkeypatch.setattr(sb, "handle_query", fake_abstain)
    c = _DummyClient()
    sb.reply_with_ack(c, "C1", "dự án Apollo bí mật")
    sb.reply_with_ack(c, "C1", "dự án Apollo bí mật")
    assert len(calls) == 2


def test_cache_skips_errors(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []

    def boom(t: str):
        calls.append(t)
        raise RuntimeError("boom")

    monkeypatch.setattr(sb, "handle_query", boom)
    c = _DummyClient()
    sb.reply_with_ack(c, "C1", "câu hỏi lỗi")
    sb.reply_with_ack(c, "C1", "câu hỏi lỗi")
    assert len(calls) == 2



def test_cache_expires_after_ttl(monkeypatch) -> None:
    sb.clear_reply_cache()
    monkeypatch.setattr(sb, "CACHE_TTL_S", 0.05)
    calls = []
    monkeypatch.setattr(sb, "extract_doc_article_pairs", lambda _q: [])
    monkeypatch.setattr(sb, "load_policy_sections", lambda **_kw: [])
    monkeypatch.setattr(sb, "handle_query", lambda t: (calls.append(t) or _fake_res(t)))
    c = _DummyClient()

    sb.reply_with_ack(c, "C1", "Điều 3 91/2025/QH15")
    time.sleep(0.08)
    sb.reply_with_ack(c, "C1", "Điều 3 91/2025/QH15")

    assert len(calls) == 2


def test_default_cache_ttl_is_one_hour() -> None:
    assert sb.CACHE_TTL_S == 3600.0
    assert sb.CACHE_MAX_SIZE == 128


def test_cache_skips_abstained_responses(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []

    def fake_abstain(t: str):
        calls.append(t)
        return {"query": t, "gate_decision": {"abstained": True}, "pack12": []}

    monkeypatch.setattr(sb, "handle_query", fake_abstain)
    c = _DummyClient()
    sb.reply_with_ack(c, "C1", "dự án Apollo bí mật")
    sb.reply_with_ack(c, "C1", "dự án Apollo bí mật")
    assert len(calls) == 2


def test_cache_skips_errors(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []

    def boom(t: str):
        calls.append(t)
        raise RuntimeError("boom")

    monkeypatch.setattr(sb, "handle_query", boom)
    c = _DummyClient()
    sb.reply_with_ack(c, "C1", "câu hỏi lỗi")
    sb.reply_with_ack(c, "C1", "câu hỏi lỗi")
    assert len(calls) == 2



def test_cache_invalidates_on_corpus_version_change(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []
    monkeypatch.setattr(sb, "extract_doc_article_pairs", lambda _q: [])
    monkeypatch.setattr(sb, "load_policy_sections", lambda **_kw: [])
    monkeypatch.setattr(sb, "handle_query", lambda t: (calls.append(t) or _fake_res(t)))
    c = _DummyClient()

    monkeypatch.setenv("CORPUS_VERSION", "v1")
    sb.reply_with_ack(c, "C1", "Điều 3 91/2025/QH15")
    monkeypatch.setenv("CORPUS_VERSION", "v2")
    sb.reply_with_ack(c, "C1", "Điều 3 91/2025/QH15")

    assert len(calls) == 2


def test_default_cache_ttl_is_one_hour() -> None:
    assert sb.CACHE_TTL_S == 3600.0
    assert sb.CACHE_MAX_SIZE == 128


def test_cache_skips_abstained_responses(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []

    def fake_abstain(t: str):
        calls.append(t)
        return {"query": t, "gate_decision": {"abstained": True}, "pack12": []}

    monkeypatch.setattr(sb, "handle_query", fake_abstain)
    c = _DummyClient()
    sb.reply_with_ack(c, "C1", "dự án Apollo bí mật")
    sb.reply_with_ack(c, "C1", "dự án Apollo bí mật")
    assert len(calls) == 2


def test_cache_skips_errors(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []

    def boom(t: str):
        calls.append(t)
        raise RuntimeError("boom")

    monkeypatch.setattr(sb, "handle_query", boom)
    c = _DummyClient()
    sb.reply_with_ack(c, "C1", "câu hỏi lỗi")
    sb.reply_with_ack(c, "C1", "câu hỏi lỗi")
    assert len(calls) == 2



def test_cache_isolates_by_scope(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []
    monkeypatch.setattr(sb, "extract_doc_article_pairs", lambda _q: [])
    monkeypatch.setattr(sb, "load_policy_sections", lambda **_kw: [])
    monkeypatch.setattr(sb, "handle_query", lambda t: (calls.append(t) or _fake_res(t)))
    c = _DummyClient()

    sb.reply_with_ack(c, "C1", "Điều 3 91/2025/QH15", scope="public")
    sb.reply_with_ack(c, "C1", "Điều 3 91/2025/QH15", scope="internal")

    assert len(calls) == 2


def test_default_cache_ttl_is_one_hour() -> None:
    assert sb.CACHE_TTL_S == 3600.0
    assert sb.CACHE_MAX_SIZE == 128


def test_cache_skips_abstained_responses(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []

    def fake_abstain(t: str):
        calls.append(t)
        return {"query": t, "gate_decision": {"abstained": True}, "pack12": []}

    monkeypatch.setattr(sb, "handle_query", fake_abstain)
    c = _DummyClient()
    sb.reply_with_ack(c, "C1", "dự án Apollo bí mật")
    sb.reply_with_ack(c, "C1", "dự án Apollo bí mật")
    assert len(calls) == 2


def test_cache_skips_errors(monkeypatch) -> None:
    sb.clear_reply_cache()
    calls = []

    def boom(t: str):
        calls.append(t)
        raise RuntimeError("boom")

    monkeypatch.setattr(sb, "handle_query", boom)
    c = _DummyClient()
    sb.reply_with_ack(c, "C1", "câu hỏi lỗi")
    sb.reply_with_ack(c, "C1", "câu hỏi lỗi")
    assert len(calls) == 2

