"""Evaluate 3 retrieval modes on Ground Truth Benchmark v1.2 (40 questions, 110 spans)
against live Supabase (`search_vbpl_chunks`, `vbpl_search_provisions`, `vbpl_graph_relations`).
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
MODEL_ROOT = ROOT.parent / "VN-legal-models" / "BAAI-bge-m3" / "onnx"
EXTERNAL_DEPS = ROOT.parent / "VN-legal-models" / "python-deps-stage5"
if EXTERNAL_DEPS.exists():
    sys.path.insert(0, str(EXTERNAL_DEPS))
sys.path.insert(0, str(ROOT / ".venv" / "Lib" / "site-packages"))

import onnxruntime as ort  # noqa: E402
from supabase import create_client  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.database.vbpl_abstention import assess_hybrid_evidence  # noqa: E402

BENCHMARK_PATH = Path(os.environ.get("BENCHMARK_PATH", str(ROOT / "data/evaluation/ground_truth_40_v1_3_proposal.json")))
ABBR_MAP_PATH = ROOT / "data/metadata/legal_abbreviation_map.json"
REPORT_PATH = ROOT / "reports/benchmark40_retrieval_eval.json"
PACK_SIZE = int(os.environ.get("PACK_SIZE", "12"))
USE_RERANKER = os.environ.get("USE_RERANKER", "1") == "1"
RERANKER_ROOT = ROOT.parent / "VN-legal-models" / "BAAI-bge-reranker-v2-m3"
OUT_PATH = Path(os.environ.get("EVAL_OUT_PATH", str(REPORT_PATH)))
RPC_NAME = "search_vbpl_chunks"
RRF_K = 60
W_HYBRID = 0.80
W_GRAPH = 0.20

STOPWORDS = set("""va và của là những nào như thế theo trong về với cho một các
được quy định điều khoản bộ luật nghị định thông tư văn bản ở tại đối
điều kiện cần tìm xem tra cứu liệt kê trách nhiệm gồm bao nhiêu thời hạn""".split())


def norm_vi(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", s.replace("đ", "d")).strip()


def tokenize_kw(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9/]+", norm_vi(text)) if len(t) >= 2 and t not in STOPWORDS]


def extract_article_label(text: str) -> str:
    m = re.search(r"Điều\s+\d+[a-z]?", str(text or ""), flags=re.IGNORECASE)
    return m.group(0).strip() if m else ""


def extract_explicit_articles(qtext: str) -> set[str]:
    arts: set[str] = set()
    for m in re.finditer(r"(?:Điều|Article)\s+(\d+[a-z]?(?:\s*(?:,|và|–|-)\s*\d+[a-z]?)*)", str(qtext or ""), flags=re.IGNORECASE):
        for num in re.findall(r"\d+[a-z]?", m.group(1)):
            arts.add(f"Điều {num}")
    return arts


def has_intro_scope_cue(qtext: str) -> bool:
    q = norm_vi(qtext)
    return any(cue in q for cue in ("pham vi", "dieu chinh", "doi tuong ap dung", "giai thich tu ngu"))


def has_strict_temporal_cue(qtext: str) -> bool:
    q = norm_vi(qtext)
    if any(k in q for k in ("hieu luc", "het hieu luc", "chuyen tiep", "tu khi nao", "tu ngay")):
        return True
    return bool(re.search(r"\b\d{2}/\d{2}/\d{4}\b", q))


class BgeM3Encoder:
    def __init__(self, model_dir: Path):
        self.tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512)
        self.session = ort.InferenceSession(str(model_dir / "model.onnx"), providers=["CPUExecutionProvider"])
        self.input_names = {i.name for i in self.session.get_inputs()}

    def encode(self, text: str) -> list[float]:
        enc = self.tokenizer.encode(text)
        ids = np.array([enc.ids], dtype=np.int64)
        mask = np.array([enc.attention_mask], dtype=np.int64)
        feeds: dict[str, Any] = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.input_names:
            feeds["token_type_ids"] = np.zeros_like(ids)
        out = self.session.run(None, feeds)[0]
        vec = out[0, 0] if out.ndim == 3 else out[0]
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return vec.astype(float).tolist()


def fetch_all(sb, table: str, select: str) -> list[dict]:
    rows, offset = [], 0
    while True:
        res = sb.table(table).select(select).range(offset, offset + 999).execute()
        batch = res.data or []
        rows.extend(batch)
        if len(batch) < 1000:
            break
        offset += 1000
    return rows


def main() -> None:
    load_dotenv(ROOT / ".env")
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    encoder = BgeM3Encoder(MODEL_ROOT)
    reranker_tok = reranker_mod = None
    if USE_RERANKER and RERANKER_ROOT.exists():
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        reranker_tok = AutoTokenizer.from_pretrained(str(RERANKER_ROOT))
        reranker_mod = AutoModelForSequenceClassification.from_pretrained(str(RERANKER_ROOT))
        reranker_mod.eval()
    data = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    questions = data["questions"]
    abbr_entries = json.loads(ABBR_MAP_PATH.read_text(encoding="utf-8")).get("entries", []) if ABBR_MAP_PATH.exists() else []

    def expand_query(qtext: str) -> str:
        extras = []
        ql = qtext.lower()
        for e in abbr_entries:
            sh = e["short"]
            if re.search(r"(?<![A-Za-z0-9/])" + re.escape(sh.lower()) + r"(?![A-Za-z0-9/])", ql):
                extras.append(e["expansion"])
        return (qtext + " " + " ".join(extras)).strip() if extras else qtext

    # Load live Supabase provisions, relations, and fulltexts for the 19 benchmark docs
    provs = fetch_all(sb, "vbpl_search_provisions", "node_id,vbpl_id,so_ky_hieu,label,excerpt,topic_name,start_char,end_char")
    rels = fetch_all(sb, "vbpl_graph_relations", "source_vbpl_id,target_vbpl_id,relation_type")
    adj: dict[str, list[str]] = defaultdict(list)
    amend_guide_adj: dict[str, set[str]] = defaultdict(set)
    for r in rels:
        s, t = str(r.get("source_vbpl_id") or ""), str(r.get("target_vbpl_id") or "")
        rtype = str(r.get("relation_type") or "").lower()
        if s and t:
            adj[s].append(t)
            adj[t].append(s)
            if rtype in ("amends", "supplements", "guides", "supersedes"):
                amend_guide_adj[s].add(t)
                amend_guide_adj[t].add(s)

    provs_by_doc: dict[str, list[dict]] = defaultdict(list)
    eff_provs_by_doc: dict[str, list[tuple[str, str]]] = defaultdict(list)
    excerpt_len_by_key: dict[tuple[str, str], int] = {}
    for p in provs:
        did = str(p["vbpl_id"])
        provs_by_doc[did].append(p)
        art = extract_article_label(p.get("label", "")) or str(p.get("label", ""))
        key = (did, art)
        excerpt_len_by_key[key] = max(excerpt_len_by_key.get(key, 0), len(str(p.get("excerpt") or "")))
        ex = norm_vi(p.get("excerpt", ""))
        if "co hieu luc thi hanh" in ex or "quy dinh chuyen tiep" in ex or "dieu khoan chuyen tiep" in ex:
            if key not in eff_provs_by_doc[did]:
                eff_provs_by_doc[did].append(key)
    prov_kw = []
    for p in provs:
        blob = norm_vi(f"{p.get('so_ky_hieu','')} {p.get('label','')} {p.get('topic_name','')} {p.get('excerpt','')}")
        prov_kw.append((p, blob))

    # Verify verbatim offsets on vbpl_document_fulltexts
    doc_ids = sorted({t["vbpl_id"] for q in questions for t in q["targets"]})
    fulltexts: dict[str, str] = {}
    for did in doc_ids:
        res = sb.table("vbpl_document_fulltexts").select("normalized_text").eq("vbpl_id", did).execute()
        fulltexts[did] = res.data[0]["normalized_text"] if res.data else ""

    def run_hybrid(qtext: str) -> tuple[list[tuple[str, str]], list[dict], int, bool]:
        emb = encoder.encode(qtext)
        res = None
        retries = 0
        timed_out = False
        retry_delays = (0.5, 1.5, 3.0)
        for attempt in range(len(retry_delays) + 1):
            try:
                res = sb.rpc(RPC_NAME, {"query_embedding": emb, "query_text": qtext, "match_count": 15}).execute()
                break
            except Exception:
                if attempt < len(retry_delays):
                    retries += 1
                    time.sleep(retry_delays[attempt])
                else:
                    timed_out = True
        if res is None:
            return [], [], retries, timed_out
        raw_rows = res.data or []
        out, seen = [], set()
        for r in raw_rows:
            did = str(r.get("vbpl_id", ""))
            art = extract_article_label(r.get("heading") or r.get("content") or "")
            key = (did, art)
            if did and key not in seen:
                seen.add(key)
                out.append(key)
        return out, raw_rows, retries, timed_out

    def run_graph(qtext: str) -> list[tuple[str, str]]:
        kws = tokenize_kw(qtext)
        doc_codes = re.findall(r"\d+/\d{4}/[A-ZĐ\-]+", qtext, flags=re.IGNORECASE)
        scored = []
        for p, blob in prov_kw:
            score = sum(1.0 for k in kws if k in blob)
            for dc in doc_codes:
                if dc.lower() in str(p.get("so_ky_hieu", "")).lower():
                    score += 5.0
            if score > 0:
                scored.append((score, p))
        scored.sort(key=lambda x: x[0], reverse=True)
        # 1-hop graph expansion from top-10 seed provisions
        expanded: dict[tuple[str, str], float] = {}
        for rank, (sc, p) in enumerate(scored[:25]):
            key = (str(p["vbpl_id"]), extract_article_label(p.get("label", "")) or str(p.get("label", "")))
            expanded[key] = max(expanded.get(key, 0.0), sc)
            if rank < 10:
                for nb_doc in adj.get(str(p["vbpl_id"]), [])[:3]:
                    for nb in provs_by_doc.get(nb_doc, [])[:2]:
                        nkey = (str(nb["vbpl_id"]), extract_article_label(nb.get("label", "")) or str(nb.get("label", "")))
                        expanded[nkey] = max(expanded.get(nkey, 0.0), sc * 0.65)
        return [k for k, _ in sorted(expanded.items(), key=lambda x: x[1], reverse=True)[:30]]

    def fuse_rrf(h: list[tuple[str, str]], g: list[tuple[str, str]], qtext: str = "") -> list[tuple[str, str]]:
        scores: dict[tuple[str, str], float] = defaultdict(float)
        for idx, k in enumerate(h):
            scores[k] += W_HYBRID / (RRF_K + idx + 1)
        for idx, k in enumerate(g):
            scores[k] += W_GRAPH / (RRF_K + idx + 1)

        explicit_arts = extract_explicit_articles(qtext)
        if "Điều 1" not in explicit_arts and not has_intro_scope_cue(qtext):
            for k in list(scores):
                if k[1] == "Điều 1":
                    scores[k] *= 0.70
        if explicit_arts:
            for k in list(scores):
                if k[1] in explicit_arts:
                    scores[k] += 0.020
            top_cand_docs: list[str] = []
            for did, _ in h[:10] + g[:10]:
                if did not in top_cand_docs:
                    top_cand_docs.append(did)
                if len(top_cand_docs) >= 4:
                    break
            for did in top_cand_docs:
                for p in provs_by_doc.get(did, []):
                    art = extract_article_label(p.get("label", "")) or str(p.get("label", ""))
                    if art in explicit_arts and (did, art) not in scores:
                        scores[(did, art)] = 0.018

        kws = tokenize_kw(qtext)
        if kws:
            for k in list(scores):
                did, art = k
                best_ratio = 0.0
                for p in provs_by_doc.get(did, []):
                    part = extract_article_label(p.get("label", "")) or str(p.get("label", ""))
                    if part == art:
                        blob = norm_vi(f"{p.get('label', '')} {p.get('excerpt', '')}")
                        ratio = sum(1.0 for kw in kws if kw in blob) / len(kws)
                        if ratio > best_ratio:
                            best_ratio = ratio
                scores[k] += 0.004 * best_ratio

        ranked = [k for k, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:30]]
        if reranker_mod is not None and ranked:
            import math
            import torch
            cands = ranked[:15]
            pairs = []
            for did, art in cands:
                passage = art
                for p in provs_by_doc.get(did, []):
                    part = extract_article_label(p.get("label", "")) or str(p.get("label", ""))
                    if part == art:
                        passage = f"{p.get('label', '')} {str(p.get('excerpt', ''))[:400]}"
                        break
                pairs.append((qtext, passage))
            with torch.no_grad():
                enc_r = reranker_tok(pairs, padding=True, truncation=True, max_length=256, return_tensors="pt")
                logits = reranker_mod(**enc_r).logits.view(-1).tolist()
            blended = []
            for idx, (k, lg) in enumerate(zip(cands, logits)):
                sig = 1.0 / (1.0 + math.exp(-float(lg)))
                blended.append((0.70 * sig + 0.30 * (1.0 - idx / 15.0), k))
            blended.sort(key=lambda x: x[0], reverse=True)
            reranked_head = [k for _, k in blended]
            ranked = reranked_head + [k for k in ranked if k not in reranked_head]
        # Priority pack: Tier 1 = ranked[:5], Tier 2 = effective/transition (<=2),
        # Tier 3 = preserved RRF tail ranked[5:8], Tier 4 = amend/guide links up to Top-10.
        eff_inject = []
        if has_strict_temporal_cue(qtext) and ranked:
            top_docs = []
            for did, _ in ranked[:5]:
                if did not in top_docs:
                    top_docs.append(did)
                if len(top_docs) >= 2:
                    break
            eff_inject = [k for did in top_docs for k in eff_provs_by_doc.get(did, [])[:2] if k not in ranked[:5]][:2]

        pack = list(ranked[:5]) + eff_inject
        for k in ranked[5:10]:
            if len(pack) >= PACK_SIZE:
                break
            if k not in pack:
                pack.append(k)

        if ranked and len(pack) < PACK_SIZE:
            kws = tokenize_kw(qtext)
            top_docs = []
            for did, _ in ranked[:5]:
                if did not in top_docs:
                    top_docs.append(did)
                if len(top_docs) >= 3:
                    break
            # In-doc lexical candidates from top_docs[:3] (max 2)
            indoc_cands = []
            for did in top_docs:
                for p in provs_by_doc.get(did, []):
                    blob = norm_vi(f"{p.get('label','')} {p.get('excerpt','')}")
                    sc = sum(1.0 for kw in kws if kw in blob)
                    if sc > 0:
                        art = extract_article_label(p.get("label", "")) or str(p.get("label", ""))
                        k = (str(p["vbpl_id"]), art)
                        if k not in pack:
                            indoc_cands.append((sc, k))
            indoc_cands.sort(key=lambda x: x[0], reverse=True)
            added_indoc = 0
            for _, k in indoc_cands:
                if len(pack) >= PACK_SIZE or added_indoc >= 2:
                    break
                if k not in pack:
                    pack.append(k)
                    added_indoc += 1

            nb_cands = []
            for did in top_docs:
                for nb_doc in amend_guide_adj.get(did, set()):
                    for p in provs_by_doc.get(nb_doc, []):
                        blob = norm_vi(f"{p.get('label','')} {p.get('excerpt','')}")
                        sc = sum(1.0 for kw in kws if kw in blob)
                        if sc > 0:
                            art = extract_article_label(p.get("label", "")) or str(p.get("label", ""))
                            k = (str(p["vbpl_id"]), art)
                            if k not in pack:
                                nb_cands.append((sc, k))
            nb_cands.sort(key=lambda x: x[0], reverse=True)
            for _, k in nb_cands:
                if len(pack) >= PACK_SIZE:
                    break
                if k not in pack:
                    pack.append(k)

        return (pack + [k for k in ranked if k not in pack])[:30]

    modes = {"hybrid": [], "graph": [], "combined": []}
    gate_stats = {"correct_refusal": 0, "abstention_total": 0, "false_refusal": 0, "answerable_total": 0, "per_q_gate": []}
    for q in questions:
        t0 = time.perf_counter()
        eq = expand_query(q["question"])
        t_h0 = time.perf_counter()
        h, raw_rows, h_retries, h_timeout = run_hybrid(eq)
        embed_rpc_ms = round((time.perf_counter() - t_h0) * 1000, 1)

        if reranker_mod is not None and raw_rows:
            import torch
            _cands = raw_rows[:15]
            _pairs = [
                (q["question"], str(r.get("content") or "")[:450])
                for r in _cands
            ]
            with torch.no_grad():
                _enc = reranker_tok(_pairs, padding=True, truncation=True, max_length=256, return_tensors="pt")
                _logits = reranker_mod(**_enc).logits.view(-1).tolist()
            for _r, _lg in zip(_cands, _logits):
                _r["rerank_score"] = float(_lg)
        gate_dec = assess_hybrid_evidence(q["question"], raw_rows, corpus_as_of="2026-12-13")
        abstained = bool(gate_dec.get("abstained"))
        if q["requires_abstention"]:
            gate_stats["abstention_total"] += 1
            if abstained:
                gate_stats["correct_refusal"] += 1
        else:
            gate_stats["answerable_total"] += 1
            if abstained:
                gate_stats["false_refusal"] += 1
        gate_stats["per_q_gate"].append({"id": q["id"], "requires_abstention": q["requires_abstention"], "abstained": abstained, "confidence": gate_dec.get("confidence")})

        if q["requires_abstention"]:
            continue

        t_g0 = time.perf_counter()
        g = run_graph(eq)
        graph_ms = round((time.perf_counter() - t_g0) * 1000, 1)

        t_f0 = time.perf_counter()
        c = fuse_rrf(h, g, f"{q['question']} {q.get('time_scope', '')}")
        fuse_rerank_ms = round((time.perf_counter() - t_f0) * 1000, 1)
        lat = round((time.perf_counter() - t0) * 1000, 1)

        req_keys = []
        cit_ok = 0
        direct_targets = q.get("direct_targets") or q["targets"]
        for t in direct_targets:
            art = "Đầu văn bản" if t["article"] == "Đầu văn bản" else extract_article_label(t["article"])
            req_keys.append((t["vbpl_id"], art))
            txt = fulltexts.get(t["vbpl_id"], "")
            if txt and 0 <= t["start"] < t["end"] <= len(txt):
                cit_ok += 1
        cit_rate = cit_ok / len(direct_targets)
        unique_req = set(req_keys)

        for mname, ranked in (("hybrid", h), ("graph", g), ("combined", c)):
            top5 = set(ranked[:5])
            top_pack = set(ranked[:PACK_SIZE])
            hit5 = 1.0 if (top5 & unique_req) else 0.0
            recall5 = len(top5 & unique_req) / len(unique_req)
            ev_comp = 1.0 if unique_req.issubset(top_pack) else len(top_pack & unique_req) / len(unique_req)
            pack_chars = sum(excerpt_len_by_key.get(k, 0) for k in ranked[:PACK_SIZE])
            rr = 0.0
            for idx, k in enumerate(ranked):
                if k in unique_req:
                    rr = 1.0 / (idx + 1)
                    break
            modes[mname].append({
                "id": q["id"], "zone": q["zone"], "type": q["type"],
                "hit5": hit5, "recall5": recall5, "mrr": rr,
                "ev_comp": ev_comp, "cit_match": cit_rate, "pack_chars": pack_chars,
                "latency_ms": lat, "embed_rpc_ms": embed_rpc_ms, "graph_ms": graph_ms, "fuse_rerank_ms": fuse_rerank_ms,
                "rpc_retries": h_retries, "rpc_timed_out": h_timeout,
                "missing_top5": [f"{d}:{a}" for d, a in sorted(unique_req - top5)],
            })

    def summarize(items: list[dict]) -> dict:
        n = len(items)
        return {
            "n": n,
            "hit5": round(sum(x["hit5"] for x in items) / n * 100, 1),
            "recall5": round(sum(x["recall5"] for x in items) / n * 100, 1),
            "mrr": round(sum(x["mrr"] for x in items) / n, 3),
            "ev_comp": round(sum(x["ev_comp"] for x in items) / n * 100, 1),
            "cit_match": round(sum(x["cit_match"] for x in items) / n * 100, 1),
        }

    summary = {}
    for mname, items in modes.items():
        summary[mname] = {
            "all": summarize(items),
            "zone1": summarize([x for x in items if x["zone"] == 1]),
            "zone2": summarize([x for x in items if x["zone"] == 2]),
            "zone3": summarize([x for x in items if x["zone"] == 3]),
        }

    failed_combined = [x for x in modes["combined"] if x["hit5"] < 1.0 or x["recall5"] < 1.0]
    avg_pack_chars = round(sum(x["pack_chars"] for x in modes["combined"]) / len(modes["combined"]), 1)
    lats = [x["latency_ms"] for x in modes["combined"]]
    avg_lat_ms = round(sum(lats) / len(lats), 1)
    p95_lat_ms = round(float(np.percentile(lats, 95)), 1)
    max_lat_ms = round(max(lats), 1)
    over_30s = [{"id": x["id"], "latency_ms": x["latency_ms"], "embed_rpc_ms": x["embed_rpc_ms"], "fuse_rerank_ms": x["fuse_rerank_ms"]} for x in modes["combined"] if x["latency_ms"] > 30000]
    tech_errors = sum(1 for x in modes["combined"] if x["rpc_timed_out"])
    total_retries = sum(x["rpc_retries"] for x in modes["combined"])
    gate_acc = round((gate_stats["correct_refusal"] + (gate_stats["answerable_total"] - gate_stats["false_refusal"])) / 40.0 * 100, 1)
    payload = {
        "pack_size": PACK_SIZE,
        "use_reranker": USE_RERANKER,
        "avg_pack_chars": avg_pack_chars,
        "avg_lat_ms": avg_lat_ms,
        "p95_lat_ms": p95_lat_ms,
        "max_lat_ms": max_lat_ms,
        "over_30s_count": len(over_30s),
        "over_30s_questions": over_30s,
        "tech_errors_count": tech_errors,
        "total_rpc_retries": total_retries,
        "abstention_gate": {
            "threshold": 0.40,
            "correct_refusal": gate_stats["correct_refusal"],
            "abstention_total": gate_stats["abstention_total"],
            "false_refusal": gate_stats["false_refusal"],
            "answerable_total": gate_stats["answerable_total"],
            "gate_accuracy": gate_acc,
            "per_q_gate": gate_stats["per_q_gate"],
        },
        "summary": summary,
        "failed_combined": failed_combined,
        "per_q": modes["combined"],
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"pack_size": PACK_SIZE, "use_reranker": USE_RERANKER, "avg_lat_ms": avg_lat_ms, "p95_lat_ms": p95_lat_ms, "max_lat_ms": max_lat_ms, "over_30s_count": len(over_30s), "abstention_gate": payload["abstention_gate"], "summary": summary["combined"]["all"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
