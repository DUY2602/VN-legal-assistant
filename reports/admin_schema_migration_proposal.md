# Đề xuất Migration Schema cho Admin Dashboard (KHÔNG tự chạy)

Hiện tại Phase 1 chỉ dùng **DML thuần** (`INSERT`/`UPDATE`) trên `vbpl_documents` (`scope_status='removed'` cho soft-delete) và lưu lịch sử phiên bản / hàng đợi re-index cục bộ tại `data/admin_versions/*.jsonl` và `data/admin_reindex_jobs.json`.

Nếu nhóm muốn đồng bộ lịch sử phiên bản và hàng đợi vào Supabase sau này, có thể cân nhắc chạy thủ công migration sau:

```sql
CREATE TABLE IF NOT EXISTS public.document_versions (
  id bigserial PRIMARY KEY,
  vbpl_id text NOT NULL,
  action text NOT NULL,
  snapshot jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.reindex_jobs (
  vbpl_id text PRIMARY KEY,
  status text NOT NULL CHECK (status IN ('queued', 'processing', 'completed', 'failed')),
  chunk_count integer NOT NULL DEFAULT 0,
  error text,
  updated_at timestamptz NOT NULL DEFAULT now()
);
```
