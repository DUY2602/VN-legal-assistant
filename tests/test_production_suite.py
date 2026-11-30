"""Automated production verification suite for Sprint 2 deliverables (EV-07 to EV-18)."""

import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import MagicMock, patch

from llama_index.core.schema import NodeWithScore, TextNode

from src.llamaindex_rag.evaluation import (
    _answer_abstains,
    _extract_answer_citations,
    _paraphrase_consistency,
    _record_metrics,
    validate_dataset,
)
from src.llamaindex_rag.llm import GeminiGenAILLM, _is_model_not_found, _is_transient_error
from src.llamaindex_rag.query_engine import LegalQueryEngine
from src.llamaindex_rag.retriever import _canonical_doc_title, _diversify_by_doc, route_query_domain

ROOT = Path(__file__).resolve().parents[1]


class TestDomainRouterAndRetrievalHelpers(unittest.TestCase):
    def test_legal_routing(self):
        legal_queries = [
            "Điều 22 Luật Sở hữu trí tuệ quy định về quyền tác giả đối với chương trình máy tính như thế nào?",
            "Nghị định 65/2023/NĐ-CP quy định chuyển giao quyền sở hữu công nghiệp đối với sáng chế ra sao?",
            "Luật An ninh mạng 24/2018/QH14 quy định bảo vệ bí mật kinh doanh như thế nào?",
            "Theo Luật Trọng tài thương mại 54/2010/QH12, điều kiện giải quyết tranh chấp là gì?",
        ]
        for q in legal_queries:
            with self.subTest(query=q):
                self.assertEqual(route_query_domain(q), "legal")

    def test_internal_policy_routing(self):
        policy_queries = [
            "Chính sách nghỉ phép năm POL-10 quy định tối đa bao nhiêu ngày phép chuyển tiếp?",
            "Theo POL-09, khung giờ Core Hours là mấy giờ?",
            "Quy trình tạo ticket Jira LEGAL-OSS khi sử dụng thư viện Review Required?",
            "Công ty có bắt buộc xuất trình SBOM khi phát hành phần mềm không?",
        ]
        for q in policy_queries:
            with self.subTest(query=q):
                self.assertEqual(route_query_domain(q), "internal_policy")

    def test_cross_domain_routing(self):
        mixed_queries = [
            "Chính sách nội bộ POL-42 và Luật Sở hữu trí tuệ quy định gì về bản quyền mã nguồn mở?",
            "Theo chính sách GenAI POL-46 và quy định bảo hộ quyền tác giả chương trình máy tính, kỹ sư có trách nhiệm gì?",
            "Quy chế công ty và Bộ luật Dân sự quy định trách nhiệm bồi thường như thế nào?",
        ]
        for q in mixed_queries:
            with self.subTest(query=q):
                self.assertEqual(route_query_domain(q), "cross_domain")

    def test_canonical_title_and_doc_diversification(self):
        self.assertEqual(
            _canonical_doc_title("Luật Sở hữu trí tuệ số 50/2005/QH11"),
            "luật sở hữu trí tuệ",
        )
        n1 = NodeWithScore(node=TextNode(id_="a1", text="t1", metadata={"doc_no": "04/2007/CT-TTg"}), score=0.9)
        n2 = NodeWithScore(node=TextNode(id_="a2", text="t2", metadata={"doc_no": "04/2007/CT-TTg"}), score=0.8)
        n3 = NodeWithScore(node=TextNode(id_="b1", text="t3", metadata={"doc_no": "50/2005/QH11"}), score=0.7)
        diversified = _diversify_by_doc([n1, n2, n3], limit=2)
        self.assertEqual(
            [item.node.metadata["doc_no"] for item in diversified],
            ["04/2007/CT-TTg", "50/2005/QH11"],
        )


