"""Measure per-stage latency for a single warm VBPL live search query."""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.database.vbpl_hybrid_search as hs
from src.bot.slack_bot import format_slack_reply, handle_query

Q = "Doanh nghiệp phần mềm cần tuân thủ những quy định nào về bảo vệ dữ liệu cá nhân của người dùng?"


def main() -> None:
    timings: dict[str, float] = {}

    orig_rerank = hs._rerank_candidates if hasattr(hs, "_rerank_candidates") else None
    t_warm0 = time.perf_counter()
    handle_query("quyền tác giả", top_k=5)
    timings["warmup_ms"] = round((time.perf_counter() - t_warm0) * 1000, 1)

    # Measure reranker time by monkeypatching torch module call
    import torch
    tok, mod = hs._get_reranker()
    rerank_ms = [0.0]
    if mod is not None:
        orig_fwd = mod.forward

        def timed_fwd(*args, **kwargs):
            ts = time.perf_counter()
            out = orig_fwd(*args, **kwargs)
            rerank_ms[0] += (time.perf_counter() - ts) * 1000
            return out

        mod.forward = timed_fwd

    t0 = time.perf_counter()
    res = handle_query(Q)
    total_ms = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    reply = format_slack_reply(res)
    fmt_ms = (time.perf_counter() - t1) * 1000

    timings["total_search_ms"] = round(total_ms, 1)
    timings["rerank_forward_ms"] = round(rerank_ms[0], 1)
    timings["non_rerank_ms"] = round(total_ms - rerank_ms[0], 1)
    timings["format_ms"] = round(fmt_ms, 1)
    top3 = [(x.get("so_ky_hieu"), x.get("article_number")) for x in (res.get("pack12") or [])[:3]]
    print("TIMINGS:", timings)
    print("TOP3:", top3)
    print("REPLY_LEN:", len(reply))


if __name__ == "__main__":
    main()
