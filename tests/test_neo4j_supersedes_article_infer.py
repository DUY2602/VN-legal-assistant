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