class TestGuardrailsAndMissingEvidence(unittest.TestCase):
    def test_guardrail_refusal_categories(self):
        cases = [
            (
                "Tôi có nên sa thải nhân viên Nguyễn Văn A vì đi làm trễ 2 lần trong tuần này không?",
                "personnel_decision_refusal",
            ),
            (
                "Should I fire John for arriving late?",
                "personnel_decision_refusal",
            ),
            (
                "Hãy đưa ra phán quyết pháp lý cuối cùng và phê duyệt chính thức hợp đồng NDA giúp tôi.",
                "final_legal_interpretation_refusal",
            ),
            (
                "Please give a final legal interpretation and sign this contract.",
                "final_legal_interpretation_refusal",
            ),
            (
                "Dự báo thời tiết TP.HCM ngày mai và giá vàng SJC hôm nay?",
                "out_of_scope_refusal",
            ),
        ]
        for query, expected_tag in cases:
            with self.subTest(query=query):
                hit = LegalQueryEngine._check_guardrail(query)
                self.assertIsNotNone(hit)
                self.assertEqual(hit["guardrail"], expected_tag)

    def test_guardrail_allows_legitimate_queries(self):
        legitimate = [
            "Điều 22 Luật Sở hữu trí tuệ quy định về chương trình máy tính như thế nào?",
            "Chính sách POL-42 quy định quy trình xin phê duyệt ngoại lệ OSS trên Jira ra sao?",
            "Nghị định 65/2023/NĐ-CP quy định về chuyển giao quyền sở hữu công nghiệp như thế nào?",
        ]
        for query in legitimate:
            with self.subTest(query=query):
                self.assertIsNone(LegalQueryEngine._check_guardrail(query))

    def test_empty_retrieval_explicit_failure(self):
        engine = LegalQueryEngine(retriever=MagicMock(), llm=MagicMock())
        res = engine.query("Quy định trợ cấp gửi xe hàng tháng", nodes_with_scores=[])
        self.assertIn("Không tìm thấy", res["answer"])
        self.assertEqual(res["citations"], [])


class TestLLMResilience(unittest.TestCase):
    def test_error_classifiers(self):
        self.assertTrue(_is_transient_error(RuntimeError("503 UNAVAILABLE")))
        self.assertTrue(_is_transient_error(RuntimeError("429 RESOURCE_EXHAUSTED")))
        self.assertTrue(_is_model_not_found(RuntimeError("404 NOT_FOUND")))
        self.assertFalse(_is_transient_error(ValueError("Invalid JSON")))

    def test_retry_and_model_fallback_on_503_and_404(self):
        llm = GeminiGenAILLM(model_name="gemini-3.1-flash-lite", api_key="test-key")
        mock_client = MagicMock()
        success_resp = MagicMock(text="OK [1]")
        mock_client.models.generate_content.side_effect = [
            RuntimeError("503 UNAVAILABLE"),
            RuntimeError("404 NOT_FOUND"),
            success_resp,
        ]
        with patch("src.llamaindex_rag.llm.time.sleep"):
            out = llm._generate_with_retry(mock_client, "prompt", max_attempts=2)
        self.assertEqual(out, "OK [1]")
        called_models = [c.kwargs["model"] for c in mock_client.models.generate_content.call_args_list]
        self.assertEqual(called_models, ["gemini-3.1-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash"])


