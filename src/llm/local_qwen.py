"""Wrapper for local Qwen3-4B Q4_K_M GGUF (llama.cpp b5300 CUDA or llama-cpp-python) with safe fallback."""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

MODEL_PATH = Path(__file__).resolve().parents[3] / "VN-legal-models" / "Qwen3-4B-Q4_K_M.gguf"
LLAMA_SERVER_BIN = Path(__file__).resolve().parents[3] / "VN-legal-models" / "llama-cpp" / "llama-server.exe"
MAX_ALLOWED_TOKENS = 380

DEFAULT_CONFIG: dict[str, Any] = {
    "enable_thinking": False,
    "max_tokens": MAX_ALLOWED_TOKENS,
    "n_ctx": int(os.getenv("QWEN_N_CTX", "2048")),
    "n_gpu_layers": int(os.getenv("QWEN_N_GPU_LAYERS", "24")),
    "temperature": 0.0,
    "timeout_s": float(os.getenv("QWEN_TIMEOUT_S", "120")),
}

_THINK_RE = re.compile(r"<think>.*?</think>", flags=re.S | re.I)
_CITATION_RE = re.compile(r"(?:\[E\d+\]|điều\s+\d+[a-z]?|\d{1,4}/\d{4}/[A-ZĐ0-9-]+)", flags=re.I)

_SERVER_LOCK = threading.Lock()
_SERVER_PROC: subprocess.Popen[bytes] | None = None
_SERVER_PORT = int(os.getenv("QWEN_SERVER_PORT", "18089"))


_LEGAL_REF_PREV_RE = re.compile(r"\b(?:điều|khoản|mục|điểm|chương|phần|số)\s*$", flags=re.I)


def _split_inline_numbered_sections(text: str) -> str:
    """Split inline numbered headings onto new paragraphs before Nguồn:, avoiding legal refs/decimals/years."""
    src = str(text or "")
    m_src = re.search(r"(?:^|\n)\s*\*?Nguồn:?\*?", src)
    body, tail = (src[: m_src.start()], src[m_src.start():]) if m_src else (src, "")

    def _repl(match: re.Match[str]) -> str:
        prefix = body[: match.start()].rstrip(" \t")
        if _LEGAL_REF_PREV_RE.search(prefix):
            return match.group(0)
        return f"\n\n{match.group(1)}"

    body = re.sub(
        r"(?<=[.)!?\]])[ \t]+(\*{0,2}\d{1,2}\.[ \t]+(?=[A-ZÀ-ỸĐ]))",
        _repl,
        body,
    )
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body + tail


