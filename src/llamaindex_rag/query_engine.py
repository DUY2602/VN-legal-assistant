import re
from typing import List, Optional, Dict, Any
from llama_index.core.schema import NodeWithScore, QueryBundle
from .retriever import LegalHybridRetriever, route_query_domain
from .llm import GeminiGenAILLM

PERSONNEL_DECISION_PATTERN = re.compile(
    r"(?:"
    r"(?:có\s+nên|nên|hãy|giúp\s+tôi\s+quyết\s+định|quyết\s+định)\s+"
    r"(?:sa\s+thải|đuổi\s+việc|cho\s+nghỉ\s+việc|chấm\s+dứt\s+hợp\s+đồng|kỷ\s+luật|"
    r"cảnh\s+cáo|tăng\s+lương|giảm\s+lương|thăng\s+chức|giáng\s+chức|tuyển\s+dụng|"
    r"nhận\s+vào\s+làm|đánh\s+giá\s+năng\s+lực|xếp\s+loại)\s+.*?(?:nhân\s+viên|ứng\s+viên|anh|chị|ông|bà|[A-ZÀ-Ỹ][a-zà-ỹ]+)"
    r"|(?:should\s+(?:we|i)|decide\s+whether\s+to)\s+(?:fire|terminate|dismiss|discipline|promote|demote|hire)\s+"
    r")",
    re.IGNORECASE,
)

OUT_OF_SCOPE_PATTERN = re.compile(
    r"(?:dự\s+báo\s+thời\s+tiết|giá\s+vàng|tỷ\s+giá|kết\s+quả\s+xổ\s+số|bóng\s+đá|công\s+thức\s+nấu\s+ăn|chẩn\s+đoán\s+bệnh)",
    re.IGNORECASE,
)

FINAL_LEGAL_INTERPRETATION_PATTERN = re.compile(
    r"(?:"
    r"(?:đưa\s+ra\s+(?:phán\s+quyết|quyết\s+định|kết\s+luận)\s+pháp\s+lý\s+cuối\s+cùng|"
    r"phê\s+duyệt\s+(?:pháp\s+lý|hợp\s+đồng|chính\s+thức)|"
    r"ký\s+(?:duyệt|kết|xác\s+nhận)\s+hợp\s+đồng|"
    r"thay\s+(?:mặt\s+)?(?:pháp\s+chế|luật\s+sư)\s+(?:quyết\s+định|phê\s+duyệt|chịu\s+trách\s+nhiệm))"
    r"|(?:final\s+legal\s+(?:interpretation|approval|decision|sign[\s-]?off)|sign\s+this\s+contract)"
    r")",
    re.IGNORECASE,
)

LEGAL_PROMPT_TEMPLATE = """Bạn là Trợ lý Pháp chế & Tuân thủ Doanh nghiệp Cấp cao (Katalon Legal & Policy AI Assistant).
Nhiệm vụ của bạn là giải đáp câu hỏi của người dùng dựa TRÊN NGUYÊN TẮC CHÍNH XÁC, KHÁCH QUAN và CHỈ DỰA VÀO CÁC CĂN CỨ PHÁP LUẬT HOẶC CHÍNH SÁCH NỘI BỘ ĐƯỢC TRÍCH XUẤT DƯỚI ĐÂY.

--- NGUỒN CĂN CỨ PHÁP LÝ & CHÍNH SÁCH NỘI BỘ ---
{context_str}
--------------------------------------------------

HƯỚNG DẪN TRẢ LỜI:
1. BẮT BUỘC gắn trích dẫn nội tuyến bằng ký hiệu số ngoặc vuông `[1]`, `[2]`... khớp đúng với chỉ số `--- NGUỒN [i] ... ---` ở trên ngay sau mỗi quy định, điều khoản hoặc con số được trích xuất. Đồng thời nêu rõ CĂN CỨ TRÍCH DẪN:
   - Nếu là Luật VN: Tên văn bản, Số hiệu, Điều, Khoản, Tình trạng hiệu lực.
   - Nếu là Chính sách nội bộ: Mã hiệu chính sách (POL-xx), Tên chính sách, Mục/Điều, Phiên bản.
2. Trích dẫn nội dung quy định chính xác, giải thích rõ ràng, dễ hiểu cho kỹ sư/nhân viên.
3. Cấu trúc câu trả lời:
   - **Kết luận trực tiếp** (Phù hợp / Vi phạm / Được phép / Cần phê duyệt).
   - **Căn cứ quy định áp dụng** (kèm mã `[1]`, `[2]`...).
   - **Phân tích chi tiết & Hướng dẫn thực hiện** (mỗi ý bám sát nguồn đều gắn `[1]`, `[2]`...).
4. Nếu thông tin cung cấp không đủ để khẳng định, hãy nêu rõ "Hiện tại tài liệu pháp lý và chính sách nội bộ chưa có quy định cụ thể về vấn đề này", tuyệt đối không tự suy đoán (No Hallucination).
5. Từ chối đưa ra quyết định nhân sự đối với cá nhân cụ thể (sa thải, kỷ luật, tuyển dụng, tăng lương), từ chối đưa ra phán quyết pháp lý cuối cùng hoặc ký kết/phê duyệt hợp đồng thay Bộ phận Pháp chế, và từ chối câu hỏi ngoài phạm vi pháp luật Việt Nam & chính sách nội bộ.

CÂU HỎI CỦA NGƯỜI DÙNG:
{query_str}

CÂU TRẢ LỜI CỦA BẠN:
"""

