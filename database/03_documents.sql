-- =========================================================================
-- 03_documents.sql
-- Bảng danh mục gốc văn bản Luật Việt Nam và Chính sách nội bộ công ty
-- =========================================================================

CREATE TABLE IF NOT EXISTS public.documents (
    id VARCHAR(128) PRIMARY KEY,                         -- Số hiệu hoặc Mã POL (vd: '50/2005/QH11', 'POL-01')
    doc_no VARCHAR(128) NOT NULL,                        -- Số ký hiệu văn bản
    title TEXT NOT NULL,                                 -- Tên văn bản / Tiêu đề chính sách
    domain VARCHAR(32) NOT NULL,                         -- 'legal' (Luật VN) hoặc 'internal_policy' (Chính sách nội bộ)
    category VARCHAR(128),                               -- Phân loại: 'SHTT', 'Leave & Time Off', 'Software Licensing'
    doc_type VARCHAR(64) NOT NULL DEFAULT 'Văn bản',     -- 'Luật', 'Nghị định', 'Thông tư', 'Chính sách', 'Quy chế'
    issuing_agency VARCHAR(255),                         -- 'Quốc hội', 'Chính phủ', 'Katalon People Team', 'Ban Pháp chế'
    version VARCHAR(32) DEFAULT '1.0',
    effective_date DATE,
    status VARCHAR(64) NOT NULL DEFAULT 'Còn hiệu lực',   -- 'Còn hiệu lực', 'Hết hiệu lực một phần', 'Approved'
    source_url TEXT,
    file_path TEXT,
    content_hash VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index lọc theo miền, hiệu lực và chuyên mục
CREATE INDEX IF NOT EXISTS idx_documents_domain ON public.documents(domain);
CREATE INDEX IF NOT EXISTS idx_documents_status ON public.documents(status);
CREATE INDEX IF NOT EXISTS idx_documents_category ON public.documents(category);
