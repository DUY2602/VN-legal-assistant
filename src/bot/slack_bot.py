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


_ART_RE = re.compile(r"\b(?:điều|dieu|article)\s+(\d+[a-z]?)\b", re.I)
_SYM_RE = re.compile(r"\b(\d{1,4}/\d{4}/[A-ZĐ0-9-]+)\b", re.I)


def handle_query(query_text: str, top_k: int = 12) -> dict[str, Any]:
    """Run the shared live search pipeline (Pack-12, reranker, abstention gate)."""
    cleaned = _MENTION_RE.sub("", query_text or "").strip()
    if not cleaned:
        return {
            "query": "",
            "abstained": True,
            "status": "insufficient_basis",
            "reason_codes": ["empty_query"],
            "message": "Vui lòng nhập câu hỏi pháp lý cần tra cứu.",
            "top5": [],
            "pack12": [],
        }
    res = run_live_search(cleaned, top_k=top_k)
    res["query"] = cleaned
    return res


def _format_source_line(item: dict[str, Any]) -> str:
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
    return f"Nguồn: *{sym} · Điều {art}*{link}"


def format_slack_reply(res: dict[str, Any], query_text: str | None = None) -> str:
    """Format search result or abstention gate decision cleanly for end users."""
    gate = res.get("gate_decision") if isinstance(res.get("gate_decision"), dict) else res
    if gate.get("abstained"):
        return (
            "Chưa đủ căn cứ trong kho tri thức hiện tại để trả lời câu hỏi này. "
            "Bạn vui lòng thu hẹp phạm vi hoặc bổ sung thêm thông tin, văn bản cần tra cứu."
        )

    q = query_text if query_text is not None else str(res.get("query") or "")
    pack = res.get("pack12") or res.get("top5") or []
    art_m = _ART_RE.search(q)
    sym_m = _SYM_RE.search(q)

    if art_m and pack:
        req_art = art_m.group(1).lower()
        req_sym = sym_m.group(1).lower() if sym_m else None
        matched = next(
            (
                it for it in pack
                if str(it.get("article_number") or "").lower() == req_art
                and (not req_sym or req_sym in str(it.get("so_ky_hieu") or "").lower())
            ),
            None,
        )
        if matched:
            sym = matched.get("so_ky_hieu") or ""
            art = matched.get("article_number") or ""
            body = re.sub(r"\s+", " ", str(matched.get("content") or "")).strip()[:600]
            return f"Theo *Điều {art} {sym}*:\n\n{body}\n\n{_format_source_line(matched)}"

    blocks = []
    for i, item in enumerate(pack[:3], 1):
        body = re.sub(r"\s+", " ", str(item.get("content") or "")).strip()[:200]
        blocks.append(f"{i}. {body}\n   {_format_source_line(item)}")
    return "\n\n".join(blocks) if blocks else "Không tìm thấy căn cứ phù hợp."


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
