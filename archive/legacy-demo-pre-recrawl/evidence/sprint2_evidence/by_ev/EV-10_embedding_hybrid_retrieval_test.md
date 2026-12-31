# EV-10 (`PB-041`) — Test Embedding Models on Vietnamese Legal Text

- **Task Description (Tracker):** Test embedding models on Vietnamese legal text (alternatives compared)
- **Acceptance Criteria (Tracker):** Recall measured on Vietnamese ground-truth set; result and decision recorded
- **Owner:** Do Duc Duy | **Date:** 29/11/2026
- **Implementation:** `src/llamaindex_rag/embeddings.py`, `src/llamaindex_rag/retriever.py`
- **Raw Benchmark Output:** `reports/sprint2_evidence/ev10_embedding_benchmark.json`
- **Terminal Screenshot:** [ev10_embedding_benchmark_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev10_embedding_benchmark_terminal.png)

## 1. Head-to-Head Embedding Model Comparison (1,619 Vietnamese Legal & Policy Chunks, 16 Queries)
| Model | Context Limit | Recall@1 | Recall@3 | Recall@5 | MRR | Benchmark Time |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`BAAI/bge-m3` (Selected)** | **8,192 tokens** | **100.0%** | **100.0%** | **100.0%** | **1.0000** | 38.51s |
| `intfloat/multilingual-e5-base` | 512 tokens | 100.0% | 100.0% | 100.0% | 1.0000 | 18.48s |
| `vinai/phobert-base-v2` | 256 tokens | 75.0% | 93.75% | 100.0% | 0.8281 | 27.36s |

## 2. Full-Index Retrieval Mode Comparison (All 6,198 Nodes, 16 Queries)
| Retrieval Mode | Recall@1 | Recall@3 | Recall@5 | MRR | Mean Latency |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Dense Only (`BAAI/bge-m3`) | 93.75% | 100.0% | 100.0% | 0.9688 | 242.24 ms |
| Sparse Only (`BM25`) | 100.0% | 100.0% | 100.0% | 1.0000 | 0.57 ms |
| Hybrid (`BGE-M3 + BM25 + RRF`, baseline) | 93.75% | 100.0% | 100.0% | 0.9688 | 214.20 ms |
| **Hybrid (`BGE-M3 + BM25 + RRF + Domain Router & Doc Diversity`, production)** | **100.0%** | **100.0%** | **100.0%** | **1.0000** | **186.93 ms** |

## Decision Recorded
- Selected **`BAAI/bge-m3` + `BM25` + `RRF` with Domain Routing & Document Diversification** because `BAAI/bge-m3` achieves **100% Recall@1 / MRR 1.0** on the focused benchmark (vs `75.0%` Recall@1 for `phobert-base-v2`), supports **8,192-token** long Vietnamese legal articles without truncation (unlike `512`-token `e5-base`), and with metadata/domain routing reaches **100.0% Top-1 Hit, 100.0% Source Coverage, and MRR 1.0** on the full 6,198-node evaluation run (`evaluation_20261129T024241_919496Z.json`).
