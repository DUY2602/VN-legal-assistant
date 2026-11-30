import sys
import os
sys.path.insert(0, os.path.abspath("."))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from src.llamaindex_rag.indexer import LegalIndexer
from src.llamaindex_rag.retriever import LegalHybridRetriever
from src.llamaindex_rag.query_engine import LegalQueryEngine

def run_tests():
    indexer = LegalIndexer()
    vector_index, bm25 = indexer.load_or_build(force_rebuild=False)
    retriever = LegalHybridRetriever(vector_index=vector_index, bm25_retriever=bm25, similarity_top_k=3)
    engine = LegalQueryEngine(retriever=retriever)

    test_queries = [
        ("Chính sách quy định thế nào về việc chuyển tiếp ngày phép năm chưa sử dụng sang năm sau?", "internal_policy"),
        ("Điều 22 Luật Sở hữu trí tuệ quy định về quyền tác giả đối với chương trình máy tính như thế nào?", "legal"),
        ("Công ty có cho phép sử dụng thư viện mang giấy phép GPL hoặc AGPL trong sản phẩm thương mại không?", "internal_policy")
    ]

    for q, dom in test_queries:
        print("="*60)
        print(f"HỎI ({dom}): {q}")
        res = engine.query(q, domain=dom)
        print("\n[CĂN CỨ TRÍCH XUẤT]:")
        for c in res['citations']:
            print(f"  * [{c['index']}] {c['doc_no']} - {c['article']}: {c['article_title']}")
        print("\n[TRẢ LỜI]:")
        print(res['answer'])
        print("\n")

if __name__ == "__main__":
    run_tests()
