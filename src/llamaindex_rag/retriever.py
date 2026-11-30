import re
from typing import List, Optional, Dict, Any
from llama_index.core.retrievers import BaseRetriever
from llama_index.core.schema import NodeWithScore, QueryBundle
from llama_index.core import VectorStoreIndex
from llama_index.core.vector_stores import ExactMatchFilter, FilterCondition, MetadataFilters
from llama_index.retrievers.bm25 import BM25Retriever

_LEGAL_SIGNAL_RE = re.compile(
    r"(?:"
    r"\b\d+/\d{4}/(?:QH\d+|NĐ-CP|TT-[A-ZĐ]+|NQ-\w+|QĐ-\w+)\b"
    r"|\b(?:luật|bộ\s+luật|nghị\s+định|thông\s+tư|pháp\s+luật|hiến\s+pháp)\b"
    r"|quyền\s+tác\s+giả|sở\s+hữu\s+trí\s+tuệ|sở\s+hữu\s+công\s+nghiệp|chương\s+trình\s+máy\s+tính"
    r"|chữ\s+ký\s+số|chứng\s+thư\s+số|trọng\s+tài\s+thương\s+mại|an\s+ninh\s+mạng|bộ\s+luật\s+dân\s+sự|sáng\s+chế|luật\s+shtt"
    r")",
    re.IGNORECASE,
)

_POLICY_SIGNAL_RE = re.compile(
    r"(?:"
    r"\bPOL-\d+\b"
    r"|chính\s+sách\s+(?:nội\s+bộ|công\s+ty|oss|genai|nghỉ\s+phép)"
    r"|\b(?:nội\s+quy|quy\s+chế|công\s+ty|kỹ\s+sư|nhân\s+viên|legal-oss|sbom|core\s+hours|làm\s+việc\s+linh\s+hoạt|nghỉ\s+phép\s+năm|phép\s+năm|công\s+cụ\s+ai|genai|jira)\b"
    r")",
    re.IGNORECASE,
)


def route_query_domain(query_str: str) -> str:
    """Classify a query into 'legal', 'internal_policy', or 'cross_domain'."""
    has_legal = bool(_LEGAL_SIGNAL_RE.search(query_str))
    has_policy = bool(_POLICY_SIGNAL_RE.search(query_str))
    if has_legal and has_policy:
        return "cross_domain"
    if has_policy:
        return "internal_policy"
    if has_legal:
        return "legal"
    return "cross_domain"


