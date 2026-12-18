"""SlackBot Assistant connected to the shared VBPL live hybrid search + reranker + abstention gate."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.live_search_api import run_live_search  # noqa: E402

_MENTION_RE = re.compile(r"<@[A-Z0-9]+>\s*")


def handle_query(query_text: str, top_k: int = 12) -> dict[str, Any]:
    """Run the shared live search pipeline (Pack-12, reranker, abstention gate)."""
    cleaned = _MENTION_RE.sub("", query_text or "").strip()
    if not cleaned:
        return {
            "abstained": True,
            "status": "insufficient_basis",
            "reason_codes": ["empty_query"],
            "message": "Vui lòng nhập câu hỏi pháp lý cần tra cứu.",
            "top5": [],
            "pack12": [],
        }
    return run_live_search(cleaned, top_k=top_k)


def format_slack_reply(res: dict[str, Any]) -> str:
    """Format search result or abstention gate decision cleanly for end users."""
    gate = res.get("gate_decision") if isinstance(res.get("gate_decision"), dict) else res
    if gate.get("abstained"):
        return (
            "Chưa đủ căn cứ trong kho tri thức hiện tại để trả lời câu hỏi này. "
            "Bạn vui lòng thu hẹp phạm vi hoặc bổ sung thêm thông tin, văn bản cần tra cứu."
        )

    pack = res.get("pack12") or res.get("top5") or []
    lines = ["Tìm thấy các căn cứ pháp lý liên quan:"]
    for i, item in enumerate(pack[:3], 1):
        sym = item.get("so_ky_hieu") or ""
        art = item.get("article_number") or "Đầu văn bản"
        vid = item.get("vbpl_id") or ""
        s_ch = item.get("source_start_char")
        e_ch = item.get("source_end_char")
        link = (
            f" (<http://localhost:5173/source.html?id={vid}&start={s_ch}&end={e_ch}|Mở bản lưu>)"
            if vid and s_ch is not None and e_ch is not None
            else ""
        )
        excerpt = re.sub(r"\s+", " ", str(item.get("content") or "")).strip()[:160]
        lines.append(f"{i}. *{sym} · Điều {art}*{link}\n   _{excerpt}..._")
    return "\n".join(lines)


def create_app() -> App:
    app = App(token=os.environ["SLACK_BOT_TOKEN"])

    @app.event("app_mention")
    def on_mention(event: dict[str, Any], say: Any) -> None:
        res = handle_query(event.get("text", ""))
        say(format_slack_reply(res), thread_ts=event.get("thread_ts") or event.get("ts"))

    @app.event("message")
    def on_dm(event: dict[str, Any], say: Any) -> None:
        if event.get("channel_type") != "im" or event.get("bot_id"):
            return
        res = handle_query(event.get("text", ""))
        say(format_slack_reply(res))

    return app


def main() -> None:
    app = create_app()
    handler = SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    handler.start()


if __name__ == "__main__":
    main()
