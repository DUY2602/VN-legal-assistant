"""TDD tests verifying SlackBot runs ack postMessage and handle_query in parallel."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.bot.slack_bot as sb


class _FakeClient:
    def __init__(self, ack_delay_s: float = 0.2, fail_ack: bool = False) -> None:
        self.ack_delay_s = ack_delay_s
        self.fail_ack = fail_ack
        self.events: list[tuple[str, float]] = []
        self.updated: list[dict] = []
        self.posted: list[dict] = []
        self.ack_done = threading.Event()

    def chat_postMessage(self, **kwargs):
        if str(kwargs.get("text") or "").startswith("Đang tìm trong kho tri thức"):
            self.events.append(("ack_start", time.perf_counter()))
            time.sleep(self.ack_delay_s)
            self.ack_done.set()
            if self.fail_ack:
                raise RuntimeError("slack ack error")
            self.events.append(("ack_end", time.perf_counter()))
            return {"ts": "123.456"}
        self.posted.append(kwargs)
        return {"ts": "999.000"}

    def chat_update(self, **kwargs):
        self.updated.append(kwargs)
        return {"ok": True}


def test_search_starts_before_ack_finishes(monkeypatch) -> None:
    client = _FakeClient(ack_delay_s=0.25)
    search_saw_ack_done: list[bool] = []

    def fake_handle(text: str):
        search_saw_ack_done.append(client.ack_done.is_set())
        return {
            "query": text,
            "gate_decision": {"abstained": False},
            "pack12": [{"vbpl_id": "v1", "so_ky_hieu": "91/2025/QH15", "article_number": "3", "content": "Nội dung."}],
        }

    monkeypatch.setattr(sb, "extract_doc_article_pairs", lambda _q: [])
    monkeypatch.setattr(sb, "load_policy_sections", lambda **_kw: [])
    monkeypatch.setattr(sb, "handle_query", fake_handle)
    sb.reply_with_ack(client, "C123", "Điều 3 91/2025/QH15", "111.222")

    assert search_saw_ack_done == [False]
    assert len(client.updated) == 1
    assert client.updated[0]["ts"] == "123.456"
    assert "91/2025/QH15" in client.updated[0]["text"]


def test_ack_failure_falls_back_to_post_message(monkeypatch) -> None:
    client = _FakeClient(ack_delay_s=0.05, fail_ack=True)
    monkeypatch.setattr(
        sb,
        "handle_query",
        lambda text: {
            "query": text,
            "gate_decision": {"abstained": False},
            "pack12": [{"vbpl_id": "v1", "so_ky_hieu": "91/2025/QH15", "article_number": "3", "content": "Nội dung."}],
        },
    )

    sb.reply_with_ack(client, "C123", "Điều 3 91/2025/QH15", "111.222")

    assert client.updated == []
    assert len(client.posted) == 1
    assert "91/2025/QH15" in client.posted[0]["text"]
