import pytest
from src.database.vbpl_hybrid_search import _infer_article_and_span


def test_infer_article_mid_chunk_opening():
    fulltext = (
        "Điều 4. Hiệu lực thi hành\nThông tư này có hiệu lực.\n"
        "Điều 5. Điều khoản chuyển tiếp\n"
        "1. Trường hợp hồ sơ đăng ký được nộp trước ngày Thông tư này có hiệu lực.\n"
        "Điều 6. Tổ chức thi hành\nChánh Văn phòng chịu trách nhiệm."
    )
    chunk = "1. Trường hợp hồ sơ đăng ký được nộp trước ngày Thông tư này có hiệu lực.\nĐiều 6. Tổ chức thi hành\nChánh Văn phòng chịu trách nhiệm."
    art, start, end = _infer_article_and_span(chunk, fulltext)
    assert art == "5"
    assert start == fulltext.find(chunk)
    assert end == start + len(chunk)


def test_infer_article_mid_chunk_effectiveness_heading():
    fulltext = (
        "Điều 3. Các mẫu văn bản\na) Mẫu số 01: Giấy chứng nhận.\n"
        "Điều 4. Hiệu lực thi hành\nThông tư này có hiệu lực thi hành từ ngày 01/07/2026."
    )
    chunk = "a) Mẫu số 01: Giấy chứng nhận.\nĐiều 4. Hiệu lực thi hành\nThông tư này có hiệu lực thi hành từ ngày 01/07/2026."
    cues = ("hiệu lực thi hành", "quy định chuyển tiếp", "điều khoản chuyển tiếp", "có hiệu lực kể từ")
    art, start, end = _infer_article_and_span(chunk, fulltext, cues=cues)
    assert art == "4"
    assert start == fulltext.find("Điều 4. Hiệu lực thi hành")
    assert end == fulltext.find(chunk) + len(chunk)


def test_is_effectiveness_query_and_slack_supersedes():
    from src.database.vbpl_hybrid_search import _is_effectiveness_query
    from src.bot.slack_bot import format_slack_reply

    assert _is_effectiveness_query("Thông tư 08/2023/TT-BVHTTDL còn hiệu lực không?") is True
    assert _is_effectiveness_query("Quyền tác giả gồm những quyền gì?") is False

    res = {
        "gate_decision": {"abstained": False},
        "top5": [{"vbpl_id": "old", "so_ky_hieu": "08/2023/TT-BVHTTDL", "article_number": "4", "content": "Điều 4. Hiệu lực thi hành."}],
        "pack12": [
            {"vbpl_id": "old", "so_ky_hieu": "08/2023/TT-BVHTTDL", "article_number": "4", "content": "Điều 4. Hiệu lực thi hành."},
            {"vbpl_id": "old", "so_ky_hieu": "08/2023/TT-BVHTTDL", "article_number": None, "content": "Phần đầu văn bản."},
            {"vbpl_id": "new", "so_ky_hieu": "08/2026/TT-BVHTTDL", "article_number": "4", "char_start": 4789, "content": "a) Mẫu số 01: Giấy chứng nhận.\nĐiều 4. Hiệu lực thi hành\nThông tư này có hiệu lực từ ngày 01/07/2026."},
            {"vbpl_id": "new", "so_ky_hieu": "08/2026/TT-BVHTTDL", "article_number": "5", "char_start": 5453, "content": "1. Trường hợp hồ sơ..."},
        ],
    }
    reply = format_slack_reply(res, "Thông tư 08/2023/TT-BVHTTDL còn hiệu lực không?")
    assert "08/2026/TT-BVHTTDL" in reply
    assert "hết hiệu lực" in reply.lower() or "thay thế" in reply.lower()
    assert "Điều 4. Hiệu lực thi hành" in reply
    assert "Điều 4" in reply and "Điều 5" in reply


def test_expand_preserves_top5_and_skips_non_effectiveness(monkeypatch):
    from src.database.vbpl_hybrid_search import _expand_neo4j_supersedes_pack12

    monkeypatch.setenv("ENABLE_NEO4J_GRAPH", "1")
    ranked = [{"vbpl_id": f"d{i}", "article_number": str(i)} for i in range(6)]
    out = _expand_neo4j_supersedes_pack12(None, ranked, 12, query_text="Quyền tác giả là gì?")
    assert out == ranked
    assert out[:5] == ranked[:5]
