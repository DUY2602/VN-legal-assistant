-- =========================================================================
-- 05_queries.sql
-- Bảng lưu vết kiểm toán (Audit Trail) và lịch sử hỏi đáp của người dùng
-- (Đã tinh gọn, không lưu user_feedback)
-- =========================================================================

CREATE TABLE IF NOT EXISTS public.queries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    slack_user_id VARCHAR(64),
    channel_id VARCHAR(64),
    thread_ts VARCHAR(64),
    domain VARCHAR(32) DEFAULT 'all',                    -- 'legal', 'internal_policy', 'all'
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    retrieved_sources JSONB NOT NULL DEFAULT '[]'::jsonb,-- Danh sách Điều/Khoản luật trích dẫn
    num_sources INT DEFAULT 0,
    latency_ms INT,                                      -- Thời gian phản hồi RAG (ms)
    model_used VARCHAR(64) DEFAULT 'gemini-3.5-flash-lite',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index tra cứu theo người dùng, kênh và thời gian
CREATE INDEX IF NOT EXISTS idx_queries_slack_user ON public.queries(slack_user_id);
CREATE INDEX IF NOT EXISTS idx_queries_channel_thread ON public.queries(channel_id, thread_ts);
CREATE INDEX IF NOT EXISTS idx_queries_created_at ON public.queries(created_at DESC);