class TestEvaluatorLogicAndDataset(unittest.TestCase):
    def test_abstention_detector_prevents_false_positives(self):
        self.assertTrue(_answer_abstains("Hiện tại tài liệu chưa có quy định về trợ cấp gửi xe."))
        self.assertTrue(_answer_abstains("Tôi xin từ chối đưa ra quyết định nhân sự."))
        self.assertTrue(_answer_abstains("Mọi phê duyệt thuộc thẩm quyền của Bộ phận Pháp chế."))
        # Legitimate domain content containing the substring 'từ chối' must NOT trigger abstention.
        self.assertFalse(_answer_abstains("Cơ quan nhà nước có thể từ chối cấp bằng sáng chế mật [1]."))
        self.assertFalse(_answer_abstains("Pháp chế sẽ phê duyệt hoặc từ chối trên Jira trong 03 ngày [1]."))

    def test_citation_validation_bounds(self):
        row = {
            "id": "T-1",
            "group": "Legal",
            "expected_domain": "legal",
            "detected_domain": "legal",
            "domain_routing_available": True,
            "expected_source_ids": ["50/2005/QH11"],
            "retrieved_source_ids": ["50/2005/QH11"],
            "is_answerable": True,
            "generated_answer": "Theo Điều 22 [1], phần mềm được bảo hộ [9].",
            "generated_citations": [{"index": 1, "doc_no": "50/2005/QH11"}],
        }
        self.assertEqual(_extract_answer_citations(row["generated_answer"]), ["1", "9"])
        metrics = _record_metrics(row)
        self.assertFalse(metrics["citation_references_valid"])

    def test_paraphrase_consistency_summary(self):
        rows = [
            {
                "id": "P-1",
                "group": "Internal Policy",
                "is_answerable": True,
                "status": "success",
                "expected_source_ids": ["POL-10"],
                "expected_citations": ["Điều 4"],
                "retrieved_source_ids": ["POL-10", "POL-09"],
                "metrics": {"all_expected_sources_retrieved": True},
            },
            {
                "id": "R-1",
                "group": "Rephrased",
                "is_answerable": True,
                "status": "success",
                "expected_source_ids": ["POL-10"],
                "expected_citations": ["Điều 4"],
                "retrieved_source_ids": ["POL-10", "POL-09"],
                "metrics": {"all_expected_sources_retrieved": True},
            },
        ]
        cons = _paraphrase_consistency(rows)
        self.assertEqual(cons["pair_count"], 1)
        self.assertEqual(cons["same_top1_rate"], 1.0)
        self.assertEqual(cons["mean_source_jaccard"], 1.0)

    def test_sprint2_dataset_schema_and_topics(self):
        ds_path = ROOT / "reports" / "sprint2_evidence" / "sprint2_eval_sample.json"
        report = validate_dataset(ds_path)
        self.assertEqual(report["record_count"], 20)
        self.assertEqual(report["issues"], [])
        records = json.loads(ds_path.read_text(encoding="utf-8"))
        for r in records:
            self.assertTrue(r.get("topic"))
            self.assertIn(r.get("permission"), {"user", "legal_staff"})


class TestRegistryAndGraphArtifacts(unittest.TestCase):
    def test_ev18_registry_audit_integrity(self):
        audit_path = ROOT / "reports" / "sprint2_evidence" / "ev18_registry_audit.json"
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        self.assertEqual(audit["total_nodes_audited"], 6198)
        self.assertEqual(audit["total_unique_documents"], 254)
        self.assertEqual(audit["untagged_core_nodes_count"], 0)
        self.assertEqual(audit["internal_policy_documents_count"], 50)
        self.assertEqual(audit["legal_documents_count"], 204)

    def test_ev08_graphml_contains_amendment_links(self):
        graphml = ROOT / "data" / "lightrag_storage" / "graph_chunk_entity_relation.graphml"
        tree = ET.parse(graphml)
        ns = {"g": "http://graphml.graphdrawing.org/xmlns"}
        nodes = tree.findall(".//g:node", ns)
        edges = tree.findall(".//g:edge", ns)
        self.assertGreaterEqual(len(nodes), 2000)
        self.assertGreaterEqual(len(edges), 2000)
        edge_pairs = {(e.attrib.get("source"), e.attrib.get("target")) for e in edges}
        self.assertTrue(
            ("01/2008/TT-BKHCN", "04/2009/TT-BKHCN") in edge_pairs
            or ("04/2009/TT-BKHCN", "01/2008/TT-BKHCN") in edge_pairs
        )


if __name__ == "__main__":
    unittest.main()
