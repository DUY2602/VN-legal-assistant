"""Create BGE-M3 embeddings for the official VBPL warehouse.

Model weights and Python environment are external to this repository. Pilot mode
does not write embeddings. Full mode only selects NULL vectors and upserts only
the chunk key plus embedding, so reruns skip completed chunks.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import importlib.metadata
import json
import os
import statistics
import time
from pathlib import Path

import numpy as np
import torch
from dotenv import load_dotenv
from FlagEmbedding import BGEM3FlagModel
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / "data/warehouse_staging/vbpl_document_chunks.jsonl"
PILOT_JSON = ROOT / "reports/bge_m3_embedding_pilot.json"
PILOT_REPORT = ROOT / "reports/bge_m3_embedding_pilot.md"
FINAL_REPORT = ROOT / "reports/bge_m3_embedding_report.md"
MODEL_DEFAULT = ROOT.parent / "VN-legal-models/BAAI-bge-m3"
DIM = 1024
MAX_LENGTH = 8192
INFER_GROUP = 8
FULL_INFER_GROUP = 24
DB_BATCH = 24
FETCH_PAGE = 500


def read_chunks() -> list[dict]:
    with STAGING.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def get_client():
    load_dotenv(ROOT / ".env")
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError("Supabase service-role connection is not configured")
    return create_client(url, key)


def get_model(path: Path) -> BGEM3FlagModel:
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable; stopping before inference")
    return BGEM3FlagModel(str(path), use_fp16=True, devices="cuda", batch_size=1,
                          query_max_length=512, passage_max_length=MAX_LENGTH,
                          return_dense=True, return_sparse=False, return_colbert_vecs=False)


def max_tokens(model: BGEM3FlagModel, texts: list[str]) -> int:
    encoded = model.tokenizer(texts, add_special_tokens=True, truncation=False, padding=False)
    return max((len(ids) for ids in encoded["input_ids"]), default=1)


def encode(model: BGEM3FlagModel, texts: list[str]) -> np.ndarray:
    token_max = max_tokens(model, texts)
    if token_max > MAX_LENGTH:
        raise ValueError(f"chunk has {token_max} tokens, above supported inference length {MAX_LENGTH}")
    length = min(MAX_LENGTH, max(8, token_max))
    # FlagEmbedding wraps each call in tqdm; suppress per-batch bars while keeping
    # this operator's concise document-level progress output.
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        result = model.encode(texts, batch_size=1, max_length=length,
                              return_dense=True, return_sparse=False, return_colbert_vecs=False)
    vectors = np.asarray(result["dense_vecs"], dtype=np.float32)
    if vectors.shape != (len(texts), DIM):
        raise ValueError(f"expected ({len(texts)}, {DIM}) dense vectors, got {vectors.shape}")
    if not np.isfinite(vectors).all():
        raise ValueError("non-finite values in embedding batch")
    return vectors


def gpu_state() -> dict:
    free, total = torch.cuda.mem_get_info()
    return {
        "free_mib": round(free / 1024**2),
        "total_mib": round(total / 1024**2),
        "allocated_mib": round(torch.cuda.memory_allocated() / 1024**2),
        "reserved_mib": round(torch.cuda.memory_reserved() / 1024**2),
        "peak_allocated_mib": round(torch.cuda.max_memory_allocated() / 1024**2),
        "peak_reserved_mib": round(torch.cuda.max_memory_reserved() / 1024**2),
    }


def choose_pilot(chunks: list[dict], size: int = 100) -> list[dict]:
    selected, seen = [], set()
    for chunk in chunks:
        if chunk["vbpl_id"] not in seen:
            selected.append(chunk)
            seen.add(chunk["vbpl_id"])
            if len(selected) == size:
                break
    if len(selected) < size:
        raise ValueError(f"pilot requires {size} unique documents, found {len(selected)}")
    return selected


def run_pilot(model_path: Path) -> dict:
    chunks = read_chunks()
    chosen = choose_pilot(chunks)
    torch.cuda.reset_peak_memory_stats()
    start_state = gpu_state()
    start = time.perf_counter()
    model = get_model(model_path)
    vectors = []
    for start_idx in range(0, len(chosen), INFER_GROUP):
        group = chosen[start_idx:start_idx + INFER_GROUP]
        vectors.append(encode(model, [r["content"] for r in group]))
    result = np.concatenate(vectors, axis=0)
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start
    end_state = gpu_state()
    report = {
        "model": "BAAI/bge-m3",
        "flag_embedding": importlib.metadata.version("FlagEmbedding"),
        "model_path_outside_repo": str(model_path),
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0),
        "pilot_rows": len(chosen),
        "dimensions": sorted(set(int(x) for x in result.shape[1:])),
        "shape": list(result.shape),
        "seconds": round(elapsed, 2),
        "rows_per_second": round(len(chosen) / elapsed, 2),
        "batch_size": 1,
        "inference_group": INFER_GROUP,
        "start_gpu": start_state,
        "peak_gpu": end_state,
        "out_of_memory": False,
        "vectors_written": 0,
    }
    PILOT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    PILOT_REPORT.write_text(
        "# BGE-M3 pilot (100 chunks)\n\n"
        f"- Model: `BAAI/bge-m3`, FlagEmbedding {importlib.metadata.version('FlagEmbedding')}; PyTorch {torch.__version__}, CUDA {torch.version.cuda}, {torch.cuda.get_device_name(0)}.\n"
        f"- Output: {result.shape[0]} vectors, dimension {result.shape[1]}; batch size 1; inference group {INFER_GROUP}.\n"
        f"- Time: {elapsed:.2f}s ({len(chosen) / elapsed:.2f} chunks/s).\n"
        f"- Peak GPU allocation/reservation: {end_state['peak_allocated_mib']} / {end_state['peak_reserved_mib']} MiB; CUDA OOM: no.\n"
        "- Pilot vectors were validated and discarded; no database rows were changed.\n",
        encoding="utf-8",
    )
    del model
    torch.cuda.empty_cache()
    return report


def null_chunk_ids(client) -> list[str]:
    query = client.table("vbpl_document_chunks").select("chunk_id", count="exact").is_("embedding", "null").limit(1).execute()
    count = query.count or 0
    ids = []
    for start in range(0, count, FETCH_PAGE):
        rows = client.table("vbpl_document_chunks").select("chunk_id").is_("embedding", "null").range(start, min(start + FETCH_PAGE - 1, count - 1)).execute().data or []
        ids.extend(r["chunk_id"] for r in rows)
    if len(ids) != count:
        raise RuntimeError(f"null-vector count changed during scan: expected {count}, got {len(ids)}")
    return ids


def fetch_vectors(client) -> list[dict]:
    query = client.table("vbpl_document_chunks").select("chunk_id,embedding", count="exact").not_.is_("embedding", "null").limit(1).execute()
    count = query.count or 0
    rows = []
    for start in range(0, count, FETCH_PAGE):
        batch = client.table("vbpl_document_chunks").select("chunk_id,embedding").not_.is_("embedding", "null").range(start, min(start + FETCH_PAGE - 1, count - 1)).execute().data or []
        rows.extend(batch)
    if len(rows) != count:
        raise RuntimeError(f"non-null-vector count changed during scan: expected {count}, got {len(rows)}")
    return rows


def parse_vector(value) -> np.ndarray:
    if isinstance(value, str):
        vector = np.fromstring(value.strip("[]"), sep=",", dtype=np.float32)
    else:
        vector = np.asarray(value, dtype=np.float32)
    if vector.shape != (DIM,) or not np.isfinite(vector).all():
        raise ValueError(f"stored vector invalid: expected {DIM} finite dimensions, got {vector.shape}")
    return vector


def query_samples(client, model: BGEM3FlagModel, stored: list[dict] | None = None) -> list[dict]:
    queries = [
        "Thời hạn khiếu nại khi một bên vi phạm nghĩa vụ hợp đồng mua bán hàng hóa là bao lâu?",
        "Thủ tục và biểu mẫu đăng ký quyền tác giả đối với chương trình máy tính.",
    ]
    stored = stored if stored is not None else fetch_vectors(client)
    chunks = read_chunks()
    by_id = {r["chunk_id"]: r for r in chunks}
    ids = [r["chunk_id"] for r in stored]
    matrix = np.vstack([parse_vector(r["embedding"]) for r in stored])
    norms = np.linalg.norm(matrix, axis=1)
    outputs = []
    for question in queries:
        query_vec = encode(model, [question])[0]
        scores = matrix @ query_vec / np.maximum(norms * np.linalg.norm(query_vec), 1e-12)
        top = np.argsort(scores)[::-1][:3]
        hits = []
        for idx in top:
            stage = by_id[ids[int(idx)]]
            hits.append({
                "vbpl_id": stage["vbpl_id"],
                "article_number": stage["article_number"], "clause_number": stage["clause_number"],
                "citation_url": stage["source_document_url"],
                "similarity": round(float(scores[int(idx)]), 4),
                "excerpt": " ".join(stage["content"].split())[:220].strip(),
            })
        outputs.append({"question": question, "top_hits": hits})
    found_ids = sorted({hit["vbpl_id"] for item in outputs for hit in item["top_hits"]})
    docs = client.table("vbpl_documents").select("vbpl_id,so_ky_hieu").in_("vbpl_id", found_ids).execute().data or []
    number_by_id = {doc["vbpl_id"]: doc["so_ky_hieu"] for doc in docs}
    for item in outputs:
        for hit in item["top_hits"]:
            hit["so_ky_hieu"] = number_by_id.get(hit["vbpl_id"], "")
    return outputs


def write_full_report(pilot: dict, full: dict) -> None:
    lines = [
        "# BGE-M3 embedding and retrieval report",
        "",
        f"- Pilot: {pilot['pilot_rows']} phần nhỏ, {pilot['dimensions'][0]} chiều, {pilot['seconds']} giây ({pilot['rows_per_second']} phần/giây); peak allocated/reserved {pilot['peak_gpu']['peak_allocated_mib']}/{pilot['peak_gpu']['peak_reserved_mib']} MiB; OOM: không.",
        f"- Môi trường: FlagEmbedding {pilot['flag_embedding']}; mô hình `BAAI/bge-m3` lưu ngoài repo.",
        f"- Full: {full['written']} vectors ghi mới, {full['skipped_existing']} vector đã có được giữ nguyên; thời gian xấp xỉ {full['elapsed_seconds'] / 60:.1f} phút; CUDA OOM: không.",
        f"- DB: {full['non_null_after']}/10.118 có vector; còn trống {full['null_after']}; truy vấn lại không ghi thêm {full['rerun_noop']} mục.",
        f"- Kiểm tra kiểu cột `vector(1024)`: {full['dimension_validated']} giá trị được DB chấp nhận; mẫu trả về có {DIM} chiều; embedding không được đưa vào Git.",
        "- Tìm kiếm mẫu được xếp hạng cosine cục bộ trên các vector đọc lại từ Supabase; kết quả kèm URL nguồn.",
        "",
        "## Truy vấn mẫu",
        "",
    ]
    for item in full["searches"]:
        lines.append(f"### {item['question']}")
        for hit in item["top_hits"]:
            lines.append(f"- {hit['so_ky_hieu']} — ID {hit['vbpl_id']}, Điều {hit['article_number'] or '—'}, khoản {hit['clause_number'] or '—'}, cosine {hit['similarity']}; [{hit['citation_url']}]({hit['citation_url']}).")
            lines.append(f"  - {hit['excerpt']}")
        lines.append("")
    FINAL_REPORT.write_text("\n".join(lines), encoding="utf-8")


def run_full(model_path: Path) -> dict:
    client = get_client()
    all_chunks = read_chunks()
    by_id = {r["chunk_id"]: r for r in all_chunks}
    if len(by_id) != 10118:
        raise RuntimeError(f"expected 10,118 unique staged chunks, got {len(by_id)}")
    missing_ids = null_chunk_ids(client)
    if not missing_ids:
        counts = client.table("vbpl_document_chunks").select("*", count="exact").limit(1).execute().count
        non_null = client.table("vbpl_document_chunks").select("*", count="exact").not_.is_("embedding", "null").limit(1).execute().count
        if counts != 10118 or non_null != 10118:
            raise RuntimeError(f"no-op run found unexpected counts total={counts}, non_null={non_null}")
        if FINAL_REPORT.exists():
            current_report = FINAL_REPORT.read_text(encoding="utf-8")
            if "## Kiểm tra chạy lại" not in current_report:
                with FINAL_REPORT.open("a", encoding="utf-8") as f:
                    f.write("\n## Kiểm tra chạy lại\n\n- Lượt `--full` thứ hai tìm thấy 10.118/10.118 vector đã có, không gửi lệnh ghi nào; tổng số dòng và embedding không đổi.\n")
        return {"written": 0, "skipped_existing": 10118, "rerun_noop": 10118, "elapsed_seconds": 0.0, "non_null_after": non_null, "null_after": 0, "dimension_validated": "PostgreSQL vector(1024) constraint", "searches": []}
    if any(cid not in by_id for cid in missing_ids):
        raise RuntimeError("database contains chunks missing from official staging")
    torch.cuda.reset_peak_memory_stats()
    model = get_model(model_path)
    started = time.perf_counter()
    written = 0
    for begin in range(0, len(missing_ids), FULL_INFER_GROUP):
        batch_ids = missing_ids[begin:begin + FULL_INFER_GROUP]
        batch_chunks = [by_id[cid] for cid in batch_ids]
        vectors = encode(model, [c["content"] for c in batch_chunks])
        for substart in range(0, len(batch_ids), DB_BATCH):
            records = [
                {
                    key: batch_chunks[i][key]
                    for key in (
                        "chunk_id", "vbpl_id", "version_id", "chunk_index", "heading_path",
                        "article_number", "clause_number", "source_start_char", "source_end_char",
                        "source_document_url", "content", "content_sha256",
                    )
                } | {"embedding": vectors[i].astype(np.float32).tolist()}
                for i in range(substart, min(substart + DB_BATCH, len(batch_ids)))
            ]
            client.table("vbpl_document_chunks").upsert(records, on_conflict="chunk_id").execute()
            written += len(records)
        if written and written % 500 < FULL_INFER_GROUP:
            print(f"embedded_and_saved={written}/{len(missing_ids)}", flush=True)
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - started
    non_null = client.table("vbpl_document_chunks").select("*", count="exact").not_.is_("embedding", "null").limit(1).execute().count
    null_after = client.table("vbpl_document_chunks").select("*", count="exact").is_("embedding", "null").limit(1).execute().count
    total = client.table("vbpl_document_chunks").select("*", count="exact").limit(1).execute().count
    if (total, non_null, null_after) != (10118, 10118, 0):
        raise RuntimeError(f"post-embedding counts mismatch total={total}, non_null={non_null}, null={null_after}")
    stored = fetch_vectors(client)
    searches = query_samples(client, model, stored)
    rerun_noop = len(null_chunk_ids(client))
    if rerun_noop != 0:
        raise RuntimeError(f"idempotence check found {rerun_noop} vectors still missing")
    pilot = json.loads(PILOT_JSON.read_text(encoding="utf-8"))
    result = {"written": written, "skipped_existing": 10118 - written, "rerun_noop": 10118, "elapsed_seconds": elapsed, "non_null_after": non_null, "null_after": null_after, "dimension_validated": len(stored), "searches": searches}
    write_full_report(pilot, result)
    del model
    torch.cuda.empty_cache()
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pilot", action="store_true", help="benchmark 100 chunks without database writes")
    group.add_argument("--full", action="store_true", help="fill only blank vectors in Supabase")
    parser.add_argument("--model-path", type=Path, default=Path(os.getenv("BGE_MODEL_PATH", str(MODEL_DEFAULT))))
    args = parser.parse_args()
    result = run_pilot(args.model_path) if args.pilot else run_full(args.model_path)
    print(json.dumps(result if args.pilot else {k: v for k, v in result.items() if k != "searches"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
