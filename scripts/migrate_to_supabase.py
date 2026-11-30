import os
import sys
import json
import time
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))
load_dotenv(BASE_DIR / ".env")

from src.database.supabase_client import get_supabase_manager

def run_migration():
    supabase = get_supabase_manager()
    if not supabase.is_connected:
        print("\n[LỖI]: Chưa tìm thấy SUPABASE_URL hoặc SUPABASE_KEY trong file .env!")
        print("Vui lòng cấu hình tài khoản Supabase trong .env trước khi chạy migration:")
        print("  SUPABASE_URL=https://xxxxxxxxxxxx.supabase.co")
        print("  SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...")
        return

    docstore_path = BASE_DIR / "data" / "llamaindex_storage" / "docstore.json"
    vector_store_path = BASE_DIR / "data" / "llamaindex_storage" / "default__vector_store.json"

    if not docstore_path.exists() or not vector_store_path.exists():
        print(f"[LỖI]: Không tìm thấy dữ liệu index tại {docstore_path.parent}!")
        print("Hãy chạy `python -m src.llamaindex_rag.pipeline --rebuild` trước.")
        return

    print("==================================================")
    print("BẮT ĐẦU ĐỒNG BỘ DỮ LIỆU TỪ LOCAL LÊN SUPABASE")
    print("==================================================")

    print("1. Đang đọc dữ liệu docstore & vector store từ đĩa...")
    with open(docstore_path, "r", encoding="utf-8") as f:
        docstore_data = json.load(f)["docstore/data"]

    with open(vector_store_path, "r", encoding="utf-8") as f:
        embedding_dict = json.load(f)["embedding_dict"]

    print(f"-> Tổng số nodes tìm thấy: {len(docstore_data)}")
    print(f"-> Tổng số vector embeddings: {len(embedding_dict)}")

    # 2. Tập hợp danh mục master documents
    documents_map = {}
    chunks_records = []

    for node_id, node_wrapper in docstore_data.items():
        node_data = node_wrapper.get("__data__", {})
        meta = node_data.get("metadata", {})
        doc_id = str(meta.get("doc_id", "doc"))

        # Ghi nhận document
        if doc_id not in documents_map:
            documents_map[doc_id] = {
                "id": doc_id,
                "doc_no": str(meta.get("doc_no", doc_id)),
                "title": str(meta.get("doc_title", doc_id)),
                "domain": str(meta.get("domain", "legal")),
                "category": str(meta.get("category", meta.get("field", ""))),
                "doc_type": str(meta.get("doc_type", "Văn bản")),
                "issuing_agency": str(meta.get("issuing_agency", "")),
                "version": str(meta.get("version", "1.0")),
                "status": str(meta.get("status", "Còn hiệu lực"))
            }

        # Lấy vector embedding tương ứng
        vector = embedding_dict.get(node_id)

        # Ghi nhận chunk
        chunks_records.append({
            "id": node_id,
            "doc_id": doc_id,
            "domain": str(meta.get("domain", "legal")),
            "chapter": meta.get("chapter"),
            "section": meta.get("section"),
            "article_number": meta.get("article_number"),
            "article_title": meta.get("article_title"),
            "content": node_data.get("text", ""),
            "metadata": meta,
            "embedding": vector
        })

    # 3. Batch Insert vào bảng `documents`
    print(f"\n2. Bắt đầu đẩy {len(documents_map)} tài liệu vào bảng 'documents'...")
    doc_list = list(documents_map.values())
    batch_size = 50

    for i in range(0, len(doc_list), batch_size):
        batch = doc_list[i : i + batch_size]
        try:
            supabase.client.table("documents").upsert(batch).execute()
            print(f"  -> Đã nạp {min(i + batch_size, len(doc_list))}/{len(doc_list)} documents")
        except Exception as e:
            print(f"  [Lỗi] nạp batch documents: {e}")

    # 4. Batch Insert vào bảng `document_chunks`
    print(f"\n3. Bắt đầu đẩy {len(chunks_records)} chunks vào bảng 'document_chunks'...")
    chunk_batch_size = 50

    for i in range(0, len(chunks_records), chunk_batch_size):
        batch = chunks_records[i : i + chunk_batch_size]
        try:
            supabase.client.table("document_chunks").upsert(batch).execute()
            print(f"  -> Đã nạp {min(i + chunk_batch_size, len(chunks_records))}/{len(chunks_records)} chunks")
        except Exception as e:
            print(f"  [Lỗi] nạp batch chunks: {e}")

    print("\n==================================================")
    print("HOÀN TẤT ĐỒNG BỘ DỮ LIỆU LÊN SUPABASE THÀNH CÔNG!")
    print("==================================================")

if __name__ == "__main__":
    run_migration()
