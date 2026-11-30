-- =========================================================================
-- 01_extensions.sql
-- Bật các extensions cần thiết cho Supabase PostgreSQL
-- =========================================================================

-- Extension sinh UUID ngẫu nhiên cho khóa chính
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Extension pgvector phục vụ lưu trữ và tìm kiếm vector nhúng (Embedding)
CREATE EXTENSION IF NOT EXISTS "vector";

-- Extension pg_trgm phục vụ tìm kiếm chuỗi mờ (fuzzy text search / trigram)
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
