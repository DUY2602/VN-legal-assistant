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