def strip_thinking(text: str) -> str:
    """Remove <think> blocks, leading labels (Answer/Trả lời/Căn cứ trực tiếp), and leaked repeats."""
    cleaned = _THINK_RE.sub("", str(text or ""))
    idx = cleaned.lower().find("<think>")
    if idx != -1:
        cleaned = cleaned[:idx]
    cleaned = re.sub(
        r"^(?:\s*(?:Answer|Câu trả lời|Trả lời|Căn cứ trực tiếp)\s*:\s*)+",
        "",
        cleaned.lstrip(),
        flags=re.I,
    )
    for marker in (
        "Câu hỏi:",
        "Trả lời:",
        "Answer:",
        "Question:",
        "Căn cứ trực tiếp:",
        "Căn cứ gián tiếp:",
        "Căn cứ không có:",
        "Lời giải thích:",
        "Trích dẫn:",
        "Có thể bạn quan tâm:",
        "Okay, let's see",
        "Let's break this down",
        "First, I need to",
        "Wait, E",
    ):
        m_idx = cleaned.find(marker)
        if m_idx != -1:
            cleaned = cleaned[:m_idx]
    m_think_line = re.search(r"(?im)^(?:Okay,\s*let's|Let's see|First,\s*I need to|Wait,\s*E\d+)", cleaned)
    if m_think_line:
        cleaned = cleaned[: m_think_line.start()]
    cleaned = re.sub(r"(?<!\n)\s+•\s+", "\n• ", cleaned)
    cleaned = _split_inline_numbered_sections(cleaned)
    cleaned = re.sub(r"^\s*(?:\d+\.\s*)?\*?(?:MỞ ĐẦU|THÂN BÀI|KẾT LUẬN)\*?\s*:?\s*$", "", cleaned, flags=re.M | re.I)
    cleaned = re.sub(r"\*?\s*(?:Tiêu đề ngắn|Nhãn ý chính)\s*:?\s*\*?\s*", "", cleaned, flags=re.I)
    cleaned = cleaned.replace("\ufffd", "")
    cleaned = cleaned.replace("TUÂN THỤ", "TUÂN THỦ")
    cleaned = cleaned.replace("Bộ luật hiện hành", "Pháp luật hiện hành")
    cleaned = re.sub(r"\[(?!E\d+\])|(?<!\[E\d)(?<!\[E\d\d)\]", "", cleaned)
    cleaned = re.sub(r"^#{1,4}\s*(.+)$", r"*\1*", cleaned, flags=re.M)
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"*\1*", cleaned)
    cleaned = re.sub(r"^\s*[-*_]{3,}\s*$", "", cleaned, flags=re.M)
    cleaned = re.sub(r"([:.;!?])\s+-\s+", r"\1\n- ", cleaned)
    cleaned = re.sub(r"^\s*-\s+", "• ", cleaned, flags=re.M)
    raw_lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    raw_clean: list[str] = []
    for ln in raw_lines:
        if not ln:
            continue
        if ln.startswith("*") and ln.count("*") % 2 == 1:
            ln = ln + "*"
        raw_clean.append(ln)
    # Step 1: drop *N. ...* headings without an immediately following "• " bullet
    with_body: list[str] = []
    for i, ln in enumerate(raw_clean):
        if re.match(r"^\*\d+\.\s+.+\*$", ln):
            has_body = (i + 1 < len(raw_clean)) and raw_clean[i + 1].startswith("• ")
            if not has_body:
                continue
        with_body.append(ln)
    # Step 2: deduplicate by normalized text
    seen_norm: set[str] = set()
    deduped: list[str] = []
    for ln in with_body:
        norm = re.sub(r"\W+", " ", ln.lower()).strip()
        if norm in seen_norm:
            continue
        seen_norm.add(norm)
        deduped.append(ln)
    # Step 3: renumber headings sequentially 1, 2, 3...
    lines: list[str] = []
    group_num = 0
    for ln in deduped:
        m_grp = re.match(r"^\*\d+\.\s*(.+?)\*$", ln)
        if m_grp:
            group_num += 1
            ln = f"*{group_num}. {m_grp.group(1).strip()}*"
        lines.append(ln)
    out = "\n".join(lines).strip()
    out = re.sub(r"\n+(\*\d+\.)", r"\n\n\1", out)
    out = re.sub(r"\n+(\*Nguồn:\*)", r"\n\n\1", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    if out and out[-1] not in ".!?:":
        parts = out.splitlines()
        if re.match(r"^\*\d+\.", parts[-1].strip()):
            parts.pop()
        out = "\n".join(parts).strip()
        if out and out[-1] not in ".!?:":
            matches = list(re.finditer(r"(?<!\d)[.!?](?=\s|$)", out))
            if matches:
                out = out[: matches[-1].end()].strip()
    out = re.sub(r"\n+\*\d+\.\s*\*?\s*$", "", out).strip()
    parts = out.split("\n\n", 1)
    if len(parts) == 2 and parts[1].lstrip().startswith("*1."):
        parts[0] = re.sub(r"\s*\*\d+\..*$", "", parts[0]).strip()
        out = f"{parts[0]}\n\n{parts[1]}"
    return out


def expand_evidence_tags(text: str, ev_map: dict[str, dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Expand valid [E#] tags into (Điều X, doc_code), drop unknown [E#], and return deduplicated used items."""
    used_items: list[dict[str, Any]] = []
    seen_tags: set[str] = set()

    def _repl(match: re.Match[str]) -> str:
        num = next(g for g in match.groups() if g is not None)
        tag = f"E{num}"
        item = ev_map.get(tag)
        if not item:
            return ""
        sym = str(item.get("so_ky_hieu") or "").strip()
        art = str(item.get("article_number") or "").strip()
        art_label = f"Điều {art}" if art and art.lower() not in ("đầu văn bản", "0", "none") else "Đầu văn bản"
        if tag not in seen_tags:
            seen_tags.add(tag)
            used_items.append(item)
        return f"({art_label}, {sym})" if sym else f"({art_label})"

    expanded = re.sub(r"\[E(\d+)\]|\(E(\d+)\)|\bE(\d+)\b", _repl, str(text or ""))
    expanded = re.sub(r"[ \t]{2,}", " ", expanded).strip()
    return expanded, used_items


def extract_body_citations(body_text: str) -> list[tuple[str, str]]:
    """Return unique (doc_code, article_num) pairs, supporting grouped 'Điều 4, 13, ...'."""
    pattern = r"Điều\s+(\d+(?:\s*,\s*\d+)*)\s*,\s*([0-9]+/[0-9]{4}/[A-ZĐa-zđ0-9\-]+)"
    seen: set[tuple[str, str]] = set()
    results: list[tuple[str, str]] = []
    for articles_str, doc_code in re.findall(pattern, str(body_text or "")):
        for art in re.findall(r"\d+", articles_str):
            key = (doc_code.strip().lower(), art.strip())
            if key not in seen:
                seen.add(key)
                results.append((doc_code.strip(), art.strip()))
    return results


def has_required_citation(text: str, evidences: list[str] | None = None) -> bool:
    """Return True if the synthesized answer contains at least one legal citation or [E#] tag."""
    if not text:
        return False
    return bool(_CITATION_RE.search(text) or re.search(r"\[E\d+\]|\(E\d+\)", text))


def build_prompt(question: str, evidences: list[str], enable_thinking: bool = False) -> str:
    """Build a strictly grounded Vietnamese legal prompt matching clean grouped Slack layout."""
    ev_block = "\n".join(evidences)
    think_flag = "" if enable_thinking else "/no_think\n"
    return (
        f"{think_flag}"
        "Bạn là trợ lý pháp lý công nghệ trên Slack. Chỉ dựa trên bằng chứng dưới đây, không suy diễn thời hạn ngoài bằng chứng.\n"
        "CẤM: KHÔNG in 'MỞ ĐẦU', 'THÂN BÀI', 'KẾT LUẬN', 'Lời giải thích:', 'Nhãn ý chính', 'Tiêu đề ngắn'. "
        "KHÔNG dùng `**` hay `###` hay code block. Chỉ dùng `*in đậm*` (luôn đóng dấu `*` cùng dòng).\n"
        "Bố cục:\n"
        "1-2 câu mở đầu trả lời thẳng câu hỏi (không ngoặc kép, KHÔNG liệt kê trước tên các mục 1., 2., 3.).\n"
        "Chia 2-3 nhóm tự đặt tên BÁM SÁT CÂU HỎI, đánh số tăng dần: *1. ...*, *2. ...* (chèn 1 dòng trống trước mỗi nhóm).\n"
        "Dưới mỗi nhóm: tối đa 2 bullet mỗi nhóm, gộp các quyền/nghĩa vụ cùng 1 điều luật vào chung 1 dòng ngắn (• *Hành động ngắn 2-5 từ:* ...).\n"
        "Ghi nhãn nguồn tương ứng [E1], [E2]... cuối mỗi bullet thay vì tự gõ số hiệu.\n"
        "Mỗi điều luật chỉ dẫn 1 lần ở đúng mục tương ứng, mỗi bullet 1 câu ngắn.\n"
        "Nếu thiếu quy định cho một ý, ghi rõ: 'Ngữ cảnh hiện chưa nêu chi tiết về ý còn thiếu.'\n\n"
        f"Bằng chứng:\n{ev_block}\n\n"
        f"Câu hỏi: {question}\n"
        "Trả lời:"
    )


def _wait_server_ready(port: int, timeout_s: float = 60.0) -> bool:
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def ensure_server_started(
    model_path: Path | None = None,
    n_ctx: int | None = None,
    n_gpu_layers: int | None = None,
) -> str | None:
    """Start llama-server once at startup (singleton) and return its base URL, or None if unavailable."""
    env_url = os.getenv("QWEN_SERVER_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")

    global _SERVER_PROC
    mp = model_path or MODEL_PATH
    if not mp.exists() or not LLAMA_SERVER_BIN.exists():
        return None

    with _SERVER_LOCK:
        if _SERVER_PROC is not None and _SERVER_PROC.poll() is None:
            return f"http://127.0.0.1:{_SERVER_PORT}"
        ctx = n_ctx or DEFAULT_CONFIG["n_ctx"]
        ngl = DEFAULT_CONFIG["n_gpu_layers"] if n_gpu_layers is None else n_gpu_layers
        _SERVER_PROC = subprocess.Popen(
            [
                str(LLAMA_SERVER_BIN),
                "-m", str(mp),
                "-c", str(ctx),
                "-ngl", str(ngl),
                "--port", str(_SERVER_PORT),
                "--host", "127.0.0.1",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if _wait_server_ready(_SERVER_PORT):
            return f"http://127.0.0.1:{_SERVER_PORT}"
        try:
            _SERVER_PROC.terminate()
        except Exception:
            pass
        _SERVER_PROC = None
        return None


def _call_llama_server(prompt: str, max_tokens: int, timeout_s: float) -> str:
    base_url = ensure_server_started()
    if not base_url:
        raise RuntimeError("llama-server unavailable")
    payload = {
        "prompt": prompt,
        "n_predict": max_tokens,
        "temperature": 0.0,
        "repeat_penalty": 1.1,
        "stream": False,
        "stop": ["\nCâu hỏi:", "\nTrả lời:", "\nAnswer:", "\nQuestion:"],
    }
    req = urllib.request.Request(
        f"{base_url}/completion",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    prompt_tok = int(data.get("tokens_evaluated", 0))
    gen_tok = int(data.get("tokens_predicted", 0))
    truncated = bool(data.get("truncated") or data.get("stop_type") == "limit")
    print(
        f"[LocalQwen] prompt_tokens={prompt_tok} gen_tokens={gen_tok} truncated={truncated} stop_type={data.get('stop_type')}",
        flush=True,
    )
    return str(data.get("content") or "")


def synthesize_answer(
    question: str,
    evidences: list[str],
    *,
    abstained: bool = False,
    enable_thinking: bool = False,
    max_tokens: int = MAX_ALLOWED_TOKENS,
    timeout_s: float | None = None,
    caller: Callable[[str, int], str] | None = None,
) -> dict[str, Any]:
    """Synthesize a grounded, cited answer (<= 120 tokens, thinking stripped) or fail safely."""
    if abstained or not evidences:
        return {
            "skipped": True,
            "used_fallback": True,
            "text": "",
            "reason": "abstention_gate_triggered" if abstained else "no_evidences",
        }

    capped_tokens = max(1, min(int(max_tokens), MAX_ALLOWED_TOKENS))
    prompt = build_prompt(question, evidences, enable_thinking=enable_thinking)
    eff_timeout = DEFAULT_CONFIG["timeout_s"] if timeout_s is None else timeout_s

    attempt_prompts = [
        prompt,
        prompt + "\nLƯU Ý BẮT BUỘC: Câu trả lời trước thiếu trích dẫn pháp lý. Hãy viết lại và ghi rõ '(Điều X, số hiệu)' ngay sau mỗi ý chính.",
    ]
    retries = 0
    last_reason = "Missing required legal citation"

    for idx, cur_prompt in enumerate(attempt_prompts):
        retries = idx
        t0 = time.perf_counter()
        try:
            raw = caller(cur_prompt, capped_tokens) if caller is not None else _call_llama_server(cur_prompt, capped_tokens, eff_timeout)
        except Exception as exc:
            dt_ms = round((time.perf_counter() - t0) * 1000, 1)
            print(f"[LocalQwen] attempt={idx + 1} error_ms={dt_ms} reason={exc}", flush=True)
            return {"skipped": False, "used_fallback": True, "text": "", "reason": f"LLM error: {exc}", "retries": retries}

        dt_ms = round((time.perf_counter() - t0) * 1000, 1)
        cleaned = strip_thinking(raw)
        if not cleaned:
            last_reason = "Empty LLM output after stripping thinking"
            print(f"[LocalQwen] attempt={idx + 1} ms={dt_ms} rejected={last_reason}", flush=True)
            continue
        if has_required_citation(cleaned, evidences) or has_required_citation(raw, evidences):
            print(f"[LocalQwen] attempt={idx + 1} ms={dt_ms} accepted=True retries={retries}", flush=True)
            return {"skipped": False, "used_fallback": False, "text": cleaned, "reason": None, "retries": retries}
        last_reason = "Missing required legal citation"
        print(f"[LocalQwen] attempt={idx + 1} ms={dt_ms} rejected={last_reason} raw_preview={raw[:160]!r}", flush=True)

    return {"skipped": False, "used_fallback": True, "text": "", "reason": last_reason, "retries": retries}


def generate_with_fallback(
    question: str,
    evidences: list[str],
    fallback_text: str,
    model_path: Path | None = None,
    enable_thinking: bool = False,
    max_tokens: int = MAX_ALLOWED_TOKENS,
    n_ctx: int = 1024,
) -> dict[str, Any]:
    """Generate a grounded answer with Qwen3-4B GGUF, or fall back to evidence listing on error."""
    mp = model_path or MODEL_PATH
    if not mp.exists():
        return {"used_fallback": True, "text": fallback_text, "reason": f"Missing model file: {mp}"}
    res = synthesize_answer(
        question=question,
        evidences=evidences,
        abstained=False,
        enable_thinking=enable_thinking,
        max_tokens=max_tokens,
    )
    if res["used_fallback"]:
        return {"used_fallback": True, "text": fallback_text, "reason": res["reason"]}
    return {"used_fallback": False, "text": res["text"], "reason": None}
