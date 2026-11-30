-- =========================================================================
-- 04_document_chunks.sql
-- Lưu trữ các đoạn trích phân cấp kèm Vector nhúng 1024 chiều (BGE-M3)
-- =========================================================================

CREATE TABLE IF NOT EXISTS public.document_chunks (
    id VARCHAR(128) PRIMARY KEY,                         -- Node ID: vd '50/2005/QH11_dieu_22', 'POL-43_sec_2'
    doc_id VARCHAR(128) NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
    domain VARCHAR(32) NOT NULL,                         -- 'legal' hoặc 'internal_policy'
    chapter TEXT,                                        -- Chương / Phần
    section TEXT,                                        -- Mục / Tiêu đề mục
    article_number VARCHAR(64),                          -- 'Điều 22', 'Mục 2', 'Khoản 1'
    article_title TEXT,                                  -- Tiêu đề của Điều / Mục
    content TEXT NOT NULL,                               -- Toàn bộ nội dung chữ của chunk
    context_header TEXT,                                 -- Header tiền tố ngữ cảnh
    page_number INT,                                     -- Số trang trong file gốc (nếu là PDF)
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,         -- Metadata mở rộng
    
    -- Vector nhúng 1024 chiều của mô hình BAAI/bge-m3
    embedding vector(1024),
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index vector HNSW (Hierarchical Navigable Small World) theo khoảng cách Cosine
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw 
ON public.document_chunks 
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- Các Index tra cứu bổ trợ
CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON public.document_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_chunks_domain ON public.document_chunks(domain);
CREATE INDEX IF NOT EXISTS idx_chunks_metadata ON public.document_chunks USING gin (metadata);
CREATE INDEX IF NOT EXISTS idx_chunks_content_trgm ON public.document_chunks USING gin (content gin_trgm_ops);