def _canonical_doc_title(doc_title: str) -> str:
    """Normalize a title by stripping trailing doc-number or parenthetical suffixes."""
    cleaned = re.sub(r"\s+số\s+\S+$", "", doc_title.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", cleaned).strip()
    return cleaned.casefold()


def _diversify_by_doc(nodes: List[NodeWithScore], limit: int) -> List[NodeWithScore]:
    """Select highest-scoring chunks with 1 chunk per doc_no on pass 1 before adding duplicates."""
    selected: List[NodeWithScore] = []
    seen_doc_nos = set()
    deferred: List[NodeWithScore] = []
    for item in nodes:
        doc_no = ((item.node.metadata or {}).get("doc_no") or item.node.node_id).casefold()
        if doc_no not in seen_doc_nos:
            seen_doc_nos.add(doc_no)
            selected.append(item)
            if len(selected) >= limit:
                return selected
        else:
            deferred.append(item)
    for item in deferred:
        selected.append(item)
        if len(selected) >= limit:
            break
    return selected


class LegalHybridRetriever(BaseRetriever):
    """
    Retriever kết hợp tìm kiếm ngữ nghĩa Dense (BGE-M3) và từ khóa Sparse (BM25)
    sử dụng thuật toán Reciprocal Rank Fusion (RRF), kèm bộ lọc siêu dữ liệu và định tuyến miền.
    """
    def __init__(
        self,
        vector_index: VectorStoreIndex,
        bm25_retriever: BM25Retriever,
        similarity_top_k: int = 5,
        dense_weight: float = 0.6,
        bm25_weight: float = 0.4,
        rrf_k: int = 60,
        auto_route_domain: bool = True,
    ):
        super().__init__()
        self.vector_index = vector_index
        self.vector_retriever = vector_index.as_retriever(similarity_top_k=similarity_top_k * 3)
        self.bm25_retriever = bm25_retriever
        self.similarity_top_k = similarity_top_k
        self.dense_weight = dense_weight
        self.bm25_weight = bm25_weight
        self.rrf_k = rrf_k
        self.auto_route_domain = auto_route_domain
        self._doc_catalog: Dict[str, tuple[str, str]] = {}
        for node in vector_index.docstore.docs.values():
            meta = node.metadata or {}
            doc_no = str(meta.get("doc_no") or "").strip()
            if doc_no and doc_no not in self._doc_catalog:
                self._doc_catalog[doc_no] = (
                    _canonical_doc_title(str(meta.get("doc_title") or "")),
                    str(meta.get("domain") or "").lower(),
                )

    def _named_doc_candidates(
        self, query_bundle: QueryBundle, domain_filter: Optional[str], limit: int
    ) -> List[NodeWithScore]:
        if self.vector_index is None:
            return []
        q_fold = query_bundle.query_str.casefold()
        matched_doc_nos = [
            doc_no
            for doc_no, (canon_title, doc_domain) in self._doc_catalog.items()
            if (not domain_filter or doc_domain == domain_filter.lower())
            and (
                (len(doc_no) >= 4 and doc_no.casefold() in q_fold)
                or (len(canon_title) >= 8 and canon_title in q_fold)
            )
        ]
        if not matched_doc_nos:
            return []
        filters = MetadataFilters(
            filters=[ExactMatchFilter(key="doc_no", value=d) for d in matched_doc_nos[:5]],
            condition=FilterCondition.OR,
        )
        return self.vector_index.as_retriever(similarity_top_k=limit, filters=filters).retrieve(query_bundle)

    def _dense_candidates(self, query_bundle: QueryBundle, domain_filter: Optional[str], pool_k: int) -> List[NodeWithScore]:
        named = self._named_doc_candidates(query_bundle, domain_filter, max(5, self.similarity_top_k))
        if domain_filter and self.vector_index is not None:
            filters = MetadataFilters(filters=[ExactMatchFilter(key="domain", value=domain_filter)])
            base = self.vector_index.as_retriever(similarity_top_k=pool_k, filters=filters).retrieve(query_bundle)
        elif pool_k != self.similarity_top_k * 3 and self.vector_index is not None:
            base = self.vector_index.as_retriever(similarity_top_k=pool_k).retrieve(query_bundle)
        else:
            base = self.vector_retriever.retrieve(query_bundle)
        by_id = {item.node.node_id: item for item in base}
        for item in named:
            if item.node.node_id not in by_id:
                by_id[item.node.node_id] = item
        return sorted(by_id.values(), key=lambda x: x.score or 0.0, reverse=True)

    def _bm25_candidates(self, query_str: str, pool_k: int) -> List[NodeWithScore]:
        self.bm25_retriever.similarity_top_k = pool_k
        return self.bm25_retriever.retrieve(query_str)

    def _fuse_candidates(
        self,
        dense_nodes: List[NodeWithScore],
        bm25_nodes: List[NodeWithScore],
        query_str: str,
        domain_filter: Optional[str],
        in_force_only: bool,
        doc_type: Optional[str],
        doc_no: Optional[str],
        routed_domain: str,
    ) -> List[NodeWithScore]:
        scores_map: Dict[str, float] = {}
        nodes_map: Dict[str, Any] = {}
        trace_map: Dict[str, Dict[str, Any]] = {}
        q_fold = query_str.casefold()

        for rank, item in enumerate(dense_nodes):
            nid = item.node.node_id
            nodes_map[nid] = item.node
            scores_map[nid] = scores_map.get(nid, 0.0) + self.dense_weight / (self.rrf_k + rank + 1)
            trace_map.setdefault(nid, {})
            trace_map[nid]["dense_score"] = round(item.score, 4) if item.score is not None else None
            trace_map[nid]["dense_rank"] = rank + 1

        for rank, item in enumerate(bm25_nodes):
            nid = item.node.node_id
            nodes_map[nid] = item.node
            scores_map[nid] = scores_map.get(nid, 0.0) + self.bm25_weight / (self.rrf_k + rank + 1)
            trace_map.setdefault(nid, {})
            trace_map[nid]["bm25_score"] = round(item.score, 4) if item.score is not None else None
            trace_map[nid]["bm25_rank"] = rank + 1

        # Metadata-field match boost when the query explicitly cites doc_no or canonical doc_title.
        for nid, node in nodes_map.items():
            meta = node.metadata or {}
            node_doc_no = str(meta.get("doc_no") or "").strip()
            canon_title = _canonical_doc_title(str(meta.get("doc_title") or ""))
            meta_boost = 0.0
            if len(node_doc_no) >= 4 and node_doc_no.casefold() in q_fold:
                meta_boost += 0.015
            if len(canon_title) >= 8 and canon_title in q_fold:
                meta_boost += 0.015
            if meta_boost:
                scores_map[nid] += meta_boost

        fused_results = []
        for nid, score in sorted(scores_map.items(), key=lambda x: x[1], reverse=True):
            node = nodes_map[nid]
            meta = node.metadata or {}

            if domain_filter and meta.get("domain", "").lower() != domain_filter.lower():
                continue
            if in_force_only:
                status = meta.get("status", "").lower()
                if "hết hiệu lực toàn bộ" in status or "bị bãi bỏ" in status:
                    continue
            if doc_type and doc_type.lower() not in meta.get("doc_type", "").lower():
                continue
            if doc_no and doc_no.lower() not in meta.get("doc_no", "").lower():
                continue

            trace = trace_map.get(nid, {})
            if node.metadata is None:
                node.metadata = {}
            node.metadata["_retrieval_trace"] = {
                "dense_score": trace.get("dense_score"),
                "dense_rank": trace.get("dense_rank"),
                "bm25_score": trace.get("bm25_score"),
                "bm25_rank": trace.get("bm25_rank"),
                "rrf_score": round(score, 6),
                "routed_domain": routed_domain,
            }
            fused_results.append(NodeWithScore(node=node, score=score))

        return fused_results

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        domain: Optional[str] = None,
        in_force_only: bool = False,
        doc_type: Optional[str] = None,
        doc_no: Optional[str] = None,
    ) -> List[NodeWithScore]:
        query_str = query_bundle.query_str
        routed_domain = route_query_domain(query_str) if (domain is None and self.auto_route_domain) else (domain or "all")

        # Cross-domain retrieval balances diversified legal and internal_policy slots.
        if routed_domain == "cross_domain":
            bm25_nodes = self._bm25_candidates(query_str, max(self.similarity_top_k * 25, 120))
            pool_k = max(self.similarity_top_k * 10, 50)
            legal_fused = _diversify_by_doc(
                self._fuse_candidates(
                    self._dense_candidates(query_bundle, "legal", pool_k),
                    bm25_nodes,
                    query_str,
                    "legal",
                    in_force_only,
                    doc_type,
                    doc_no,
                    routed_domain,
                ),
                max(3, self.similarity_top_k),
            )
            policy_fused = _diversify_by_doc(
                self._fuse_candidates(
                    self._dense_candidates(query_bundle, "internal_policy", pool_k),
                    bm25_nodes,
                    query_str,
                    "internal_policy",
                    in_force_only,
                    doc_type,
                    doc_no,
                    routed_domain,
                ),
                max(3, self.similarity_top_k),
            )
            per_domain_quota = max(1, self.similarity_top_k // 2)
            selected: List[NodeWithScore] = []
            seen_ids = set()
            for bucket in (legal_fused[:per_domain_quota], policy_fused[:per_domain_quota]):
                for item in bucket:
                    if item.node.node_id not in seen_ids:
                        seen_ids.add(item.node.node_id)
                        selected.append(item)
            remainder = sorted(
                [item for item in (legal_fused + policy_fused) if item.node.node_id not in seen_ids],
                key=lambda x: x.score or 0.0,
                reverse=True,
            )
            for item in remainder:
                if len(selected) >= self.similarity_top_k:
                    break
                seen_ids.add(item.node.node_id)
                selected.append(item)
            return sorted(selected[:self.similarity_top_k], key=lambda x: x.score or 0.0, reverse=True)

        target_domain = None if routed_domain.lower() == "all" else routed_domain
        bm25_nodes = self._bm25_candidates(query_str, max(self.similarity_top_k * 10, 50))
        dense_nodes = self._dense_candidates(query_bundle, target_domain, self.similarity_top_k * 5)
        fused_results = self._fuse_candidates(
            dense_nodes,
            bm25_nodes,
            query_str,
            target_domain,
            in_force_only,
            doc_type,
            doc_no,
            routed_domain,
        )
        return fused_results[:self.similarity_top_k]
