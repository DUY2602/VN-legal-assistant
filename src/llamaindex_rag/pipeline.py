import argparse
import sys
from pathlib import Path

# Đảm bảo UTF-8 cho Windows console
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from .indexer import LegalIndexer
from .retriever import LegalHybridRetriever
from .query_engine import LegalQueryEngine

def main():
    parser = argparse.ArgumentParser(description="Vietnam Legal Assistant - LlamaIndex Hybrid RAG Pipeline")
    parser.add_argument("--index", action="store_true", help="Tiến hành lập chỉ mục cho toàn bộ văn bản trong archive/legacy-demo-pre-recrawl/data/raw_text/")
    parser.add_argument("--rebuild", action="store_true", help="Bắt buộc lập chỉ mục lại từ đầu (ghi đè chỉ mục cũ)")
    parser.add_argument("--query", type=str, help="Câu hỏi tra cứu pháp lý hoặc chính sách")
    parser.add_argument("--domain", type=str, default=None, help="Lọc theo miền dữ liệu: 'legal', 'internal_policy', hoặc 'all'")
    parser.add_argument("--top-k", type=int, default=5, help="Số lượng điều khoản pháp luật truy xuất (mặc định: 5)")
    parser.add_argument("--in-force-only", action="store_true", help="Chỉ tìm trong văn bản còn hiệu lực")
    parser.add_argument("--doc-type", type=str, default=None, help="Lọc theo loại văn bản (VD: 'Luật', 'Nghị định')")
    parser.add_argument("--doc-no", type=str, default=None, help="Lọc theo số ký hiệu (VD: '50/2005/QH11')")
    args = parser.parse_args()

    indexer = LegalIndexer()

    if args.index or args.rebuild:
        print("==================================================")
        print("BẮT ĐẦU QUÁ TRÌNH LẬP CHỈ MỤC LLAMAINDEX (HIERARCHICAL + BGE-M3 + BM25)")
        print("==================================================")
        vector_index, bm25_retriever = indexer.load_or_build(force_rebuild=args.rebuild)
        print("\nHoàn tất lập chỉ mục thành công!")
        if not args.query:
            return

    if args.query:
        if not indexer.is_indexed() and not args.index:
            print("Chỉ mục chưa tồn tại. Đang tự động xây dựng chỉ mục lần đầu...")
            vector_index, bm25_retriever = indexer.load_or_build(force_rebuild=False)
        else:
            vector_index, bm25_retriever = indexer.load_or_build(force_rebuild=False)

        retriever = LegalHybridRetriever(
            vector_index=vector_index,
            bm25_retriever=bm25_retriever,
            similarity_top_k=args.top_k
        )
        engine = LegalQueryEngine(retriever=retriever)

        print("\n==================================================")
        print(f"CÂU HỎI: {args.query}")
        print("==================================================")
        res = engine.query(
            query_str=args.query,
            domain=args.domain,
            in_force_only=args.in_force_only,
            doc_type=args.doc_type,
            doc_no=args.doc_no
        )

        print("\n[CĂN CỨ PHÁP LÝ TRÍCH XUẤT]:")
        for cit in res["citations"]:
            print(f"  * [{cit['index']}] {cit['doc_no']} - {cit['article']}: {cit['article_title']} (Điểm: {cit['score']}) - {cit['status']}")

        print("\n[CÂU TRẢ LỜI TỪ TRỢ LÝ PHÁP LÝ]:")
        print(res["answer"])
        print("==================================================")

if __name__ == "__main__":
    main()
