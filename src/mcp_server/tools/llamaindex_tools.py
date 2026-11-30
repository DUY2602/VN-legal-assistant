from typing import Optional, Dict, Any
from pathlib import Path
from src.llamaindex_rag.indexer import LegalIndexer
from src.llamaindex_rag.retriever import LegalHybridRetriever
from src.llamaindex_rag.query_engine import LegalQueryEngine

_indexer = None
_query_engine = None
_hybrid_retriever = None

def get_engine():
    global _indexer, _query_engine, _hybrid_retriever
    if _query_engine is None:
        _indexer = LegalIndexer()
        vector_index, bm25_retriever = _indexer.load_or_build(force_rebuild=False)
        _hybrid_retriever = LegalHybridRetriever(
            vector_index=vector_index,
            bm25_retriever=bm25_retriever,
            similarity_top_k=5
        )
        _query_engine = LegalQueryEngine(retriever=_hybrid_retriever)
    return _query_engine, _hybrid_retriever

def register_llamaindex_tools(mcp):
    """Đăng ký các Tools LlamaIndex RAG vào MCP Server."""

    @mcp.tool()
    def query_legal_assistant(
        question: str,
        domain: Optional[str] = None,
        in_force_only: bool = True,
        doc_type: Optional[str] = None,
        doc_no: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Tra cứu và giải đáp pháp lý/chính sách thông minh bằng LlamaIndex Hybrid RAG (BGE-M3 + BM25 + Gemini).
        Hỗ trợ lọc domain: 'legal' (Luật VN), 'internal_policy' (Chính sách nội bộ), hoặc None/all (cả hai).
        """
        engine, _ = get_engine()
        res = engine.query(
            query_str=question,
            domain=domain,
            in_force_only=in_force_only,
            doc_type=doc_type,
            doc_no=doc_no
        )
        return {
            "status": "success",
            "question": question,
            "answer": res["answer"],
            "citations": res["citations"],
            "num_sources": len(res["citations"])
        }

    @mcp.tool()
    def search_legal_provisions(
        keyword: str,
        domain: Optional[str] = None,
        top_k: int = 5,
        in_force_only: bool = True,
        doc_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Tìm kiếm các điều khoản pháp luật hoặc chính sách nội bộ liên quan trực tiếp đến từ khóa
        (sử dụng tìm kiếm kết hợp ngữ nghĩa và từ khóa chính xác BM25).
        domain: 'legal', 'internal_policy', hoặc None (cả hai).
        """
        from llama_index.core.schema import QueryBundle
        _, retriever = get_engine()
        retriever.similarity_top_k = top_k
        nodes = retriever._retrieve(
            QueryBundle(query_str=keyword),
            domain=domain,
            in_force_only=in_force_only,
            doc_type=doc_type
        )
        return {
            "status": "success",
            "keyword": keyword,
            "count": len(nodes),
            "results": [
                {
                    "score": round(n.score, 4),
                    "doc_no": n.node.metadata.get("doc_no"),
                    "doc_title": n.node.metadata.get("doc_title"),
                    "article": n.node.metadata.get("article_number"),
                    "article_title": n.node.metadata.get("article_title"),
                    "status": n.node.metadata.get("status"),
                    "snippet": n.node.text[:400] + "..."
                }
                for n in nodes
            ]
        }

    @mcp.tool()
    def verify_license_compliance(
        license_name: str,
        usage_context: str = "commercial_saas"
    ) -> Dict[str, Any]:
        """
        Thẩm định tính tương thích và tuân thủ của Giấy phép Phần mềm Mã nguồn Mở (OSS)
        dựa trên Chính sách POL-43 (Software License Classification Matrix) của công ty.
        - license_name: Tên giấy phép (vd: MIT, Apache-2.0, BSD, GPL-3.0, LGPL-2.1, AGPL-3.0).
        - usage_context: Ngữ cảnh sử dụng ('commercial_saas', 'client_app', 'internal_tool', 'dynamic_link', 'static_link').
        """
        lic = license_name.strip().upper()
        
        # 1. Nhóm Permissive (Whitelist)
        permissive = ["MIT", "APACHE", "APACHE-2.0", "APACHE 2.0", "BSD", "BSD-2-CLAUSE", "BSD-3-CLAUSE", "ISC", "UNLICENSE", "CC0"]
        if any(p in lic for p in permissive):
            return {
                "status": "success",
                "license": license_name,
                "verdict": "PERMITTED (ĐƯỢC PHÉP SỬ DỤNG TỰ DO)",
                "category": "Permissive (Whitelist)",
                "risk_level": "LOW",
                "rules": [
                    "Được phép tích hợp vào cả SaaS Cloud lẫn ứng dụng thương mại đóng mã nguồn.",
                    "Bắt buộc giữ nguyên toàn bộ Copyright Notice và toàn văn giấy phép trong file LICENSE/NOTICES."
                ],
                "citation": "POL-43 (Điều 2 - Nhóm Giấy phép Cho phép Tự do)"
            }
            
        # 2. Nhóm Strong Copyleft / Bị cấm (Blacklist)
        blacklist = ["GPL", "AGPL", "SSPL", "BUSL", "CC-BY-NC", "NON-COMMERCIAL"]
        # Phân biệt LGPL với GPL
        if any(b in lic for b in blacklist) and "LGPL" not in lic:
            return {
                "status": "success",
                "license": license_name,
                "verdict": "PROHIBITED (CẤM TUYỆT ĐỐI)",
                "category": "Strong Copyleft / Commercial Restriction (Blacklist)",
                "risk_level": "CRITICAL",
                "rules": [
                    "Nghiêm cấm sao chép hoặc liên kết vào bất kỳ sản phẩm thương mại nào của Katalon.",
                    "Nguy cơ lây nhiễm bản quyền (Copyleft Contamination), có thể buộc công ty phải công khai toàn bộ mã nguồn độc quyền."
                ],
                "citation": "POL-43 (Điều 4 - Nhóm Giấy phép Lây nhiễm và Cấm Tuyệt đối)"
            }
            
        # 3. Nhóm Weak Copyleft (Review Required)
        weak_copyleft = ["LGPL", "MPL", "EPL", "CDDL"]
        if any(w in lic for w in weak_copyleft):
            can_use = "dynamic" in usage_context.lower() or "client" in usage_context.lower()
            return {
                "status": "success",
                "license": license_name,
                "verdict": "REVIEW_REQUIRED (BẮT BUỘC THẨM ĐỊNH PHÁP LÝ)",
                "category": "Weak Copyleft",
                "risk_level": "MEDIUM",
                "rules": [
                    "Chỉ được phép sử dụng dưới hình thức Liên kết Động (Dynamic Linking). Tuyệt đối cấm liên kết tĩnh (Static Linking).",
                    "Không được sửa đổi mã nguồn của thư viện nếu không có kế hoạch công khai phần sửa đổi đó.",
                    "Bắt buộc tạo ticket Jira phê duyệt trên dự án LEGAL-OSS trước khi merge code."
                ],
                "citation": "POL-43 (Điều 3 - Nhóm Giấy phép Có Điều kiện Giới hạn)"
            }

        # 4. Giấy phép không xác định rõ
        return {
            "status": "success",
            "license": license_name,
            "verdict": "UNKNOWN_LICENSE (CHƯA XÁC ĐỊNH - CẦN PHÒNG PHÁP CHẾ TRA CỨU)",
            "category": "Unclassified",
            "risk_level": "HIGH",
            "rules": [
                "Giấy phép không nằm trong danh mục phổ biến, cần gửi hợp đồng/license text cho Phòng Pháp chế thẩm định thủ công."
            ],
            "citation": "POL-42 & POL-43"
        }