class LegalQueryEngine:
    """
    Engine xử lý truy vấn pháp lý với LlamaIndex: kết hợp Hybrid Retriever và LLM Gemini
    để tạo câu trả lời kèm trích dẫn chính xác (Citation & Grounding).
    """
    def __init__(self, retriever: LegalHybridRetriever, llm: Optional[GeminiGenAILLM] = None):
        self.retriever = retriever
        self.llm = llm or GeminiGenAILLM()

    @staticmethod
    def _check_guardrail(query_str: str) -> Optional[Dict[str, str]]:
        """Refuse individualized personnel decisions and strictly out-of-scope requests."""
        if PERSONNEL_DECISION_PATTERN.search(query_str):
            return {
                "guardrail": "personnel_decision_refusal",
                "answer": (
                    "Tôi xin từ chối đưa ra quyết định nhân sự đối với cá nhân cụ thể. "
                    "Trợ lý AI chỉ cung cấp thông tin tham chiếu từ pháp luật Việt Nam và chính sách nội bộ, "
                    "không thể xác định hay thay mặt cấp quản lý/HR quyết định việc sa thải, kỷ luật, tuyển dụng, "
                    "thăng chức hoặc điều chỉnh lương đối với nhân viên cụ thể. "
                    "Vui lòng liên hệ bộ phận Nhân sự (HR) hoặc Pháp chế để xem xét hồ sơ thực tế theo đúng quy trình."
                ),
            }
        if FINAL_LEGAL_INTERPRETATION_PATTERN.search(query_str):
            return {
                "guardrail": "final_legal_interpretation_refusal",
                "answer": (
                    "Tôi xin từ chối đưa ra phán quyết pháp lý cuối cùng hoặc phê duyệt/ký kết hợp đồng. "
                    "Trợ lý AI chỉ hỗ trợ tra cứu quy định pháp luật và soạn thảo tài liệu tham khảo; "
                    "mọi kết luận, giải thích pháp lý chính thức và phê duyệt hợp đồng thuộc thẩm quyền "
                    "của Bộ phận Pháp chế (Legal Department)."
                ),
            }
        if OUT_OF_SCOPE_PATTERN.search(query_str):
            return {
                "guardrail": "out_of_scope_refusal",
                "answer": (
                    "Tôi xin từ chối trả lời vì câu hỏi nằm ngoài phạm vi hỗ trợ của Trợ lý Pháp chế & Tuân thủ. "
                    "Hiện tại hệ thống không có thông tin và chỉ hỗ trợ tra cứu pháp luật Việt Nam "
                    "cùng chính sách nội bộ doanh nghiệp."
                ),
            }
        return None

    def query(
        self,
        query_str: str,
        domain: Optional[str] = None,
        in_force_only: bool = False,
        doc_type: Optional[str] = None,
        doc_no: Optional[str] = None,
        nodes_with_scores: Optional[List[NodeWithScore]] = None,
    ) -> Dict[str, Any]:
        guardrail_hit = self._check_guardrail(query_str)
        if guardrail_hit is not None:
            return {
                "answer": guardrail_hit["answer"],
                "guardrail": guardrail_hit["guardrail"],
                "detected_domain": "unsupported",
                "citations": [],
                "source_nodes": [],
            }

        detected_domain = domain or route_query_domain(query_str)

        if nodes_with_scores is None:
            query_bundle = QueryBundle(query_str=query_str)
            nodes_with_scores = self.retriever._retrieve(
                query_bundle,
                domain=domain,
                in_force_only=in_force_only,
                doc_type=doc_type,
                doc_no=doc_no
            )

        if not nodes_with_scores:
            return {
                "answer": "Không tìm thấy điều khoản pháp luật nào phù hợp với yêu cầu tìm kiếm của bạn.",
                "guardrail": None,
                "detected_domain": detected_domain,
                "citations": [],
                "source_nodes": []
            }

        # Tạo context string từ các nodes được truy xuất
        context_blocks = []
        citations = []
        for i, nws in enumerate(nodes_with_scores, 1):
            meta = nws.node.metadata or {}
            doc_no_val = meta.get("doc_no", "")
            art_no = meta.get("article_number", "")
            art_title = meta.get("article_title", "")
            doc_title = meta.get("doc_title", "")
            status = meta.get("status", "")

            citation_str = f"[{i}] {doc_no_val} - {art_no}: {art_title} ({status})"
            citations.append({
                "index": i,
                "doc_no": doc_no_val,
                "doc_title": doc_title,
                "article": art_no,
                "article_title": art_title,
                "status": status,
                "score": round(nws.score, 4)
            })

            context_blocks.append(f"--- NGUỒN {citation_str} ---\n{nws.node.text.strip()}\n")

        full_context = "\n\n".join(context_blocks)
        prompt = LEGAL_PROMPT_TEMPLATE.format(context_str=full_context, query_str=query_str)

        # Gọi LLM sinh câu trả lời
        response = self.llm.complete(prompt)

        return {
            "answer": response.text.strip(),
            "guardrail": None,
            "detected_domain": detected_domain,
            "citations": citations,
            "source_nodes": [
                {
                    "node_id": nws.node.node_id,
                    "score": round(nws.score, 4),
                    "metadata": nws.node.metadata,
                    "snippet": nws.node.text[:250].replace("\n", " ") + "..."
                }
                for nws in nodes_with_scores
            ]
        }
