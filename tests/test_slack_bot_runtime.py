"""TDD tests for SlackBot real runtime path (no query_text arg) and startup log."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.bot.slack_bot import _truncate_sentences, format_slack_reply, get_startup_info


def _sample_eff_result() -> dict:
    return {
        "query": "Thông tư 08/2023/TT-BVHTTDL còn hiệu lực không?",
        "gate_decision": {"abstained": False},
        "pack12": [
            {
                "vbpl_id": "old-1",
                "so_ky_hieu": "08/2023/TT-BVHTTDL",
                "article_number": "4",
                "content": "Điều 4. Hiệu lực thi hành cũ.",
                "char_start": None,
            },
            {
                "vbpl_id": "old-1",
                "so_ky_hieu": "08/2023/TT-BVHTTDL",
                "article_number": None,
                "content": "Phần đầu văn bản cũ.",
                "char_start": None,
            },
            {
                "vbpl_id": "new-1",
                "so_ky_hieu": "08/2026/TT-BVHTTDL",
                "article_number": "4",
                "content": "a) Mẫu số 01.\nĐiều 4. Hiệu lực thi hành. 1. Thông tư này có hiệu lực từ ngày ký.",
                "char_start": 4789,
            },
            {
                "vbpl_id": "new-1",
                "so_ky_hieu": "08/2026/TT-BVHTTDL",
                "article_number": "5",
                "content": "1. Trường hợp hồ sơ đăng ký đã nộp trước ngày có hiệu lực...",
                "char_start": 5453,
            },
        ],
    }


def test_format_slack_reply_uses_res_query_when_query_text_omitted() -> None:
    res = _sample_eff_result()
    reply = format_slack_reply(res)
    assert "hết hiệu lực" in reply or "thay thế" in reply
    assert "08/2026/TT-BVHTTDL" in reply
    assert "Điều 4. Hiệu lực thi hành." in reply
    assert "a) Mẫu số 01." not in reply
    assert "4. " in reply
    assert "Điều 5" in reply


def test_get_startup_info_has_no_secrets() -> None:
    info = get_startup_info()
    assert "cwd" in info
    assert "branch" in info
    assert "commit" in info
    assert "enable_neo4j_graph" in info
    safe_info = {k: v for k, v in info.items() if k != "max_tokens"}
    joined = str(safe_info).upper()
    assert "TOKEN" not in joined
    assert "PASSWORD" not in joined
    assert "SERVICE_ROLE" not in joined
    assert info["enable_neo4j_graph"] == os.getenv("ENABLE_NEO4J_GRAPH", "1")


def test_truncate_sentences_strips_dangling_clause_number() -> None:
    text = (
        "Điều 4. Hiệu lực thi hành 1. Thông tư này có hiệu lực thi hành kể từ ngày 15 tháng 7 năm 2023. "
        "2. Thông tư này thay thế các quy định trước đây không còn phù hợp."
    )
    out = _truncate_sentences(text, 100)
    assert out.endswith("năm 2023.")
    assert not out.endswith("2.")

