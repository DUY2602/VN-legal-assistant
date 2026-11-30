import os
import sys
from typing import List, Dict, Any, Optional
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

def log(msg: str):
    print(msg, file=sys.stderr, flush=True)

class SupabaseManager:
    """
    Quản lý kết nối và thao tác với cơ sở dữ liệu Supabase (PostgreSQL + pgvector).
    Hỗ trợ:
    - Tìm kiếm Vector tương đồng qua pgvector (HNSW Index).
    - Lưu log kiểm toán & lịch sử hội thoại (Audit Queries).
    - Quản lý thông tin nhân viên & tra cứu ma trận bản quyền phần mềm.
    """
    def __init__(self):
        self.url = os.getenv("SUPABASE_URL", "")
        self.key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or os.getenv("SUPABASE_ANON_KEY", "")
        self.client = None

        if self.url and self.key and self.url != "NOT_SET":
            try:
                from supabase import create_client, Client
                self.client: Optional[Client] = create_client(self.url, self.key)
                log(f"Đã kết nối thành công tới Supabase: {self.url[:25]}...")
            except Exception as e:
                log(f"Warning: Không thể kết nối Supabase client: {e}")
                self.client = None
        else:
            log("Thông tin Supabase (SUPABASE_URL, SUPABASE_KEY) chưa cấu hình trong .env. Chế độ Local Storage đang được dùng.")

    @property
    def is_connected(self) -> bool:
        return self.client is not None

    def search_chunks(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        domain: Optional[str] = None,
        match_threshold: float = 0.3
    ) -> List[Dict[str, Any]]:
        """Gọi stored function 'match_document_chunks' trên Supabase để tìm kiếm vector cosine."""
        if not self.is_connected:
            return []
        
        try:
            params = {
                "query_embedding": query_embedding,
                "match_threshold": match_threshold,
                "match_count": top_k,
                "filter_domain": domain if domain and domain != "all" else None
            }
            res = self.client.rpc("match_document_chunks", params).execute()
            return res.data or []
        except Exception as e:
            log(f"Lỗi khi search_chunks trên Supabase: {e}")
            return []

    def log_query(
        self,
        question: str,
        answer: str,
        retrieved_sources: List[Dict[str, Any]],
        slack_user_id: Optional[str] = None,
        user_id: Optional[str] = None,
        channel_id: Optional[str] = None,
        thread_ts: Optional[str] = None,
        domain: str = "all",
        latency_ms: Optional[int] = None,
        model_used: str = "gemini-3.5-flash-lite"
    ) -> Optional[str]:
        """Ghi nhận lượt hỏi đáp vào bảng queries phục vụ audit và tracing."""
        if not self.is_connected:
            return None

        try:
            record = {
                "question": question,
                "answer": answer,
                "retrieved_sources": retrieved_sources,
                "num_sources": len(retrieved_sources),
                "slack_user_id": slack_user_id,
                "user_id": user_id,
                "channel_id": channel_id,
                "thread_ts": thread_ts,
                "domain": domain,
                "latency_ms": latency_ms,
                "model_used": model_used
            }
            res = self.client.table("queries").insert(record).execute()
            if res.data and len(res.data) > 0:
                return res.data[0].get("id")
        except Exception as e:
            log(f"Lỗi khi log_query lên Supabase: {e}")
        return None

    def get_or_create_employee(
        self,
        slack_user_id: str,
        email: str,
        full_name: str,
        department: str = "Engineering"
    ) -> Optional[Dict[str, Any]]:
        """Tra cứu hoặc tạo mới nhân viên khi tương tác trên Slack."""
        if not self.is_connected:
            return None
        try:
            # Tra cứu theo slack_user_id
            res = self.client.table("employees").select("*").eq("slack_user_id", slack_user_id).execute()
            if res.data and len(res.data) > 0:
                return res.data[0]
            
            # Tạo mới nếu chưa có
            new_emp = {
                "slack_user_id": slack_user_id,
                "email": email,
                "full_name": full_name,
                "department": department
            }
            create_res = self.client.table("employees").insert(new_emp).execute()
            if create_res.data:
                return create_res.data[0]
        except Exception as e:
            log(f"Lỗi get_or_create_employee: {e}")
        return None

# Singleton instance
_supabase_instance = None

def get_supabase_manager() -> SupabaseManager:
    global _supabase_instance
    if _supabase_instance is None:
        _supabase_instance = SupabaseManager()
    return _supabase_instance
